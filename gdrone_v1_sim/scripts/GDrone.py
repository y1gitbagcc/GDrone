#!/usr/bin/env python3
"""GDrone V1 simulation: chosen world + drone + PX4 + bridges, in one command.

It starts: Gazebo (world), the drone, PX4 (no GPS: optical flow + lidar), the XRCE-DDS agent (/fmu/... topics),
the Gazebo -> ROS 2 bridge (cameras, lidar, IMU) and TF from PX4's position estimate.

Examples:
  GDrone.py                                          corridor, with the Gazebo window
  GDrone.py --world indoor_maze
  GDrone.py --world ~/my_world.sdf                   a world file of your own
  GDrone.py --depth 1280x800@15 --color 640x480@30
  GDrone.py --depth-mode binned --depth 640x400@60
  GDrone.py --list                                   worlds and camera modes
Stop with Ctrl+C (only what this script started is closed).
"""
import argparse
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

HOME = Path.home()
HERE = Path(__file__).resolve().parent
PKG = HERE.parent


def find_workspace():
    """The colcon workspace this package was built in (GDRONE_WS overrides)."""
    if os.environ.get("GDRONE_WS"):
        return Path(os.environ["GDRONE_WS"])
    built = [p for p in (PKG.parent, PKG.parent.parent) if (p / "install/gdrone_v1_sim").exists()]
    return built[0] if built else HOME / "drone_ws"


WS = find_workspace()
# setup.sh records which PX4, px4_msgs and XRCE agent it found or built here (environment variables still win)
CONFIG = WS / "external/gdrone.env"
if CONFIG.exists():
    for line in CONFIG.read_text().splitlines():
        key, _, value = line.partition("=")
        if value:
            os.environ.setdefault(key, value)
PX4 = Path(os.environ.get("PX4_DIR") or HOME / "PX4-Autopilot")
BUILD = PX4 / "build/px4_sitl_default"
GZ = PX4 / "Tools/simulation/gz"
RUN = Path("/tmp/gdrone_v1_sim")          # temporary model copy and process output
PX4_WS = Path(os.environ.get("PX4_MSGS_WS") or (WS if (WS / "install/px4_msgs").exists() else HOME / "uav_ws"))   # px4_msgs + XRCE agent
XRCE_BIN = os.environ.get("UXRCE_BIN") or shutil.which("MicroXRCEAgent") or str(PX4_WS / "install/microxrcedds_agent/bin/MicroXRCEAgent")
NAME = "gdrone_v1_0"

# Orbbec Gemini 2 datasheet v1.0, page 3
_UNBINNED = {"1280x800": (5, 10, 15, 30), "640x400": (5, 10, 15, 30), "320x200": (5, 10, 15, 30)}
DEPTH_MODES = {     # --depth-mode : (datasheet name, description, {resolution: frame rates})
    "dense":  ("Unbinned Dense", "highest depth quality; range 0.15-10 m, best 0.2-5 m", _UNBINNED),
    "sparse": ("Unbinned Sparse", "balanced quality and power; range 0.15-10 m, best 0.2-5 m", _UNBINNED),
    "binned": ("Binned Sparse", "low power, 60 fps, small blind zone; best 0.15-2.5 m",
               {"640x400": (5, 10, 15, 30, 60), "320x200": (5, 10, 15, 30, 60)}),
}
COLOR_HFOV = {"1920x1080": 86, "1280x720": 86, "640x360": 86, "640x480": 63}     # horizontal field of view, degrees
COLOR_FPS = (5, 10, 15, 30, 60)
DEPTH_HFOV = 91


def worlds():
    out = {}
    for f in sorted((GZ / "worlds").glob("*.sdf")):
        t = f.read_text(errors="ignore")
        m = re.search(r"<world\s+name=['\"]([^'\"]+)", t)
        out[f.stem] = dict(file=f, name=m.group(1) if m else f.stem, textured="albedo_map" in t)
    return out


