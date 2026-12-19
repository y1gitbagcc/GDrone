#!/usr/bin/env python3
"""Flight check without GPS (offboard, local position only): arm -> climb -> hover -> LAND -> auto disarm.
Usage (simulation already running): sitl_offboard_test.py [height_m] [hover_s]
Writes the data to $FLIGHT_OUT (default /tmp/gdrone_flight.json) and exits 0 when the flight was good.
Durations are in PX4 time, so a slow computer only takes longer."""
import json
import math
import os
import statistics as st
import sys
import time

from pymavlink import mavutil

alt = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
hold = float(sys.argv[2]) if len(sys.argv) > 2 else 15.0
OUT = os.environ.get("FLIGHT_OUT", "/tmp/gdrone_flight.json")

m = mavutil.mavlink_connection("udpin:0.0.0.0:14550", source_system=255)
if m.wait_heartbeat(timeout=90) is None:
    sys.exit("FLIGHT FAILED: no heartbeat from PX4 on UDP 14550")
print("PX4 connected")
T = (m.target_system, m.target_component)


def interval(msg_id, hz):
    m.mav.command_long_send(*T, 511, 0, msg_id, int(1e6 / hz), 0, 0, 0, 0, 0)


for msg_id, hz in ((32, 20), (30, 20), (230, 5), (245, 5), (132, 10), (1, 2), (106, 10)):
    interval(msg_id, hz)


def cmd(command, *p):
    m.mav.command_long_send(*T, command, 0, *(list(p) + [0] * (7 - len(p))))


setpoint = dict(z=0.0)


def send_setpoint():
    # position setpoint in NED; the type mask uses x, y, z only
    m.mav.set_position_target_local_ned_send(0, *T, mavutil.mavlink.MAV_FRAME_LOCAL_NED, 0b0000111111111000,
                                             0, 0, setpoint["z"], 0, 0, 0, 0, 0, 0, 0, 0)


D = dict(t=[], x=[], y=[], z=[], vz=[], roll=[], pitch=[], range=[], estimator=[], armed=[], flow=[])
state = dict(now=None, armed=False)        # now = PX4 time, s


def handle(msg):
    kind = msg.get_type()
    if kind == "LOCAL_POSITION_NED":
        state["now"] = msg.time_boot_ms / 1000
        for key, value in (("t", state["now"]), ("x", msg.x), ("y", msg.y), ("z", -msg.z), ("vz", -msg.vz), ("armed", state["armed"])):
            D[key].append(value)
    elif kind == "ATTITUDE":
        D["roll"].append(math.degrees(msg.roll))
        D["pitch"].append(math.degrees(msg.pitch))
    elif kind == "DISTANCE_SENSOR":
        D["range"].append((state["now"], msg.current_distance / 100.0))
    elif kind == "OPTICAL_FLOW_RAD":
        D["flow"].append((state["now"], msg.quality, msg.distance))
    elif kind == "ESTIMATOR_STATUS":
        D["estimator"].append((state["now"], msg.flags))
    elif kind == "HEARTBEAT" and msg.get_srcSystem() == m.target_system:
        state["armed"] = bool(msg.base_mode & 128)
    elif kind == "STATUSTEXT":
        print("  PX4:", msg.text.strip())


def pump(seconds, send=True, until=None):
    """Keep the link alive for `seconds` of PX4 time, or until `until()` is true."""
    start = state["now"]
    give_up = time.time() + 60 + 10 * seconds
    while time.time() < give_up:
        if start is None:
            start = state["now"]
        elif state["now"] - start >= seconds:
            return
        if until is not None and until():
            return
        m.mav.heartbeat_send(6, 8, 0, 0, 0)
        if send:
            send_setpoint()
        msg = m.recv_match(blocking=True, timeout=0.05)
        while msg is not None:
            handle(msg)
            msg = m.recv_match(blocking=False)


print("waiting 20 s for the estimator (setpoint stream open)")
pump(20)
cmd(176, 1, 6, 0)          # offboard mode
pump(1)
for _ in range(5):         # arm, retrying while the estimator settles
    cmd(400, 1)
    pump(3, until=lambda: state["armed"])
    if state["armed"]:
        break
print("armed:", state["armed"])
if not state["armed"]:
    sys.exit("FLIGHT FAILED: PX4 did not arm")

setpoint["z"] = -alt
pump(14)
first = len(D["t"])
print(f"hovering for {hold:.0f} s")
pump(hold)
last = len(D["t"])                   # the hover samples; on the ground the flow estimate drifts and says nothing
zs, xs, ys = D["z"][first:last], D["x"][first:last], D["y"][first:last]
cmd(21)                    # LAND
print("landing")
pump(60, send=False, until=lambda: not state["armed"])
disarmed = not state["armed"]
pump(2, send=False)

json.dump(D, open(OUT, "w"))
result = dict(height_target=alt, height_mean=st.mean(zs), height_std=st.pstdev(zs),
              xy_wander=math.hypot(max(xs) - min(xs), max(ys) - min(ys)),
              disarmed_after_landing=disarmed)
print(json.dumps(result, indent=1))
ok = disarmed and abs(result["height_mean"] - alt) < 0.3 and result["height_std"] < 0.2
print("FLIGHT OK" if ok else "FLIGHT FAILED")
sys.exit(0 if ok else 1)
