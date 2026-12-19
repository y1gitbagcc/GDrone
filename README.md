<p align="center"><img src="gdrone_v1_sim/assets/logo.png" width="120" alt="GDrone logo"></p>

# GDrone V1 — GPS-free indoor drone simulation

One command starts a chosen indoor world, the GDrone V1 quadrotor, PX4 SITL and the ROS 2 bridges.
Gazebo Harmonic · PX4 · ROS 2 Jazzy · XRCE-DDS. No GPS: PX4 holds position with optical flow and a downward lidar.

## Quick start (Linux + Docker)

```bash
git clone https://github.com/y1gitbagcc/GDrone.git
cd GDrone
./run.sh
```

The first run builds the image (20–40 minutes, about 12 GB of free disk). Then the launcher window opens:
choose the world and camera modes, press **Start**, press **Stop** to close everything.

You need:

- Linux with a desktop (X11 or XWayland) and Docker (`sudo apt install docker.io`, then
  `sudo usermod -aG docker $USER` and log in again).
- Graphics: Intel/AMD work out of the box. NVIDIA needs the
  [NVIDIA Container Toolkit](https://docs.nvidia.com/datacenter/cloud-native/container-toolkit/latest/install-guide.html).
  `GDRONE_GPU=nvidia|dri|software` overrides the choice.

## Command line

```bash
./run.sh --list                                        # worlds and camera modes
./run.sh --world indoor_maze                           # start without the window
./run.sh --depth-mode binned --depth 640x400@60 --color 1920x1080@30
./run.sh --headless                                    # no Gazebo window (also works on a server)
./run.sh shell                                         # second terminal: a shell inside the running simulation
./run.sh build                                         # rebuild after git pull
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

The container uses the host network, so these are also visible to ROS 2 on your computer (same `ROS_DOMAIN_ID`).
MAVLink is on UDP 14550, where QGroundControl finds it.

## Test flight

With the simulation running:

```bash
./run.sh shell
python3 ~/drone_ws/src/gdrone_v1_sim/scripts/sitl_offboard_test.py 1.2 30   # climb to 1.2 m, hover 30 s, land
```

## Without Docker

Ubuntu 24.04 with ROS 2 Jazzy, Gazebo Harmonic, [PX4](https://github.com/PX4/PX4-Autopilot) and a workspace
(default `~/uav_ws`, override with `PX4_MSGS_WS`) holding `px4_msgs` and the Micro XRCE-DDS Agent. The exact versions
are at the top of [docker/Dockerfile](docker/Dockerfile).

```bash
mkdir -p ~/drone_ws/src && cp -r gdrone_v1_sim ~/drone_ws/src/
~/drone_ws/src/gdrone_v1_sim/px4/install_to_px4.sh ~/PX4-Autopilot
cd ~/drone_ws && source /opt/ros/jazzy/setup.bash && colcon build
src/gdrone_v1_sim/scripts/GDrone_gui.py
```

## What to expect

- Camera images and depth are rendered from Gazebo geometry; no stereo matching is simulated, and the three
  depth modes give the same image.
- Motor thrust comes from a manufacturer table, not from bench measurements.
- Cameras are rendered only while something subscribes to them. While viewed, heavy modes make the simulation run
  slower than real time.
- Flying needs a graphics card. Without one the simulation runs far below real time and, because Gazebo does not wait
  for PX4, the drone can become unstable.
- Tested on Ubuntu 24.04. Windows and macOS are not tested.

The previous GDrone simulation (P2505 build) is kept, unchanged, in [legacy/](legacy/).

License: [MIT](LICENSE).
