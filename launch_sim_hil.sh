#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PX4_DIR="${PX4_DIR:-${HOME}/PX4-Autopilot}"
PX4_BUILD="${PX4_DIR}/build/px4_sitl_default"
ROS_DISTRO="${ROS_DISTRO:-jazzy}"
PX4_MSGS_WS="${PX4_MSGS_WS:-${HOME}/uav_ws}"

if [ -z "${UXRCE_BIN:-}" ]; then
  if command -v MicroXRCEAgent >/dev/null 2>&1; then
    UXRCE_BIN="$(command -v MicroXRCEAgent)"
  elif [ -x "${PX4_MSGS_WS}/install/microxrcedds_agent/bin/MicroXRCEAgent" ]; then
    UXRCE_BIN="${PX4_MSGS_WS}/install/microxrcedds_agent/bin/MicroXRCEAgent"
  else
    UXRCE_BIN=""
  fi
fi

# Default ROS_DOMAIN_ID=0 (same domain as standard PX4 / ROS 2)
export ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}"
export ROS_AUTOMATIC_DISCOVERY_RANGE="${ROS_AUTOMATIC_DISCOVERY_RANGE:-SUBNET}"

# Register 4029_gz_gdrone airframe in PX4 build/etc (keeps PX4 git repo clean)
ln -sf "${SCRIPT_DIR}/px4_airframe/4029_gz_gdrone" \
  "${PX4_BUILD}/etc/init.d-posix/airframes/4029_gz_gdrone"

# Gazebo resource and PX4 plugin paths
export GZ_SIM_RESOURCE_PATH="${SCRIPT_DIR}/models:${PX4_DIR}/Tools/simulation/gz/models:${GZ_SIM_RESOURCE_PATH:-}"
export GZ_SIM_SYSTEM_PLUGIN_PATH="${PX4_BUILD}/src/modules/simulation/gz_plugins:${GZ_SIM_SYSTEM_PLUGIN_PATH:-}"

HEADLESS="${HEADLESS:-0}"
WORLD="${WORLD:-indoor_corridor}"
WORLD_FILE="${SCRIPT_DIR}/worlds/${WORLD}.sdf"
if [ ! -f "${WORLD_FILE}" ]; then
  echo "[ERR] World not found: ${WORLD_FILE} (available: indoor_corridor, indoor_maze)"
  exit 1
fi
GZ_ARGS="-r"
if [ "${HEADLESS}" = "1" ]; then
  GZ_ARGS="-s -r"
fi

PIDS=()
cleanup() {
  echo ""
  echo "Stopping GDrone SITL + Gazebo + ROS 2 bridge..."
  for pid in "${PIDS[@]}"; do
    kill "$pid" 2>/dev/null || true
  done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "================================================================"
echo " GDrone Indoor SITL + Gazebo Harmonic + ROS 2 (${ROS_DISTRO})"
echo " WORLD=${WORLD} | ROS_DOMAIN_ID=${ROS_DOMAIN_ID} | HEADLESS=${HEADLESS}"
echo "================================================================"

# 1. Start Gazebo Harmonic
gz sim ${GZ_ARGS} "${WORLD_FILE}" &
PIDS+=($!)
sleep 3

# 2. Start MicroXRCE-DDS Agent (PX4 <-> ROS 2)
if [ -n "${UXRCE_BIN}" ] && [ -x "${UXRCE_BIN}" ]; then
  "${UXRCE_BIN}" udp4 -p 8888 >/tmp/gdrone_uxrce.log 2>&1 &
  PIDS+=($!)
  echo "[OK] MicroXRCEAgent started (UDP 8888)"
else
  echo "[WARN] MicroXRCEAgent not found in PATH or \$UXRCE_BIN"
fi

# 3. Start ROS 2 <-> Gazebo bridge (Gemini 2 Depth, Stereo IR, RGB, Camera IMU, Clock)
set +u
source "/opt/ros/${ROS_DISTRO}/setup.bash"
if [ -f "${PX4_MSGS_WS}/install/setup.bash" ]; then
  source "${PX4_MSGS_WS}/install/setup.bash"
fi
set -u

ros2 run ros_gz_bridge parameter_bridge \
  --ros-args -p config_file:="${SCRIPT_DIR}/config/ros_gz_bridge.yaml" \
  >/tmp/gdrone_gz_bridge.log 2>&1 &
PIDS+=($!)
echo "[OK] ros_gz_bridge started (Gemini 2 Depth + Left/Right IR + RGB + IMU)"

# 3b. Start Static + Dynamic TF Broadcaster (/tf_static + odom -> base_link)
python3 "${SCRIPT_DIR}/nodes/gdrone_tf_broadcaster.py" >/tmp/gdrone_tf.log 2>&1 &
PIDS+=($!)
echo "[OK] gdrone_tf_broadcaster started (/tf_static + odom -> base_link)"

# 4. Start PX4 SITL attached to standalone Gazebo (gdrone_0)
mkdir -p /tmp/px4_gdrone_rootfs
cd /tmp/px4_gdrone_rootfs
export PX4_GZ_STANDALONE=1
export PX4_GZ_WORLD="${WORLD}"
export PX4_SIM_MODEL=gdrone
export PX4_SYS_AUTOSTART=4029

echo "[OK] Starting PX4 SITL (airframe 4029_gz_gdrone)..."
"${PX4_BUILD}/bin/px4" -d "${PX4_BUILD}/etc"
