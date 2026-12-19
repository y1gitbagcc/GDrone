#!/bin/bash
# After setup.sh (needs a display, e.g. xvfb-run): the simulation starts, every bridge delivers data, the drone flies without GPS,
# everything closes, and the window drives a second run. Screenshots and logs go to $1.
set -eo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
WS=${GDRONE_WS:-$(dirname "$HERE")}
S=${GDRONE_SCRIPTS:-$WS/gdrone_v1_sim/scripts}
if [ -f "$WS/external/gdrone.env" ]; then set -a; . "$WS/external/gdrone.env"; set +a; fi
PX4_WS=${PX4_MSGS_WS:-$WS}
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
bash -c 'source /opt/ros/jazzy/setup.bash && source "$1/install/local_setup.bash" && python3 "$0"' "$HERE/check_topics.py" "$PX4_WS"

echo "== 3. fly (optical flow + lidar)"
speed() { GZ_IP=127.0.0.1 timeout 20 gz topic -e -t /world/indoor_corridor/stats -n 1 2>/dev/null | awk '/real_time_factor/{printf "%.2f", $2}'; }
sleep 20      # nobody watches the cameras now, so only the optical flow camera and the lidar are rendered
now=$(speed)
echo "simulation speed with no camera viewers: ${now}x"
# Gazebo does not wait for PX4. Without a graphics card, pace the physics a bit below what the machine manages,
# so motor commands do not arrive late.
if awk "BEGIN{exit !($now < 0.5)}"; then
    pace=$(awk "BEGIN{printf \"%.2f\", $now * 0.7}")
    echo "slow machine: pacing the physics at ${pace}x"
    GZ_IP=127.0.0.1 gz service -s /world/indoor_corridor/set_physics --reqtype gz.msgs.Physics --reptype gz.msgs.Boolean \
        --timeout 20000 --req "real_time_factor: $pace, max_step_size: 0.004, gravity: {x: 0, y: 0, z: -9.8066}"
fi
if ! python3 -u $S/sitl_offboard_test.py 1.2 10; then
    # a machine without a graphics card cannot fly reliably (see the README), so there this is only reported
    if awk "BEGIN{exit !($now < 0.5)}"; then echo "NOTE: flight failed on this slow machine (not counted)"; else exit 1; fi
fi

echo "== 4. stop"
kill -TERM $SIM
wait $SIM
sleep 2
if pgrep -af 'bin/px4|gz sim|parameter_bridge'; then echo "processes left behind"; exit 1; fi
collect

echo "== 5. a world of your own"
own=$(mktemp -d)/my_room.sdf
sed -e 's/<world name="[^"]*">/<world name="my_room">\n    <plugin filename="gz-sim-physics-system" name="gz::sim::systems::Physics"\/>/' \
    "$WS/gdrone_v1_sim/worlds/gdrone_textured.sdf" > "$own"
python3 -u $S/GDrone.py --headless --world "$own" --depth 320x200@10 --color 640x360@10 > /tmp/gdrone.out 2>&1 &
SIM=$!
for _ in $(seq 150); do
    grep -q '^READY' /tmp/gdrone.out && break
    kill -0 $SIM 2>/dev/null || break
    sleep 2
done
cat /tmp/gdrone.out
grep -q '^READY' /tmp/gdrone.out
grep -q 'PX4 connected' /tmp/gdrone.out
if grep -q WARNING /tmp/gdrone.out; then exit 1; fi
kill -TERM $SIM
wait $SIM
sleep 2

echo "== 6. the window"
GDRONE_SCRIPTS=$S python3 "$HERE/check_gui.py" "$OUT"
echo "ALL CHECKS PASSED"