def own_world(path):
    """A world file of the user's own: a copy that PX4 can fly in, described like the entries of worlds().
    The original file is only read."""
    try:
        tree = ET.parse(path)
    except (OSError, ET.ParseError) as e:
        sys.exit(f"ERROR: cannot read the world file {path}: {e}")
    world = tree.getroot().find("world")
    if world is None or not world.get("name"):
        sys.exit(f"ERROR: {path.name} has no <world name=...> element; it must be an SDF world file.")
    # the world gets exactly PX4's Gazebo plugins (IMU, optical flow, cameras...); a list of its own is replaced
    for plugin in world.findall("plugin"):
        world.remove(plugin)
    for plugin in ET.parse(PX4 / "src/modules/simulation/gz_bridge/server.config").getroot().iter("plugin"):
        if plugin.get("entity_type") == "world":
            ET.SubElement(world, "plugin", filename=plugin.get("filename"), name=plugin.get("name")).extend(list(plugin))
    for physics in world.findall("physics"):          # PX4 expects 250 Hz physics steps
        world.remove(physics)
    physics = ET.SubElement(world, "physics", type="ode")
    for tag, value in (("max_step_size", "0.004"), ("real_time_factor", "1.0"), ("real_time_update_rate", "250")):
        ET.SubElement(physics, tag).text = value
    for element in world.iter():
        text = (element.text or "").strip()
        if "@TEXDIR@" in text:                        # a copy of one of the worlds that come with this package
            element.text = text.replace("@TEXDIR@", str(PKG / "worlds/textures"))
        elif text and len(text) < 200 and "\n" not in text and "://" not in text and (path.parent / text).is_file():
            element.text = str(path.parent / text)    # relative to the original file, not to the copy
    copy = RUN / "world.sdf"
    tree.write(copy, encoding="UTF-8", xml_declaration=True)
    return dict(file=copy, name=world.get("name"), textured="albedo_map" in copy.read_text())


def print_list():
    print("Worlds (--world):  * = textured floor (needed for optical flow flight)")
    for k, v in worlds().items():
        print(f"  {'*' if v['textured'] else ' '} {k}")
    print("  Your own world: --world path/to/file.sdf")
    print("\nDepth + infrared (--depth-mode MODE --depth WIDTHxHEIGHT@FPS), 91 deg horizontal:")
    for mode, (long_name, description, table) in DEPTH_MODES.items():
        print(f"  {mode:7s} {long_name}: {description}")
        for k, v in table.items():
            print(f"      {k:10s} @ {', '.join(map(str, v))}")
    print("  (In simulation the three modes give the same image; only the allowed resolutions and rates differ.)")
    print("\nColor (--color):")
    for k, h in COLOR_HFOV.items():
        print(f"    {k:10s} @ {', '.join(map(str, COLOR_FPS))}   {h} deg horizontal")


def parse_mode(text, table, what):
    """'640x400@30' -> (640, 400, 30), checked against {resolution: frame rates}."""
    m = re.fullmatch(r"(\d+x\d+)(?:@(\d+))?", text)
    if not m or m.group(1) not in table:
        sys.exit(f"ERROR: no {what} mode '{text}'. Choices: {', '.join(table)} (see --list)")
    size, fps = m.group(1), int(m.group(2) or 30)
    if fps not in table[size]:
        sys.exit(f"ERROR: {what} {size} has no {fps} fps. Available: {', '.join(map(str, table[size]))}")
    w, h = map(int, size.split("x"))
    return w, h, fps


def write_model(depth, color):
    """Temporary copy of the packaged model with the chosen camera modes (the PX4 tree is not touched)."""
    src, dst = PKG / "models/gdrone_v1", RUN / "models/gdrone_v1"
    shutil.rmtree(dst, ignore_errors=True)
    dst.mkdir(parents=True)
    os.symlink(src / "meshes", dst / "meshes")
    shutil.copy(src / "model.config", dst / "model.config")
    tree = ET.parse(src / "model.sdf")
    settings = {"orbbec_rgb": (color, COLOR_HFOV[f"{color[0]}x{color[1]}"])}
    for sensor in ("orbbec_depth", "orbbec_left_ir", "orbbec_right_ir"):
        settings[sensor] = (depth, DEPTH_HFOV)
    n = 0
    for s in tree.getroot().iter("sensor"):
        if s.get("name") in settings:
            (w, h, fps), hfov = settings[s.get("name")]
            s.find("update_rate").text = str(fps)
            s.find("camera/horizontal_fov").text = f"{math.radians(hfov):.4f}"
            s.find("camera/image/width").text = str(w)
            s.find("camera/image/height").text = str(h)
            n += 1
    assert n == 4, f"expected 4 camera sensors, found {n}"
    tree.write(dst / "model.sdf", encoding="UTF-8", xml_declaration=True)
    return dst / "model.sdf"


processes = []


def spawn(cmd, log, env, ros=False, **kw):
    if ros:
        cmd = ["bash", "-c", f'source /opt/ros/jazzy/setup.bash && source "{PX4_WS}/install/local_setup.bash" && source "{WS}/install/local_setup.bash" && exec "$0" "$@"', *cmd]
    p = subprocess.Popen(cmd, stdout=open(RUN / log, "w"), stderr=subprocess.STDOUT,
                         env=env, start_new_session=True, **kw)
    processes.append(p)
    return p


def group_alive(p):
    p.poll()
    try:
        os.killpg(p.pid, 0)
        return True
    except ProcessLookupError:
        return False


