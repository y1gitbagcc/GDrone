#!/usr/bin/env bash
# Starts GDrone after ./setup.sh
#   ./run.sh                                  launcher window
#   ./run.sh --world indoor_maze --headless   command line (same options as GDrone.py; --list shows them)
cd "$(dirname "$(readlink -f "$0")")"
[ -d install/gdrone_v1_sim ] || { echo "Run ./setup.sh first."; exit 1; }
export QT_QPA_PLATFORM=${QT_QPA_PLATFORM:-xcb}      # the Gazebo window crashes on native Wayland
S=gdrone_v1_sim/scripts
if [ $# -eq 0 ]; then
    exec /usr/bin/python3 $S/GDrone_gui.py
else
    exec /usr/bin/python3 $S/GDrone.py "$@"
fi
