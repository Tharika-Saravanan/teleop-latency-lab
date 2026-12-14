#!/usr/bin/env bash
# Runs the operator in auto mode under several simulated network conditions.
# Run from your workspace root (for example ~/ros2_ws) after "colcon build".
set -eo pipefail

source /opt/ros/humble/setup.bash
source install/setup.bash

ros2 launch teleop_latency_lab demo.launch.py &
LAUNCH_PID=$!
trap 'kill -INT $LAUNCH_PID 2>/dev/null || true' EXIT
sleep 6   # give turtlesim and the nodes time to start

run_case() {   # arguments: delay_ms jitter_ms loss_pct (use decimals, e.g. 100.0)
  ros2 param set /link_sim delay_ms "$1" > /dev/null
  ros2 param set /link_sim jitter_ms "$2" > /dev/null
  ros2 param set /link_sim loss_pct "$3" > /dev/null
  ros2 run teleop_latency_lab operator_station --ros-args \
    -p mode:=auto -p duration_s:=15.0 -p tag:="delay${1}_jitter${2}_loss${3}"
}

run_case 0.0   0.0  0.0     # baseline: no artificial network problems
run_case 50.0  0.0  0.0
run_case 100.0 0.0  0.0
run_case 200.0 0.0  0.0
run_case 400.0 0.0  0.0
run_case 100.0 50.0 0.0     # delay with jitter
run_case 100.0 0.0  5.0     # 5 percent packet loss
run_case 100.0 0.0  20.0    # 20 percent packet loss

echo
echo "Done. Results are in results/summary.csv. Print a table with:"
echo "  ros2 run teleop_latency_lab report"
