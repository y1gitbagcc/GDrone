#!/bin/bash
# Installs the GDrone V1 model, airframe 4902 and the indoor worlds into a PX4 tree, then builds PX4 SITL.
# Usage: install_to_px4.sh [PX4 folder]   (default ~/PX4-Autopilot). Undo with uninstall_from_px4.sh.
set -e
PX4=$(cd "${1:-$HOME/PX4-Autopilot}" && pwd)
HERE=$(cd "$(dirname "$0")/.." && pwd)
AF="$PX4/ROMFS/px4fmu_common/init.d-posix/airframes"
CM="$AF/CMakeLists.txt"
GZ="$PX4/Tools/simulation/gz"

[ -f "$CM" ] || { echo "not a PX4 tree: $PX4"; exit 1; }
[ -d "$GZ/worlds" ] || { echo "PX4's Gazebo files are missing. Run: git -C $PX4 submodule update --init Tools/simulation/gz"; exit 1; }

rm -rf "$GZ/models/gdrone_v1"
cp -r "$HERE/models/gdrone_v1" "$GZ/models/"

# the indoor worlds have textured floors (optical flow needs texture); PX4 wants absolute texture paths
mkdir -p "$GZ/worlds/textures"
cp "$HERE"/worlds/textures/*.png "$GZ/worlds/textures/"
for w in "$HERE"/worlds/*.sdf; do
    sed "s#@TEXDIR@#$GZ/worlds/textures#g" "$w" > "$GZ/worlds/$(basename "$w")"
done

cp "$HERE/px4/4902_gz_gdrone_v1" "$AF/"
grep -q '4902_gz_gdrone_v1$' "$CM" || sed -i '/^px4_add_romfs_files(/,/^)/ s/^)/\t4902_gz_gdrone_v1\n)/' "$CM"
grep -q '4902_gz_gdrone_v1$' "$CM" || { echo "could not add the airframe to $CM"; exit 1; }

cd "$PX4" && nice -n 10 make px4_sitl_default
