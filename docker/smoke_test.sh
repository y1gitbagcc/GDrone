#!/bin/bash
# Runs inside the container (CI): the simulation starts, every bridge delivers data, the drone flies without GPS,
# everything closes, and the window drives a second run. Screenshots and logs go to $1.
set -eo pipefail
S=${GDRONE_SCRIPTS:-$HOME/drone_ws/src/gdrone_v1_sim/scripts}
HERE=$(cd "$(dirname "$0")" && pwd)
OUT=${1:-/tmp/smoke}
mkdir -p "$OUT"
collect() { cp /tmp/gdrone_v1_sim/*.log /tmp/gdrone.out /tmp/gdrone_flight.json "$OUT"/ 2>/dev/null || true; }
trap collect EXIT

echo "== 1. start the simulation"
python3 -u $S/GDrone.py --headless --world indoor_corridor --depth 320x200@10 --color 640x360@10 > /tmp/gdrone.out 2>&1 &
SIM=$!
for _ in $(seq 150); do
    grep -q '^READY' /tmp/gdrone.out && break
    kill -0 $SIM 2>/dev/null || break
    sleep 2
done
cat /tmp/gdrone.out
grep -q '^READY' /tmp/gdrone.out
grep -q 'PX4 connected' /tmp/gdrone.out

echo "== 2. data on every bridge"
bash -c 'source /opt/ros/jazzy/setup.bash && source "$HOME/uav_ws/install/local_setup.bash" && python3 "$0"' "$HERE/check_topics.py"

echo "== 3. fly (optical flow + lidar)"
python3 -u $S/sitl_offboard_test.py 1.2 10

echo "== 4. stop"
kill -TERM $SIM
wait $SIM
sleep 2
if pgrep -af 'bin/px4|gz sim|parameter_bridge'; then echo "processes left behind"; exit 1; fi
collect

echo "== 5. the window"
GDRONE_SCRIPTS=$S python3 "$HERE/check_gui.py" "$OUT"
echo "ALL CHECKS PASSED"
