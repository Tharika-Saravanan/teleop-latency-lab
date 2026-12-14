"""Starts turtlesim, the simulated network link and the robot agent.

Start the operator separately (it needs your keyboard):
    ros2 run teleop_latency_lab operator_station --ros-args -p mode:=keyboard
"""
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
from launch_ros.parameter_descriptions import ParameterValue


def _number(name):
    return ParameterValue(LaunchConfiguration(name), value_type=float)


def generate_launch_description():
    arguments = [
        DeclareLaunchArgument("delay_ms", default_value="0.0"),
        DeclareLaunchArgument("jitter_ms", default_value="0.0"),
        DeclareLaunchArgument("loss_pct", default_value="0.0"),
        DeclareLaunchArgument("deadman_ms", default_value="500.0"),
    ]
    nodes = [
        Node(package="turtlesim", executable="turtlesim_node", name="sim"),
        Node(
            package="teleop_latency_lab",
            executable="link_sim",
            name="link_sim",
            parameters=[{
                "delay_ms": _number("delay_ms"),
                "jitter_ms": _number("jitter_ms"),
                "loss_pct": _number("loss_pct"),
            }],
        ),
        Node(
            package="teleop_latency_lab",
            executable="robot_agent",
            name="robot_agent",
            parameters=[{"deadman_ms": _number("deadman_ms")}],
        ),
    ]
    return LaunchDescription(arguments + nodes)
