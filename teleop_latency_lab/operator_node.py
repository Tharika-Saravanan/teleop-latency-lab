"""Operator station: sends teleop commands and measures round-trip latency.

Modes:
  auto      sends a fixed driving command for duration_s, then prints and saves results
  keyboard  drive with w/a/s/d, space = stop, q = quit
"""
import csv
import os
import select
import sys
import termios
import time
import tty

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from std_msgs.msg import Header

from teleop_latency_lab.core import SUMMARY_FIELDS, key_to_velocity, summarize, summary_row

DRAIN_S = 2.0      # after sending stops, wait this long for late acknowledgements
KEY_HOLD_S = 0.25  # a keypress keeps the robot moving for this long


class OperatorStation(Node):
    def __init__(self):
        super().__init__("operator_station")
        self.declare_parameter("mode", "auto")
        self.declare_parameter("duration_s", 20.0)
        self.declare_parameter("rate_hz", 20.0)
        self.declare_parameter("tag", "run")
        self.declare_parameter("linear_speed", 1.0)
        self.declare_parameter("angular_speed", 1.0)
        self.declare_parameter("results_dir", "results")

        self.mode = self.get_parameter("mode").value
        if self.mode not in ("auto", "keyboard"):
            raise ValueError("mode must be 'auto' or 'keyboard'")
        self.duration_s = self.get_parameter("duration_s").value
        rate_hz = self.get_parameter("rate_hz").value
        self.tag = self.get_parameter("tag").value
        self.lin = self.get_parameter("linear_speed").value
        self.ang = self.get_parameter("angular_speed").value
        self.results_dir = self.get_parameter("results_dir").value

        self.pub = self.create_publisher(TwistStamped, "/teleop/cmd", 50)
        self.create_subscription(Header, "/operator/ack", self._on_ack, 50)

        self.seq = 0
        self.sent_at = {}       # seq -> monotonic send time (commands still waiting for an ack)
        self.rtt_by_seq = {}    # seq -> round-trip time in ms
        self.current = (0.0, 0.0)
        self.last_key_time = 0.0
        self.start = time.monotonic()
        self.done = False

        self.create_timer(1.0 / rate_hz, self._tick)
        self.get_logger().info(f"operator_station started in '{self.mode}' mode, tag '{self.tag}'")

    # ---- sending -------------------------------------------------------------
    def _tick(self):
        if self.done:
            return
        now = time.monotonic()
        if self.mode == "auto":
            elapsed = now - self.start
            if elapsed > self.duration_s:
                if elapsed > self.duration_s + DRAIN_S:
                    self._finish()
                return
            command = (self.lin, self.ang)
        else:
            command = self._keyboard_command(now)
            if command is None:
                return
        self._send(command[0], command[1], now)

    def _send(self, linear, angular, now):
        msg = TwistStamped()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.header.frame_id = str(self.seq)   # the sequence number travels in frame_id
        msg.twist.linear.x = linear
        msg.twist.angular.z = angular
        self.sent_at[self.seq] = now
        self.pub.publish(msg)
        self.seq += 1

    def _read_key(self):
        key = None
        while select.select([sys.stdin], [], [], 0)[0]:
            data = os.read(sys.stdin.fileno(), 1)
            if not data:
                break
            key = data.decode(errors="ignore")
        return key

    def _keyboard_command(self, now):
        key = self._read_key()
        if key == "q":
            self._finish()
            return None
        velocity = key_to_velocity(key, self.lin, self.ang) if key else None
        if velocity is not None:
            self.current = velocity
            self.last_key_time = now
        if now - self.last_key_time > KEY_HOLD_S:
            self.current = (0.0, 0.0)
        return self.current

    # ---- receiving -----------------------------------------------------------
    def _on_ack(self, msg):
        try:
            seq = int(msg.frame_id)
        except ValueError:
            return
        sent = self.sent_at.pop(seq, None)
        if sent is None:
            return
        self.rtt_by_seq[seq] = (time.monotonic() - sent) * 1000.0

    # ---- results -------------------------------------------------------------
    def _finish(self):
        if self.done:
            return
        self.done = True
        stats = summarize(list(self.rtt_by_seq.values()), self.seq)

        os.makedirs(self.results_dir, exist_ok=True)
        raw_path = os.path.join(self.results_dir, f"{self.tag}_raw.csv")
        with open(raw_path, "w", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["seq", "rtt_ms"])
            for seq in range(self.seq):
                rtt = self.rtt_by_seq.get(seq)
                writer.writerow([seq, f"{rtt:.2f}" if rtt is not None else ""])

        summary_path = os.path.join(self.results_dir, "summary.csv")
        is_new = not os.path.exists(summary_path)
        with open(summary_path, "a", newline="") as handle:
            writer = csv.writer(handle)
            if is_new:
                writer.writerow(SUMMARY_FIELDS)
            writer.writerow(summary_row(self.tag, stats))

        mean = stats["mean_ms"]
        self.get_logger().info(
            f"[{self.tag}] sent={stats['sent']} acked={stats['acked']} lost={stats['lost']} "
            f"({stats['loss_pct']:.1f}%) mean_rtt={'n/a' if mean is None else f'{mean:.1f} ms'}"
        )
        self.get_logger().info(f"saved {raw_path} and updated {summary_path}")


def main(args=None):
    rclpy.init(args=args)
    node = OperatorStation()
    old_settings = None
    if node.mode == "keyboard":
        if not sys.stdin.isatty():
            node.get_logger().error("keyboard mode needs an interactive terminal")
            node.destroy_node()
            rclpy.shutdown()
            return
        old_settings = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
        print("Keys: w/s forward/back, a/d turn left/right, space stop, q quit and save results\r")
    try:
        while rclpy.ok() and not node.done:
            rclpy.spin_once(node, timeout_sec=0.05)
    except KeyboardInterrupt:
        pass
    finally:
        if old_settings is not None:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, old_settings)
        node._finish()  # does nothing if results were already saved
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
