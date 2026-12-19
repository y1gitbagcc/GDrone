# GDrone — GPS-Denied Indoor Autonomous Quadrotor Simulation

High-speed indoor autonomous quadrotor simulation package for **Gazebo Harmonic**, **PX4 SITL**, and **ROS 2 Jazzy**, built directly from the custom **GDrone** CAD assembly with **Orbbec Gemini 2** (Depth + Stereo IR + RGB + IMU) and **MTF-01 / MTF-02P** (Optical Flow + Single-Point LiDAR) sensors.

## Preview

| GDrone — 3K Carbon Frame & Avionics | Orbbec Gemini 2 Live 2×2 Streams (`indoor_maze`) |
| :---: | :---: |
| ![GDrone Overview](docs/gdrone_overview.png) | ![Gemini 2 RGB Depth Stereo IR Streams](docs/gemini2_maze_streams.png) |

| Indoor Hangar & Obstacle Course (`indoor_corridor`, 50×24 m) | Multi-Path Angular & Circular Maze (`indoor_maze`, 48×48 m) |
| :---: | :---: |
| ![Indoor Corridor World](docs/world_corridor.png) | ![Indoor Maze World](docs/world_maze.png) |

---

## Hardware Platform Modeled

| Subsystem | Specification |
| :--- | :--- |
| **Frame** | Custom 3K carbon fiber plates (`4 mm` main, `2 mm` mid/top) + 4× outer prop guards |
| **Dimensions (X × Y × Z)** | **`346.2 mm × 390.2 mm × 86.0 mm`** (`0.346 × 0.390 × 0.086 m`, prop guards & battery included) |
| **Motor Layout (X × Y / Diag)** | `171.0 mm × 215.0 mm` (`±85.5 mm`, `±107.5 mm`) — **`274.7 mm`** diagonal wheelbase |
| **Propulsion** | `4× P2505 1850KV` motors + `T6143-3` 3-blade props (`FR/RL CCW`, `FL/RR CW`) |
| **Battery** | `4S1P 21700` flat pack (`~1.08 kg` AUW, `~3.4:1` TWR, hover thrust `~0.46`) |
| **Flight Controller** | `Stack743` (H743 FC + 4-in-1 ESC, PX4 Quad-X) |
| **Companion Computer** | `Orange Pi Zero 3W` (Allwinner A733, 3 TOPS VIP9000 NPU — HIL ready over ROS 2) |
| **Front Vision** | **Orbbec Gemini 2** (Datasheet v1.0 specs & exact optical centers) |
| **Downward Odometry** | **MTF-01 / MTF-02P** (50 Hz Optical Flow + 50 Hz Single-Point LiDAR) |

---

## Simulated Sensors & ROS 2 Topics

All Gazebo ↔ ROS 2 and PX4 ↔ ROS 2 bridges run natively in **C++** (`ros_gz_bridge`, `MicroXRCEAgent`, PX4 `gz_bridge`, `libOpticalFlowSystem.so`).

### 1. Orbbec Gemini 2 (Datasheet v1.0)
Mounted at `(+118.3 mm, 0, +73.3 mm)` relative to `base_link` (FLU):

| Stream | ROS 2 Topic | Type | Specs | Optical Offset (FLU) |
| :--- | :--- | :--- | :--- | :--- |
| **Depth** | `/GDrone/cam/depth/image_raw` | `sensor_msgs/msg/Image` | `640×400 @ 30 Hz`, `32FC1` (m), `H 91° × V 66°`, `0.15–10 m` | `y = +25.0 mm` (Left IR aligned) |
| **Left Stereo IR** | `/GDrone/cam/left_ir/image_raw` | `sensor_msgs/msg/Image` | `640×400 @ 30 Hz`, `mono8`, `H 91° × V 66°` | `y = +25.0 mm` |
| **Right Stereo IR** | `/GDrone/cam/right_ir/image_raw` | `sensor_msgs/msg/Image` | `640×400 @ 30 Hz`, `mono8`, `H 91° × V 66°` | `y = -25.0 mm` (**50.0 mm baseline**) |
| **RGB** | `/GDrone/cam/color/image_raw` | `sensor_msgs/msg/Image` | `640×360 @ 30 Hz` (16:9), `rgb8`, `H 86° × V 55°` | `y = -14.0 mm` |
| **Camera IMU** | `/GDrone/cam/imu` | `sensor_msgs/msg/Imu` | 6-DoF @ `200 Hz` | Housing center |

Each image stream also publishes its matching `camera_info` topic (`/GDrone/cam/*/camera_info`).

### 2. MTF-01 / MTF-02P (GPS-Denied PX4 EKF2)
Mounted underneath `base_link` at `(0, 0, +11.5 mm)` facing downward:
- **GPS is disabled** (`SYS_HAS_GPS=0`, `EKF2_GPS_CTRL=0`) in airframe `4029_gz_gdrone`.
- **Single-point LiDAR** (`0.02–8.0 m @ 50 Hz`) + **Optical Flow** (`50 Hz`) are fused by PX4 EKF2 (`xy_valid=True`, `v_xy_valid=True`, `dist_bottom_valid=True`).
- Subscribe in ROS 2 (use **`BEST_EFFORT` / `SensorDataQoS`**):
  - `/fmu/out/vehicle_local_position_v1` (`dist_bottom`, `vx, vy, vz`, `x, y, z`, `heading`)
  - `/fmu/out/vehicle_odometry` (position, velocity, quaternion, angular velocity)
  - `/fmu/in/trajectory_setpoint` (Offboard velocity/position commands in NED)

