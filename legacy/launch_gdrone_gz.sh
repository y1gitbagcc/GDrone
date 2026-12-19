#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
export GZ_SIM_RESOURCE_PATH="${SCRIPT_DIR}/models:${GZ_SIM_RESOURCE_PATH:-}"

echo "Launching GDrone in Gazebo Harmonic (indoor_corridor)..."
echo "Depth topic: /GDrone/cam/depth/image_raw"
echo "RGB topic:   /GDrone/cam/color/image_raw"
exec gz sim -r "${SCRIPT_DIR}/worlds/indoor_corridor.sdf" "$@"
