"""Simulated network link between the operator and the robot.

Commands travel operator -> robot and acknowledgements travel robot -> operator.
Both directions get the same delay, jitter and packet loss. The values are ROS
parameters, so they can be changed while the system is running:

    ros2 param set /link_sim delay_ms 100.0
"""
import random
import time

import rclpy
from geometry_msgs.msg import TwistStamped
from rclpy.node import Node
from std_msgs.msg import Header

from teleop_latency_lab.core import DelayQueue, is_dropped, link_delay_s


class LinkSim(Node):
    def __init__(self):
        super().__init__("link_sim")
        self.declare_parameter("delay_ms", 0.0)
        self.declare_parameter("jitter_ms", 0.0)
        self.declare_parameter("loss_pct", 0.0)
        self.declare_parameter("seed", 42)

        self.rng = random.Random(self.get_parameter("seed").value)
        self.queue = DelayQueue()
        self.dropped = 0

        self.cmd_pub = self.create_publisher(TwistStamped, "/robot/cmd", 50)
        self.ack_pub = self.create_publisher(Header, "/operator/ack", 50)
        self.create_subscription(TwistStamped, "/teleop/cmd", self._on_cmd, 50)
        self.create_subscription(Header, "/robot/ack", self._on_ack, 50)

        # Release delayed messages; 2 ms resolution is plenty for this demo.
        self.create_timer(0.002, self._flush)
        self.get_logger().info("link_sim ready (change delay_ms, jitter_ms, loss_pct with ros2 param set)")

    def _on_cmd(self, msg):
        self._forward(msg, self.cmd_pub)

    def _on_ack(self, msg):
        self._forward(msg, self.ack_pub)

    def _forward(self, msg, publisher):
        delay_ms = self.get_parameter("delay_ms").value
        jitter_ms = self.get_parameter("jitter_ms").value
        loss_pct = self.get_parameter("loss_pct").value
        if is_dropped(loss_pct, self.rng):
            self.dropped += 1
            return
        release_time = time.monotonic() + link_delay_s(delay_ms, jitter_ms, self.rng)
        self.queue.push(release_time, (publisher, msg))

    def _flush(self):
        for publisher, msg in self.queue.pop_ready(time.monotonic()):
            publisher.publish(msg)


def main(args=None):
    rclpy.init(args=args)
    node = LinkSim()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.get_logger().info(f"packets dropped by the link: {node.dropped}")
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