### 3. ROS 2 TF Tree (`/tf_static` & `/tf`)
Launched automatically by `./launch_sim_hil.sh` via `nodes/gdrone_tf_broadcaster.py`:
- **Dynamic (`/tf`):** `odom → base_link` (PX4 `/fmu/out/vehicle_odometry` converted from NED/FRD to ROS 2 ENU/FLU)
- **Static (`/tf_static`):**
  - `base_link → gemini2_link (+0.1183, 0, +0.0733)` → `gemini2_depth_optical_frame`, `gemini2_left_ir_optical_frame`, `gemini2_right_ir_optical_frame`, `gemini2_color_optical_frame`, `gemini2_imu_frame`
  - `base_link → lidar_sensor_link (-0.0045, +0.0043, +0.0115, downward)` & `flow_link (+0.0023, +0.0043, +0.0131)`

---

## Included Indoor Worlds

1. **`indoor_corridor` (Default — 50 m × 24 m × 5 m):**
   - High-contrast tiled floor for optical flow & stereo IR tracking
   - Zone 1: High-speed slalom pillars
   - Zone 2: Dual-gate partition wall + overhead beam (`2.7 m` height for 3D under/over flight)
   - Zone 3: Warehouse racks, angled crates, and end obstacles
2. **`indoor_maze` (48 m × 48 m × 4.5 m):**
   - Multi-path indoor maze with **no single path** (3 main routes + cross-connections)
   - Center 4-way **circular roundabout** (`R = 2.8 m` inner island, `R = 8.0 m` curved outer ring)
   - Sharp **90° angular corridors** (North) + sweeping **circular S-bends** (South) + chicanes (East)
   - Internal pillars, low crates, and overhead beams

---

## Requirements

- **Ubuntu 24.04**
- **ROS 2 Jazzy** with `ros_gz_bridge` and `px4_msgs`
- **Gazebo Harmonic** (`gz sim 8.x`)
- **PX4-Autopilot** built for SITL (`make px4_sitl_default`) at `~/PX4-Autopilot` (override with `PX4_DIR`)
- **MicroXRCEAgent** in `PATH` (override with `UXRCE_BIN`)

---

## Quick Start

### 1. Launch Gazebo + PX4 SITL + ROS 2 Bridge
```bash
chmod +x launch_sim_hil.sh launch_gdrone_gz.sh nodes/*.py

# Launch 50m x 24m indoor hangar/corridor (default):
./launch_sim_hil.sh

# Launch 48m x 48m multi-path angular + circular maze:
WORLD=indoor_maze ./launch_sim_hil.sh

# Headless mode (no Gazebo GUI):
HEADLESS=1 WORLD=indoor_maze ./launch_sim_hil.sh
```

*(Runs on default `ROS_DOMAIN_ID=0`, same domain as PX4. Override `ROS_DOMAIN_ID` if needed.)*

### 2. View Live Gemini 2 Streams (2×2: RGB, Depth, Left IR, Right IR)
```bash
source /opt/ros/jazzy/setup.bash
python3 nodes/view_gemini2.py
```

### 3. Companion Computer HIL (e.g., Orange Pi Zero 3W)
Run the simulation on your PC, then run your ROS 2 / NPU node on the companion board on the same subnet (default `ROS_DOMAIN_ID=0`):
```bash
source /opt/ros/jazzy/setup.bash
ROS_AUTOMATIC_DISCOVERY_RANGE=SUBNET python3 nodes/orangepi_hil_node.py
```

### 4. Included Demo Nodes (`nodes/`)
- `gdrone_tf_broadcaster.py` — Static sensor TF tree (`/tf_static`) + dynamic `odom → base_link` (`/tf`)
- `view_gemini2.py` — Live 2×2 viewer for RGB, Depth, Left IR, and Right IR
- `takeoff_10m.py` — GPS-denied Offboard Attitude+Thrust climb demo
- `indoor_avoid_demo.py` — Basic depth-sector obstacle avoidance demo (PX4 Offboard velocity)
- `orangepi_hil_node.py` — Companion computer HIL skeleton with VIPLite (`libNBGlinker.so`) probe

---

## Project Structure

```text
GDrone/
├── config/
│   └── ros_gz_bridge.yaml          # Gazebo <-> ROS 2 bridge (Gemini 2 + clock)
├── models/
│   └── gdrone/
│       ├── model.config
│       ├── model.sdf               # Multi-material GDrone SDF + Gemini 2 + MTF-01
│       ├── materials/textures/     # 3K carbon fiber & optical-flow floor textures
│       └── meshes/                 # Separate material STL/OBJ meshes & centered props
├── nodes/                          # Viewer, HIL skeleton, and Offboard demo scripts
├── px4_airframe/
│   └── 4029_gz_gdrone              # GPS-denied PX4 SITL airframe (OF + LiDAR)
├── worlds/
│   ├── indoor_corridor.sdf         # 50m x 24m indoor hangar & obstacle course
│   └── indoor_maze.sdf             # 48m x 48m multi-path angular + circular maze
├── launch_gdrone_gz.sh             # Standalone Gazebo launcher (no PX4)
└── launch_sim_hil.sh               # Full PX4 SITL + Gazebo + ROS 2 bridge launcher
```