def shutdown():
    for sig, seconds in ((signal.SIGINT, 4), (signal.SIGTERM, 4), (signal.SIGKILL, 2)):
        alive = [p for p in reversed(processes) if group_alive(p)]
        if not alive:
            return
        for p in alive:
            try:
                os.killpg(p.pid, sig)
            except ProcessLookupError:
                pass
        end = time.time() + seconds
        while time.time() < end and any(group_alive(p) for p in alive):
            time.sleep(0.2)


def wait_for(condition, seconds, what, log, proc=None):
    end = time.time() + seconds
    while time.time() < end:
        if condition():
            return
        if proc is not None and proc.poll() is not None:
            break
        time.sleep(1)
    sys.exit(f"ERROR: {what} did not start. Details: {RUN / log}")


def gz(env, *args, timeout=25):
    try:
        return subprocess.run(["gz", *args], env=env, capture_output=True, text=True, timeout=timeout).stdout
    except subprocess.TimeoutExpired:
        return ""


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--world", default="indoor_corridor",
                    help="world name, or the path of your own .sdf file (default: indoor_corridor)")
    ap.add_argument("--depth-mode", choices=tuple(DEPTH_MODES),
                    help="depth working mode (default: dense; binned when the rate is 60)")
    ap.add_argument("--depth", default="640x400@30", help="depth + infrared resolution@fps (default: 640x400@30)")
    ap.add_argument("--color", default="1280x720@30", help="color camera resolution@fps (default: 1280x720@30)")
    ap.add_argument("--headless", action="store_true", help="do not open the Gazebo window")
    ap.add_argument("--list", action="store_true", help="print worlds and camera modes, then exit")
    sys.stdout.reconfigure(line_buffering=True)      # lines arrive immediately even when piped to the window
    a = ap.parse_args()
    if a.list:
        return print_list()

    all_worlds = worlds()
    world_file = None
    if a.world not in all_worlds:
        if not a.world.endswith((".sdf", ".world")):
            sys.exit(f"ERROR: no world '{a.world}'. Available: {', '.join(all_worlds)}, or the path of your own .sdf file")
        world_file = Path(a.world).expanduser().resolve()
        if not world_file.is_file():
            sys.exit(f"ERROR: world file not found: {world_file}")
    mode = a.depth_mode or ("binned" if a.depth.endswith("@60") else "dense")
    depth = parse_mode(a.depth, DEPTH_MODES[mode][2], f"depth ({mode})")
    color = parse_mode(a.color, {k: COLOR_FPS for k in COLOR_HFOV}, "color")
    if not (BUILD / "bin/px4").exists() or not (BUILD / "etc/init.d-posix/airframes/4902_gz_gdrone_v1").exists():
        sys.exit(f"ERROR: PX4 is not built in {PX4}. Run ./setup.sh (or {PKG}/px4/install_to_px4.sh).")
    if not (WS / "install/gdrone_v1_sim").exists():
        sys.exit(f"ERROR: the ROS package is not built. Run ./setup.sh (or: cd {WS} && colcon build).")
    if subprocess.run(["pgrep", "-f", "bin/px4"], capture_output=True).returncode == 0:
        sys.exit("ERROR: PX4 is already running; close it first.")
    if subprocess.run(["pgrep", "-f", "gz sim.*\\.sdf"], capture_output=True).returncode == 0:
        sys.exit("ERROR: Gazebo is already running; close it first.")
    if not (PX4_WS / "install/px4_msgs").exists():
        sys.exit(f"ERROR: px4_msgs not found in {PX4_WS}. Run ./setup.sh or set PX4_MSGS_WS.")

    if mode == "binned":
        print("Note: in binned mode the real camera works best at 0.15-2.5 m (the simulation does not degrade farther away).")
    if depth[:2] == (1280, 800) or color[:2] == (1920, 1080) or 60 in (depth[2], color[2]):
        print("Note: heavy mode; the simulation may run slower than real time.")
    RUN.mkdir(parents=True, exist_ok=True)
    world = own_world(world_file) if world_file else all_worlds[a.world]
    if not world["textured"]:
        print(f"WARNING: the floor of '{a.world}' is untextured; without GPS the drone may drift in flight.")
    model = write_model(depth, color)
    w = world["name"]
    env = dict(os.environ, GZ_IP="127.0.0.1")
    env["GZ_SIM_RESOURCE_PATH"] = f"{RUN}/models:{GZ}/models:{GZ}/worlds"
    if world_file:                                    # models and meshes next to the user's world file
        env["GZ_SIM_RESOURCE_PATH"] += f":{world_file.parent}:{world_file.parent / 'models'}"
    env["GZ_SIM_SYSTEM_PLUGIN_PATH"] = str(BUILD / "src/modules/simulation/gz_plugins")
    env["GZ_SIM_SERVER_CONFIG_PATH"] = str(PX4 / "src/modules/simulation/gz_bridge/server.config")

    signal.signal(signal.SIGTERM, signal.default_int_handler)
    signal.signal(signal.SIGHUP, signal.default_int_handler)
    try:
        print(f"World: {a.world} | depth {a.depth} ({mode}) | color {a.color}")
        server = spawn(["gz", "sim", "--verbose=1", "-r", "-s", str(world["file"])], "gazebo.log", env)
        wait_for(lambda: f"/world/{w}/clock" in gz(env, "topic", "-l"), 90, "Gazebo", "gazebo.log", server)
        request = f'name: "{NAME}", allow_renaming: false, sdf_filename: "{model}"'
        wait_for(lambda: "data: true" in gz(env, "service", "-s", f"/world/{w}/create", "--reqtype", "gz.msgs.EntityFactory",
                                            "--reptype", "gz.msgs.Boolean", "--timeout", "20000", "--req", request),
                 60, "the drone model", "gazebo.log", server)
        if not a.headless:
            spawn(["gz", "sim", "-g"], "gazebo_gui.log", env)

        port = os.environ.get("PX4_UXRCE_DDS_PORT", "8888")
        agent = None
        if subprocess.run(["bash", "-c", f"ss -lun | grep -q ':{port} '"]).returncode == 0:
            print(f"XRCE-DDS: using the agent already running on port {port} (it will not be closed).")
        else:
            if not Path(XRCE_BIN).exists():
                sys.exit(f"ERROR: MicroXRCEAgent not found ({XRCE_BIN}). Set UXRCE_BIN to its path.")
            lib = Path(XRCE_BIN).parent.parent / "lib"       # an agent from a workspace finds its library this way
            agent_env = dict(env, LD_LIBRARY_PATH=f"{lib}:{env.get('LD_LIBRARY_PATH', '')}")
            agent = spawn([XRCE_BIN, "udp4", "-p", port], "xrce.log", agent_env, ros=True)

        px4_env = dict(env, PX4_SYS_AUTOSTART="4902", PX4_SIM_MODEL="gz_gdrone_v1",
                       PX4_GZ_WORLD=w, PX4_GZ_MODEL_NAME=NAME)
        px4 = spawn(["../bin/px4"], "px4.log", px4_env, cwd=BUILD / "rootfs", stdin=subprocess.PIPE)
        wait_for(lambda: "Startup script returned successfully" in (RUN / "px4.log").read_text(errors="ignore"),
                 90, "PX4", "px4.log", px4)

        spawn(["ros2", "launch", "gdrone_v1_sim", "sim_bridge.launch.py", f"world:={w}", f"model:={NAME}", "tf_source:=px4"],
              "ros_bridge.log", env, ros=True)
        spawn([sys.executable, "-u", str(HERE / "px4_tf_bridge.py"), "--ros-args", "-p", "use_sim_time:=true"],
              "tf.log", env, ros=True)

        def fmu_up():
            return "successfully created rt/fmu/out" in (RUN / "px4.log").read_text(errors="ignore")
        end = time.time() + 60
        while time.time() < end and not fmu_up():
            time.sleep(1)
        print("XRCE-DDS: PX4 connected, /fmu topics are up." if fmu_up()
              else f"WARNING: PX4 could not connect to the XRCE agent (see {RUN}/px4.log).")

        if not a.headless:
            gz(env, "topic", "-t", "/gui/track", "-m", "gz.msgs.CameraTrack", "-p",
               f"track_mode: FOLLOW, follow_target: {{name: '{NAME}'}}, follow_offset: {{x: -1.2, y: -1.2, z: 0.8}}, "
               "follow_pgain: 1.0, track_pgain: 1.0")

        print("READY.  PX4: /fmu/in/*, /fmu/out/*   Cameras: /camera/{color,depth,left_ir,right_ir}/image_raw   Lidar: /mtf/range_scan")
        print("Press Ctrl+C to stop.")

        while True:
            if px4.poll() is not None or server.poll() is not None:
                print(f"ERROR: PX4 or Gazebo exited. Details: {RUN}")
                return 1
            if agent is not None and agent.poll() is not None:
                print(f"WARNING: the XRCE agent exited; /fmu topics stopped (see {RUN}/xrce.log).")
                agent = None
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nstopping...")
        return 0
    finally:
        for s in (signal.SIGINT, signal.SIGTERM, signal.SIGHUP):
            signal.signal(s, signal.SIG_IGN)      # a second Ctrl+C / Stop must not interrupt the cleanup
        shutdown()


if __name__ == "__main__":
    sys.exit(main())
