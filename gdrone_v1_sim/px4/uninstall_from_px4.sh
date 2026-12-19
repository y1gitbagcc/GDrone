#!/bin/bash
# Reverts install_to_px4.sh (model, airframe and its CMakeLists line), then rebuilds. The worlds are left in place.
set -e
PX4=$(cd "${1:-$HOME/PX4-Autopilot}" && pwd)
AF="$PX4/ROMFS/px4fmu_common/init.d-posix/airframes"
rm -rf "$PX4/Tools/simulation/gz/models/gdrone_v1"
rm -f "$AF/4902_gz_gdrone_v1"
sed -i '/4902_gz_gdrone_v1$/d' "$AF/CMakeLists.txt"
cd "$PX4" && nice -n 10 make px4_sitl_default
