<p align="center"><img src="gdrone_v1_sim/assets/logo.png" width="112" alt="GDrone logo"></p>

<h1 align="center">GDrone V1</h1>

<p align="center">An indoor quadrotor that flies without GPS, simulated with PX4, Gazebo and ROS 2.<br>
Ubuntu 24.04 · ROS 2 Jazzy · Gazebo Harmonic · PX4 SITL · XRCE-DDS</p>

<p align="center"><img src="docs/drone.png" width="800" alt="Front view of GDrone V1 in the indoor_corridor world"><br>
<em>GDrone V1 in <code>indoor_corridor</code>: the Gemini 2 depth camera at the front, the battery strapped on top. The front propellers are light grey, the rear ones dark.</em></p>

> **Status: structure in development.** The airframe structure is still being improved, so parts, weights and analysis results may change.

https://github.com/user-attachments/assets/5ec60506-de70-4867-bd5b-cccd5540a14f

*Autonomous exploration of an unknown building in simulation (Gazebo, PX4 SITL): no GPS and no prior map. The drone draws the map at
the bottom left while it flies. Not the final version; the project is still being developed. Also
[on YouTube](https://www.youtube.com/watch?v=Jl3Q6K06_B0).*

One command starts an indoor world, the drone, PX4 and the ROS 2 bridges. There is no GPS: PX4 holds its position with
optical flow and a downward lidar, and everything the drone sees is published on ROS 2 topics.

**Contents:** [Progress](#progress) · [The drone](#the-drone) · [Quick start](#quick-start) · [The window](#the-window) ·
[Command line](#command-line) · [Worlds](#worlds) · [Your own world](#your-own-world) · [Topics](#topics) ·
[Test flight](#test-flight) · [Analysis](#analysis) · [Limits](#limits)

## Progress

*Updated 31 December 2026.* The goal is a drone that is put into a building it has never seen, without GPS and without a
map, explores it by itself, draws a map and comes back. **So far all of this has been flown in simulation only; the real drone
has not flown with it yet.** The autonomy code is not in this repository yet.

<p align="center"><img src="docs/explored_map.png" width="800" alt="The map that the drone drew of an unknown building, with its flight path, over the real floor plan"><br>
<em>A map the drone drew by itself in simulation: 99 % of a 452 m² building in 112 seconds, then back to the start. The real
plan (orange) was laid over it afterwards for comparison; the drone never gets it.</em></p>

**Working in simulation**

- **Exploration:** in 9 of 10 test flights the drone explored the whole building and came home without touching anything,
  in about two minutes each.
- **Mapping (SLAM):** the drone corrects its own position by the walls it sees again. Over 18 recorded flights its position
  error at the return was 0.32 m, against 1.55 m without SLAM.
- **Neural pilot:** our own network flies from the color and depth pictures. It runs on the drone's computer, an Orange Pi
  Zero 3W, and uses its NPU.

**Being worked on**

- A second network that flies like an FPV pilot in acro mode, for faster, banked turns through doors. It still touches
  walls more often than the first one.
- Higher speed: the drone averages about 1.6 m/s while exploring.

**Next**

- First flight of the real drone
- Moving obstacles
- Several drones exploring together

## The drone

<p align="center"><img src="docs/drone_rear.png" width="800" alt="Rear view of GDrone V1 in the indoor_maze world"><br>
<em>From behind, in <code>indoor_maze</code>: the antennas, the carbon plates with the electronics between them, and the PETG legs.</em></p>

| Part | Component |
|---|---|
| Depth camera | **Orbbec Gemini 2**: color, depth, left and right infrared |
| Companion computer | **Orange Pi Zero 3W** |
| Flight controller and ESC | MicoAir743 with a 70 A 4-in-1 ESC (PX4) |
| Optical flow and lidar | MicoAir MTF-02P, facing down |
| Motors | 4 × EMAX ECO II 2306, 2400 KV |
| Propellers | HQProp 5×4.3×3 (5 inch, three blades) |
| Battery | Gens ace LiPo 4S 5000 mAh 60C |
| 5 V supply | Pololu D24V50F5 (5 V, 5 A) |
| Telemetry | 2.4 GHz module |
| Frame | 4 mm carbon main plate with tapered arms, two 2 mm carbon plates, PETG legs and camera bridge, TPU camera mount |
| Take-off weight | about 986 g (from CAD and data sheets, not weighed) |

The simulation models the camera, optical flow, lidar, IMU, barometer and magnetometer. Parts such as the computer and
the battery are there as shape and weight.

## Quick start

```bash
git clone https://github.com/y1gitbagcc/GDrone.git
cd GDrone
./setup.sh      # once
./run.sh        # opens the window
```

You need Ubuntu 24.04 on a 64-bit PC and, for flying, a graphics card.

`setup.sh` uses what you already have and only gets what is missing:

| Piece | If you have it | If not |
|---|---|---|
| ROS 2 Jazzy, Gazebo Harmonic, build tools | used as they are | installed with `apt` (asks for your sudo password) |
| PX4 in `~/PX4-Autopilot` | the GDrone airframe, model and worlds are added and SITL is rebuilt; its version is not changed | the tested version is downloaded into `external/` |
| Micro XRCE-DDS Agent | used | built in this folder |
| `px4_msgs` matching your PX4 | used | built in this folder |

A computer with none of these needs about 10 GB of free disk, and the first installation takes a while.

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

Write `download` instead of a path to leave yours alone and get the tested version, for example
`./setup.sh --px4 download`. It is safe to run `setup.sh` again, for example after `git pull`.

## The window

<p align="center"><img src="docs/window.png" width="480" alt="GDrone launcher window"></p>

Choose the settings and press **Start**. **Stop** closes everything that was started. The line under the buttons shows
`Starting`, `Ready`, `Stopped`, or why it failed.

| Setting | Choices | Default |
|---|---|---|
| World | the [included worlds](#worlds), PX4's worlds, or [your own file](#your-own-world) with **Browse...** | `indoor_corridor` |
| Depth mode | `dense`, `sparse`, `binned` | `dense` |
| Depth resolution and FPS | see [Depth modes](#depth-modes) | 640×400 at 30 |
| Color resolution and FPS | see [Color modes](#color-modes) | 1280×720 at 30 |
| Show Gazebo window | on, off | on |

### Depth modes

These are the working modes in the Gemini 2 data sheet. The two infrared cameras use the same resolution and rate as
depth. Horizontal field of view: 91°.

| Mode | Data sheet name | Resolutions | FPS | Character and range |
|---|---|---|---|---|
| `dense` | Unbinned Dense | 1280×800, 640×400, 320×200 | 5, 10, 15, 30 | highest depth quality; 0.15–10 m, best 0.2–5 m |
| `sparse` | Unbinned Sparse | 1280×800, 640×400, 320×200 | 5, 10, 15, 30 | balanced quality and power; 0.15–10 m, best 0.2–5 m |
| `binned` | Binned Sparse | 640×400, 320×200 | 5, 10, 15, 30, 60 | low power, 60 fps, small blind zone; best 0.15–2.5 m |

In the simulation the three modes give the same image; only the allowed resolutions and rates differ.

### Color modes

| Resolution | Horizontal field of view | FPS |
|---|---|---|
| 1920×1080 | 86° | 5, 10, 15, 30, 60 |
| 1280×720 | 86° | 5, 10, 15, 30, 60 |
| 640×360 | 86° | 5, 10, 15, 30, 60 |
| 640×480 | 63° | 5, 10, 15, 30, 60 |

## Command line

```bash
./run.sh --list                                        # worlds and camera modes
./run.sh --world indoor_maze                           # start without the window
./run.sh --depth-mode binned --depth 640x400@60 --color 1920x1080@30
./run.sh --headless                                    # no Gazebo window
```

Stop with `Ctrl+C`.

## Worlds

| World | What is in it |
|---|---|
| `indoor_corridor` | a long hall with walls, gates, pillars, racks and a crate |
| `indoor_maze` | a maze with chicanes, curved passages and obstacles |
| `indoor_building` | one storey of an office: a corridor with seven rooms, doors and furniture |
| `gdrone_textured` | an empty textured floor |

<p align="center"><img src="docs/world_corridor.png" width="800" alt="The indoor_corridor world from above"><br>
<em><code>indoor_corridor</code>, 50 × 24 m: pillars to weave through, a wall with two gates, a yellow beam to fly under or over, and racks at the far end.</em></p>

<p align="center"><img src="docs/world_maze.png" width="800" alt="The indoor_maze world from above"><br>
<em><code>indoor_maze</code>, 48 × 48 m: a round hub in the middle, with chicanes, curved passages, beams and crates around it.</em></p>

<p align="center"><img src="docs/world_building.png" width="800" alt="The indoor_building world from above"><br>
<em><code>indoor_building</code>, 36 × 16 m: the building of the video and the map above. The doors are 1.2 m wide and 2.1 m high. It has a ceiling that is only visible from below, so you can look in from above.</em></p>

The pictures of the drone and the worlds are Gazebo renders. The drone is posed, not in flight, and two extra lights were
added (not in `indoor_building`), so the colors look brighter than in the simulation window.

PX4's own worlds can be chosen too. Those without a textured floor are marked in the window: without GPS the drone may
drift there.

## Your own world

Give the path of an SDF world file, or press **Browse...** in the window:

```bash
./run.sh --world ~/my_room.sdf
```

The easiest way to begin is a copy of the empty world:

```bash
cp gdrone_v1_sim/worlds/gdrone_textured.sdf ~/my_room.sdf
```

Then add things inside `<world>`. For example, a box 3 m from where the drone starts:

```xml
<model name="box">
  <static>true</static>
  <pose>3 0 0.5 0 0 0</pose>
  <link name="link">
    <collision name="collision"><geometry><box><size>1 1 1</size></box></geometry></collision>
    <visual name="visual"><geometry><box><size>1 1 1</size></box></geometry></visual>
  </link>
</model>
```

What your world needs:

- The file is SDF and has a `<world name="...">` element.
- The drone appears at the origin (0, 0, 0): keep that spot free, with a floor under it.
- A textured floor (`albedo_map`). Optical flow needs something to look at; you get a warning without it.
- A light, otherwise the cameras see black.

Texture and mesh paths may be relative to your file. Models included as `model://name` are searched next to your file,
in a `models/` folder next to it, and among PX4's models.

You do not have to write `<plugin>` or `<physics>` lines. The launcher works on a temporary copy of your file, where it
sets PX4's Gazebo plugins and 250 Hz physics; plugins listed directly under `<world>` are replaced. Your file is not
changed.

## Topics

| Topic | Content |
|---|---|
| `/camera/color/image_raw` | color image |
| `/camera/depth/image_raw` | depth image (`32FC1`, metres) |
| `/camera/depth/image_raw/points` | point cloud |
| `/camera/left_ir/image_raw`, `/camera/right_ir/image_raw` | infrared pair |
| `/mtf/range_scan`, `/imu/data` | downward lidar, IMU |
| `/fmu/in/*`, `/fmu/out/*` | PX4 through XRCE-DDS (`px4_msgs`) |
| `/tf` | `map → odom → base_link` and the drone's frames |

MAVLink is on UDP 14550, where QGroundControl finds it.

## Test flight

With the simulation running, in a second terminal:

```bash
python3 gdrone_v1_sim/scripts/sitl_offboard_test.py 1.2 30      # climb to 1.2 m, hover 30 s, land
```

## Analysis

The airframe was analysed for strength, airflow and vibration with CalculiX and OpenFOAM. These are calculations with
assumed material strengths; none of them has been confirmed by a physical test.

Programs: FreeCAD 26.3, Gmsh 4.15.2, CalculiX 2.23, OpenFOAM v2512, ParaView 5.11.2 and Python 3.12. The
[settings used](docs/ANALYSIS.md#settings) are listed in the details.

<p align="center"><img src="docs/analysis_strength.png" width="800" alt="Safety factor map of the carbon plates in flight and in a hard impact"><br>
<em>Safety factor of the carbon plates in flight (top) and in a 10 g impact (bottom). Dark red is weak.</em></p>

- **Good:** in flight the arms, corners, motor mounts and slots can take at least 6.8 times the load.
- **Weak:** in a hard crash the standoff hole at the root of an arm falls to 0.8, so damage is expected there.

<p align="center"><img src="docs/analysis_airflow.png" width="800" alt="Calculated air speed around the drone in hover and in forward flight"><br>
<em>Calculated air speed in hover (left) and at 10 m/s (right). Orange lines are the propellers.</em></p>

- **Good:** at 10 m/s the air is swept backwards and only about 6 % of the thrust is lost.
- **Weak:** in hover the motors and the body stand in the airflow, and about 14 % of the thrust is lost.

| Question | Result |
|---|---|
| Are the carbon plates strong enough in flight? | Safety factor of at least 6.8 at the arms, corners, motor mounts and slots |
| How tight should the bolts be? | About 0.15 N·m for M3; around the standoffs the factor falls to 1.9 when clamped at 470 N |
| Where is the weak spot? | The standoff hole at the root of an arm: 0.8 in a 10 g hit on one motor tip, so expect damage there |
| How much thrust does the airframe block? | About 14 % in hover |
| How long does it hover? | About 12.8 minutes, calculated |
| Does the camera shake? | About 0.04 pixels in hover with a soft TPU mount |

Airflow and vibration were calculated for an earlier version, 29 g lighter. Details, assumptions and limits:
[docs/ANALYSIS.md](docs/ANALYSIS.md).

## Limits

- Camera images and depth are rendered from Gazebo geometry; no stereo matching is simulated.
- Motor thrust comes from a manufacturer table, not from bench measurements.
- Cameras are rendered only while something subscribes to them. While viewed, heavy modes make the simulation run
  slower than real time.
- Flying needs a graphics card. Without one the simulation runs far below real time and, because Gazebo does not wait
  for PX4, the drone can become unstable.
- Ubuntu 24.04 only.
- This is a simulation. Do not load its airframe file (4902) on a real flight controller.

## License

MIT, see [LICENSE](LICENSE). The older P2505 simulation is kept in [`legacy/`](legacy/).
