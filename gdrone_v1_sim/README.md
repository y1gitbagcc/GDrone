# gdrone_v1_sim

ROS 2 package of the GDrone V1 simulation: model, meshes, URDF, PX4 airframe 4902, indoor worlds, bridge launch files and
the launcher (`scripts/GDrone.py`, window: `scripts/GDrone_gui.py`). See the README at the top of the repository.

- `px4/install_to_px4.sh [PX4 folder]` installs the model, airframe and worlds into PX4 and builds SITL.
- Positioning is GPS-free: optical flow + downward lidar fused by PX4 EKF2.
- Motor and propeller thrust values come from a motor table, not from bench measurements.
