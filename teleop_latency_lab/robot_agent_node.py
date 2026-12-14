"""Robot-side agent.

Receives commands (after they crossed the simulated link), drives the robot, and
sends an acknowledgement for every command. A deadman watchdog stops the robot
if commands stop arriving, which is a basic safety feature in teleoperation.
"""
import time

import rclpy
from geometry_msgs.msg import Twist, TwistStamped
from rclpy.node import Node
from std_msgs.msg import Header

from teleop_latency_lab.core import deadman_expired


class RobotAgent(Node):
    def __init__(self):
        super().__init__("robot_agent")
        self.declare_parameter("deadman_ms", 500.0)

        self.twist_pub = self.create_publisher(Twist, "/turtle1/cmd_vel", 10)
        self.ack_pub = self.create_publisher(Header, "/robot/ack", 50)
        self.create_subscription(TwistStamped, "/robot/cmd", self._on_cmd, 50)

        self.last_cmd_time = None
        self.stopped = True
        self.create_timer(0.02, self._watchdog)  # check 50 times per second
        self.get_logger().info("robot_agent ready")

    def _on_cmd(self, msg):
        self.last_cmd_time = time.monotonic()
        self.stopped = False

        out = Twist()
        out.linear.x = msg.twist.linear.x
        out.angular.z = msg.twist.angular.z
        self.twist_pub.publish(out)

        # Acknowledge so the operator can measure the round trip.
        ack = Header()
        ack.stamp = msg.header.stamp
        ack.frame_id = msg.header.frame_id
        self.ack_pub.publish(ack)

    def _watchdog(self):
        if self.stopped:
            return
        timeout_s = self.get_parameter("deadman_ms").value / 1000.0
        if deadman_expired(time.monotonic(), self.last_cmd_time, timeout_s):
            self.twist_pub.publish(Twist())  # all zeros = stop
            self.stopped = True
            self.get_logger().warn("Deadman timeout: no commands received, robot stopped")


def main(args=None):
    rclpy.init(args=args)
    node = RobotAgent()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
