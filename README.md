# Teleop Latency Lab

A small ROS 2 (Humble) project that shows how network delay, jitter and packet loss affect
remote robot control, and measures it. An operator sends driving commands to a simulated robot
(turtlesim) through a **simulated network link**, and the project reports the command round-trip
time for each network condition.

I built it to learn the problems behind teleoperation: latency, unreliable links and safe
behaviour when commands stop arriving.

## How it works

```
operator_station --/teleop/cmd--> link_sim --/robot/cmd--> robot_agent --/turtle1/cmd_vel--> turtlesim
        ^                                                       |
        +---------/operator/ack<------- link_sim <--/robot/ack--+
```

| Node | What it does |
|---|---|
| `operator_station` | Sends `TwistStamped` commands at a fixed rate, from the keyboard (w/a/s/d) or automatically. Matches acknowledgements to commands and computes the round-trip time (RTT). |
| `link_sim` | Emulates a bad network in both directions: delay, random jitter and packet loss. Settings can be changed while running with `ros2 param set`. |
| `robot_agent` | Runs on the "robot" side. Converts commands to `Twist` for turtlesim, acknowledges every command, and stops the robot if no command arrives within `deadman_ms` (deadman watchdog). |

### Design choices
- **RTT is measured at the operator with a monotonic clock**, so it doesn't depend on two clocks being synchronized.
- **The link uses a time-ordered queue** (a heap), so jitter can reorder messages, as on a real network.
- **A lost acknowledgement counts as a lost command**, because the operator cannot tell the difference.
- **Core logic is kept free of ROS** (`core.py`) so it can be unit tested with plain Python.

## Requirements
Ubuntu 22.04, ROS 2 Humble (with `turtlesim` and `colcon`).

## Build

```bash
mkdir -p ~/ros2_ws/src && cd ~/ros2_ws/src
git clone <this repository>        # or copy the teleop_latency_lab folder here
cd ~/ros2_ws
source /opt/ros/humble/setup.bash
colcon build --packages-select teleop_latency_lab
source install/setup.bash
```

## Run: drive it yourself

Terminal 1 (turtlesim window, link and robot agent):
```bash
ros2 launch teleop_latency_lab demo.launch.py delay_ms:=200.0 jitter_ms:=50.0 loss_pct:=5.0
```
Terminal 2:
```bash
source ~/ros2_ws/install/setup.bash
ros2 run teleop_latency_lab operator_station --ros-args -p mode:=keyboard
```
Keys: `w`/`s` forward/back, `a`/`d` turn, space stop, `q` quit and save results.
Change the network live from a third terminal: `ros2 param set /link_sim delay_ms 400.0`

Try it with 0 ms and then 400 ms of delay and notice how much harder the turtle is to control.

## Run: automated experiments

```bash
cd ~/ros2_ws
bash src/teleop_latency_lab/scripts/run_experiments.sh   # about 3 minutes
ros2 run teleop_latency_lab report                       # prints a Markdown table
```
The script runs 8 conditions (0, 50, 100, 200 and 400 ms delay; 100 ms with jitter; 5% and 20% loss) and
writes `results/summary.csv` plus one raw CSV per run.

## Results

Each condition sends about 300 commands at 20 Hz (15 seconds). Delay, jitter and loss are applied to both directions of the link. Times are round-trip times in milliseconds.

| Condition | Sent | Acked | Lost | Loss % | Mean | Median | p95 | Max |
|---|---|---|---|---|---|---|---|---|
| No added delay | 299 | 299 | 0 | 0.00 | 3.49 | 3.43 | 3.73 | 8.61 |
| 50 ms delay | 299 | 299 | 0 | 0.00 | 103.18 | 103.14 | 103.43 | 105.29 |
| 100 ms delay | 299 | 299 | 0 | 0.00 | 203.41 | 203.42 | 203.63 | 205.51 |
| 200 ms delay | 299 | 299 | 0 | 0.00 | 403.45 | 403.09 | 405.08 | 405.22 |
| 400 ms delay | 299 | 299 | 0 | 0.00 | 803.74 | 803.75 | 803.93 | 804.66 |
| 100 ms delay, +/-50 ms jitter | 299 | 299 | 0 | 0.00 | 203.78 | 199.37 | 277.49 | 297.67 |
| 100 ms delay, 5% loss | 299 | 273 | 26 | 8.70 | 203.43 | 203.42 | 203.69 | 205.70 |
| 100 ms delay, 20% loss | 299 | 202 | 97 | 32.44 | 204.48 | 204.50 | 204.69 | 205.56 |

### What the numbers show
- **Round trip is about twice the one-way delay** in every case (100 ms gives about 203 ms, 400 ms gives about 804 ms), because the command and its acknowledgement each cross the link. The 3.5 ms baseline is the overhead of the software itself.
- **Jitter hides in the average.** With 100 ms delay and +/-50 ms jitter, the mean (203.8 ms) is almost unchanged, but the 95th percentile rises to 277 ms and the maximum to 298 ms, against about 204 and 206 ms without jitter. For control, the worst cases matter more than the mean.
- **Packet loss removes commands; it does not slow the others.** The mean stays near 203 to 204 ms while commands disappear.
- **Observed loss is higher than the setting.** A command counts as lost if either it or its acknowledgement is dropped, so 5% and 20% per direction give an expected loss of about 9.8% and 36% (1 - (1 - p)^2). The measured 8.7% and 32.4% are consistent with that.


## What to expect
- With no loss, RTT should be close to **2 x the one-way delay**, since commands and acknowledgements each cross the link.
- Packet loss shows up as lost commands rather than higher latency.
- Jitter widens the gap between the median and the 95th percentile.

## Tests

```bash
python3 -m unittest discover -s test
```
Covers the delay queue, delay and loss models, statistics, deadman logic and key mapping.

## Limitations
- The network is simulated inside ROS on one machine, not a real network.
- turtlesim is a simple 2D simulator, not a real robot.
- Latency is measured from command to acknowledgement at the robot agent, not to physical motion.
- Use decimal values for parameters (for example `100.0`, not `100`).
