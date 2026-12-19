<p align="center"><img src="gdrone_v1_sim/assets/logo.png" width="120" alt="GDrone logo"></p>

# GDrone V1 — GPS-free indoor drone simulation

One command starts a chosen indoor world, the GDrone V1 quadrotor, PX4 SITL and the ROS 2 bridges.
Gazebo Harmonic · PX4 · ROS 2 Jazzy · XRCE-DDS. No GPS: PX4 holds position with optical flow and a downward lidar.

## Quick start (Ubuntu 24.04)

```bash
git clone https://github.com/y1gitbagcc/GDrone.git
cd GDrone
./setup.sh      # once: 20-40 minutes, asks for your sudo password
./run.sh        # opens the launcher window
```

In the window choose the world and camera modes, press **Start**, press **Stop** to close everything.

You need Ubuntu 24.04 on a 64-bit PC and, for flying, a graphics card. A computer with nothing installed needs about
10 GB of free disk.

`setup.sh` uses what you already have and only gets what is missing:

| Piece | If you have it | If not |
|---|---|---|
| ROS 2 Jazzy, Gazebo Harmonic, build tools | used as they are | installed with `apt` (asks for your sudo password) |
| PX4 in `~/PX4-Autopilot` (or `PX4_DIR`) | the GDrone airframe, model and worlds are added and SITL is rebuilt; its version is not changed | the tested version is downloaded into `external/` |
| Micro XRCE-DDS Agent | used | built in this folder |
| `px4_msgs` matching your PX4 | used | built in this folder |

It is safe to run again, for example after `git pull`.

If yours are somewhere else, give the paths. Without them the script searches, asks when it finds nothing, and
remembers the answer for the next run:

```bash
./setup.sh --px4 ~/code/PX4-Autopilot --agent ~/px4_ws --msgs ~/px4_ws
```

| Option | What to give |
|---|---|
| `--px4` | your `PX4-Autopilot` folder |
| `--agent` | the `MicroXRCEAgent` program, or the workspace that contains it |
| `--msgs` | a ROS 2 workspace with a built `px4_msgs` for that PX4 |

`download` instead of a path leaves yours alone and gets the tested version, e.g. `./setup.sh --px4 download`.

## Command line

```bash
./run.sh --list                                        # worlds and camera modes
./run.sh --world indoor_maze                           # start without the window
./run.sh --depth-mode binned --depth 640x400@60 --color 1920x1080@30
./run.sh --headless                                    # no Gazebo window
```

| Option | Values | Default |
|---|---|---|
| `--world` | `indoor_corridor`, `indoor_maze`, `gdrone_textured`, and PX4's worlds | `indoor_corridor` |
| `--depth-mode` | `dense`, `sparse`, `binned` | `dense` |
| `--depth` | 1280x800, 640x400, 320x200 at 5–30 fps (`binned`: up to 640x400 at 60) | `640x400@30` |
| `--color` | 1920x1080, 1280x720, 640x480, 640x360 at 5–60 fps | `1280x720@30` |
| `--headless` | no Gazebo window | off |

Flying needs a textured floor, so use `indoor_corridor`, `indoor_maze` or `gdrone_textured`.

## Topics

| Topic | Content |
|---|---|
| `/camera/color/image_raw`, `/camera/depth/image_raw` | Orbbec Gemini 2 (simulated) color and depth (`32FC1`, metres) |
| `/camera/left_ir/image_raw`, `/camera/right_ir/image_raw` | infrared pair |
| `/camera/depth/image_raw/points` | point cloud |
| `/mtf/range_scan`, `/imu/data` | downward lidar, IMU |
| `/fmu/in/*`, `/fmu/out/*` | PX4 through XRCE-DDS (`px4_msgs`) |
| `/tf` | `map → odom → base_link` and the drone's frames |

MAVLink is on UDP 14550, where QGroundControl finds it.

## Test flight

With the simulation running, in a second terminal:

```bash
python3 gdrone_v1_sim/scripts/sitl_offboard_test.py 1.2 30      # climb to 1.2 m, hover 30 s, land
```

## What to expect

- Camera images and depth are rendered from Gazebo geometry; no stereo matching is simulated, and the three
  depth modes give the same image.
- Motor thrust comes from a manufacturer table, not from bench measurements.
- Cameras are rendered only while something subscribes to them. While viewed, heavy modes make the simulation run
  slower than real time.
- Flying needs a graphics card. Without one the simulation runs far below real time and, because Gazebo does not wait
  for PX4, the drone can become unstable.
- Ubuntu 24.04 only. Other systems are not supported by `setup.sh`.

The previous GDrone simulation (P2505 build) is kept, unchanged, in [legacy/](legacy/).

License: [MIT](LICENSE).
