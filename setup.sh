#!/usr/bin/env bash
# Installs what GDrone V1 still needs on Ubuntu 24.04 and builds it. Safe to run again (after "git pull", for example).
#
#   ./setup.sh [--px4 FOLDER] [--agent PATH] [--msgs WORKSPACE]
#
#   --px4    your PX4-Autopilot folder (default: ~/PX4-Autopilot when it exists)
#   --agent  the MicroXRCEAgent program, or the workspace that contains it
#   --msgs   a ROS 2 workspace with a built px4_msgs that matches your PX4
#
# Without these options it searches the usual places, asks when something is not found, and remembers the answer.
# Pass "download" instead of a path to leave yours alone and get the tested version into this folder.
#
# ROS 2 Jazzy, Gazebo Harmonic and build tools are installed with apt only if missing (asks for your sudo password).
# In your PX4, one airframe, model and three worlds are added and SITL is rebuilt; its version is not changed.
# Everything this script downloads or builds stays in this folder (external/, build/, install/, log/).
set -eo pipefail

# the versions this simulation is tested with
PX4_COMMIT=e1c28e27550114e85ddb8760ab3355eaa7a89d8a
PX4_MSGS_COMMIT=7f7ebd2a372d0fa93f6c2b6a53c291b4ed4f608e
XRCE_AGENT_TAG=v2.4.3

die() { echo "ERROR: $*" >&2; exit 1; }
step() { echo; echo "==> $*"; }

# start from a clean environment, so a ROS, conda or venv setup in your shell does not leak into the build
if [ -z "${GDRONE_CLEAN:-}" ]; then
    while [ $# -gt 0 ]; do
        case "$1" in
            --px4 | --agent | --msgs) [ $# -ge 2 ] || die "$1 needs a path"; option=$1; value=$2; shift 2 ;;
            --px4=* | --agent=* | --msgs=*) option=${1%%=*}; value=${1#*=}; shift ;;
            -h | --help) sed -n '2,/^set /p' "$0" | sed '$d; s/^# \{0,1\}//'; exit 0 ;;
            *) die "unknown option $1 (see ./setup.sh --help)" ;;
        esac
        value=${value/#\~/$HOME}
        [ "$value" = download ] || value=$(realpath -ms "$value")
        case "$option" in
            --px4) PX4_DIR=$value ;;
            --agent) UXRCE_BIN=$value ;;
            --msgs) PX4_MSGS_WS=$value ;;
        esac
    done
    exec env -i HOME="$HOME" USER="${USER:-$(id -un)}" TERM="${TERM:-dumb}" LANG=C.UTF-8 \
        PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin \
        http_proxy="${http_proxy:-}" https_proxy="${https_proxy:-}" PX4_DIR="${PX4_DIR:-}" \
        PX4_MSGS_WS="${PX4_MSGS_WS:-}" UXRCE_BIN="${UXRCE_BIN:-}" STARTED_IN="$PWD" \
        GDRONE_SKIP_DISK_CHECK="${GDRONE_SKIP_DISK_CHECK:-}" GDRONE_CLEAN=1 bash "$(readlink -f "$0")"
fi

ROOT=$(dirname "$(readlink -f "$0")")
cd "$ROOT"

. /etc/os-release
[ "$ID" = ubuntu ] && [ "$VERSION_ID" = 24.04 ] || die "this script supports Ubuntu 24.04 only (this is $PRETTY_NAME)."
[ "$(uname -m)" = x86_64 ] || die "this script supports 64-bit PCs (x86_64) only."
[ "$(id -u)" -ne 0 ] || die "run it as your normal user, without sudo; it asks for your password when needed."

# --- which PX4, XRCE agent and px4_msgs ---------------------------------------------------------------------------
px4_at() { [ -d "$1/ROMFS/px4fmu_common" ] && echo "$1"; }
agent_at() {        # the program itself, or a workspace / folder that contains it
    local c
    for c in "$1" "$1/install/microxrcedds_agent/bin/MicroXRCEAgent" "$1/bin/MicroXRCEAgent" "$1/MicroXRCEAgent"; do
        if [ -f "$c" ] && [ -x "$c" ]; then echo "$c"; return 0; fi
    done
    return 1
}
msgs_at() {         # a workspace with a built px4_msgs, or its install folder
    local w
    for w in "$1" "$1/.."; do
        if [ -d "$w/install/px4_msgs" ]; then (cd "$w" && pwd); return 0; fi
    done
    return 1
}
msgs_match() {      # was the px4_msgs in workspace $2 made for the PX4 in $1?
    local odometry=$1/msg/versioned/VehicleOdometry.msg
    [ -f "$odometry" ] || odometry=$1/msg/VehicleOdometry.msg
    cmp -s "$odometry" "$2/install/px4_msgs/share/px4_msgs/msg/VehicleOdometry.msg"
}
find_msgs() {
    local w
    for w in "$HOME/uav_ws" "$HOME/ros2_ws" "$HOME"/*_ws; do
        if msgs_match "$1" "$w"; then echo "$w"; return 0; fi
    done
    return 1
}
ask() {             # ask QUESTION CHECK: prints the checked path, or nothing when the user just presses Enter
    local answer
    [ -t 0 ] || return 0
    while read -r -p "$1: " answer; do
        [ -n "$answer" ] || return 0
        answer=${answer/#\~/$HOME}
        [[ $answer == /* ]] || answer=$STARTED_IN/$answer
        if "$2" "$answer"; then return 0; fi
        echo "  not found there: $answer" >&2
    done
}

saved() { sed -n "s/^$1=//p" external/gdrone.env 2>/dev/null || true; }     # what an earlier run used

case "$PX4_DIR" in
    download) px4_dir="" ;;
    "") px4_dir=$(saved PX4_DIR)
        if [ "$px4_dir" = "$ROOT/external/PX4-Autopilot" ]; then
            px4_dir=""
        else
            px4_dir=$(px4_at "$px4_dir") || px4_dir=$(px4_at "$HOME/PX4-Autopilot") ||
                px4_dir=$(ask "PX4-Autopilot was not found. Type its folder, or press Enter to download it" px4_at)
        fi ;;
    *) px4_dir=$(px4_at "$PX4_DIR") || die "$PX4_DIR is not a PX4 source folder." ;;
esac

case "$UXRCE_BIN" in
    download) agent="" ;;
    "") agent=""
        for c in "$(saved UXRCE_BIN)" "$(command -v MicroXRCEAgent || true)" "$(command -v micro-xrce-dds-agent || true)" \
                 /snap/bin/micro-xrce-dds-agent "$HOME/uav_ws" "$HOME"/*_ws; do
            if [ -n "$c" ] && agent=$(agent_at "$c"); then break; fi
        done
        [ -n "$agent" ] || agent=$(ask "Micro XRCE-DDS Agent was not found. Type its path, or press Enter to build it" agent_at) ;;
    *) agent=$(agent_at "$UXRCE_BIN") || die "no MicroXRCEAgent in $UXRCE_BIN." ;;
esac

case "$PX4_MSGS_WS" in
    download) msgs_ws=$ROOT ;;
    "") msgs_ws=""
        if [ -n "$px4_dir" ]; then
            msgs_ws=$(saved PX4_MSGS_WS)
            msgs_match "$px4_dir" "$msgs_ws" || msgs_ws=$(find_msgs "$px4_dir") ||
                msgs_ws=$(ask "No px4_msgs for this PX4 was found. Type the workspace that has it, or press Enter to build it" msgs_at)
            [ -n "$msgs_ws" ] || msgs_ws=$ROOT
        fi ;;
    *) msgs_ws=$(msgs_at "$PX4_MSGS_WS") || die "no built px4_msgs in $PX4_MSGS_WS." ;;
esac

step "What will be used (change with --px4, --agent, --msgs)"
echo "  PX4:         ${px4_dir:-the tested version, downloaded into external/}"
echo "  XRCE agent:  ${agent:-built in this folder}"
case "$msgs_ws" in
    "$ROOT") echo "  px4_msgs:    built in this folder" ;;
    "") echo "  px4_msgs:    yours if one matches, otherwise built in this folder" ;;
    *) echo "  px4_msgs:    $msgs_ws" ;;
esac

# --- system packages ----------------------------------------------------------------------------------------------
step "ROS 2 Jazzy, Gazebo Harmonic, build tools"
need=()
for p in ros-jazzy-ros-base ros-jazzy-ros-gz ros-jazzy-robot-state-publisher ros-jazzy-xacro ros-jazzy-tf2-ros \
         ros-jazzy-rviz2 python3-colcon-common-extensions git cmake ninja-build g++ make python3-pip python3-pyqt5 \
         libopencv-dev libxml2-utils fonts-dejavu-core libgl1-mesa-dri iproute2 procps curl; do
    dpkg-query -W -f='${Status}' "$p" 2>/dev/null | grep -q "ok installed" || need+=("$p")
done
gazebo_ok=1
[ -x /usr/bin/gz ] || gazebo_ok=""
for c in gz-sim8 gz-transport13 gz-sensors8 gz-plugin2; do [ -d "/usr/lib/x86_64-linux-gnu/cmake/$c" ] || gazebo_ok=""; done
[ -n "$gazebo_ok" ] || need+=(gz-harmonic)

if [ ${#need[@]} -eq 0 ]; then
    echo "already installed"
else
    echo "missing: ${need[*]}"
    command -v sudo >/dev/null || die "sudo is not installed."
    sudo apt-get update
    sudo apt-get install -y --no-upgrade curl gnupg ca-certificates software-properties-common
    if ! grep -rqs "packages.ros.org" /etc/apt/sources.list /etc/apt/sources.list.d/; then
        sudo add-apt-repository -y universe
        ver=$(basename "$(curl -fsSL -o /dev/null -w '%{url_effective}' https://github.com/ros-infrastructure/ros-apt-source/releases/latest)")
        curl -fsSL -o /tmp/ros2-apt-source.deb \
            "https://github.com/ros-infrastructure/ros-apt-source/releases/download/$ver/ros2-apt-source_${ver}.${UBUNTU_CODENAME}_all.deb"
        sudo apt-get install -y /tmp/ros2-apt-source.deb
    fi
    if ! grep -rqs "packages.osrfoundation.org/gazebo" /etc/apt/sources.list /etc/apt/sources.list.d/; then
        sudo curl -fsSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg
        echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $UBUNTU_CODENAME main" \
            | sudo tee /etc/apt/sources.list.d/gazebo-stable.list >/dev/null
    fi
    sudo apt-get update
    sudo apt-get install -y --no-upgrade "${need[@]}"
fi

# --- PX4 ------------------------------------------------------------------------------------------------------------
step "PX4"
mkdir -p external
if [ -n "$px4_dir" ]; then
    PX4=$px4_dir
    [ -d "$PX4/src/modules/simulation/gz_plugins/optical_flow" ] ||
        die "the PX4 in $PX4 is too old for this simulation. Run: ./setup.sh --px4 download"
    other=$(ls "$PX4/ROMFS/px4fmu_common/init.d-posix/airframes" | grep '^4902_' | grep -vx 4902_gz_gdrone_v1 || true)
    [ -z "$other" ] || die "airframe number 4902 is already used in $PX4 by $other. Run: ./setup.sh --px4 download"
    echo "using your PX4 in $PX4 (its version is not changed; tested with $PX4_COMMIT)"
else
    PX4=$ROOT/external/PX4-Autopilot
    if [ ! -d "$PX4/.git" ]; then
        free=$(df --output=avail -BG "$ROOT" | tail -1 | tr -dc 0-9)
        [ "$free" -ge 10 ] || [ -n "$GDRONE_SKIP_DISK_CHECK" ] ||
            die "only ${free} GB free; downloading and building needs about 10 GB (GDRONE_SKIP_DISK_CHECK=1 to try anyway)."
        git clone --filter=blob:none https://github.com/PX4/PX4-Autopilot.git "$PX4"
    fi
    git -C "$PX4" checkout -q "$PX4_COMMIT"
    touch "$PX4/COLCON_IGNORE"        # not a ROS package: keep colcon out of it
fi
[ -d "$PX4/Tools/simulation/gz/worlds" ] || git -C "$PX4" submodule update --init --filter=blob:none Tools/simulation/gz
# a PX4 that has been built for simulation already has its Python requirements
[ -x "$PX4/build/px4_sitl_default/bin/px4" ] ||
    /usr/bin/python3 -m pip install --user --break-system-packages -r "$PX4/Tools/setup/requirements.txt" "numpy<2"

step "PX4 SITL with the GDrone model (a first build takes 5-15 minutes)"
bash gdrone_v1_sim/px4/install_to_px4.sh "$PX4"

# --- px4_msgs and the XRCE agent --------------------------------------------------------------------------------
step "px4_msgs and the XRCE-DDS agent"
if [ -z "$msgs_ws" ]; then
    msgs_ws=$(find_msgs "$PX4") || msgs_ws=$ROOT
fi
if [ "$msgs_ws" != "$ROOT" ]; then
    echo "using px4_msgs from $msgs_ws"
    msgs_match "$PX4" "$msgs_ws" ||
        echo "WARNING: that px4_msgs was not made for this PX4; some /fmu topics may not arrive."
else
    [ -d external/px4_msgs/.git ] || git clone --filter=blob:none https://github.com/PX4/px4_msgs.git external/px4_msgs
    git -C external/px4_msgs checkout -qf "$PX4_MSGS_COMMIT"
    git -C external/px4_msgs clean -qfd msg srv
    if [ "$(git -C "$PX4" rev-parse HEAD 2>/dev/null)" != "$PX4_COMMIT" ]; then
        echo "taking the message definitions from your PX4, so they match it"
        rm -f external/px4_msgs/msg/*.msg external/px4_msgs/srv/*.srv
        find "$PX4/msg" -maxdepth 2 -name '*.msg' -not -path '*/px4_msgs_old/*' -exec cp {} external/px4_msgs/msg/ \;
        find "$PX4/srv" -maxdepth 2 -name '*.srv' -exec cp {} external/px4_msgs/srv/ \;
    fi
fi
if [ -n "$agent" ]; then
    echo "using the XRCE-DDS agent $agent"
else
    [ -d external/Micro-XRCE-DDS-Agent/.git ] || git clone --depth 1 --branch "$XRCE_AGENT_TAG" \
        https://github.com/eProsima/Micro-XRCE-DDS-Agent.git external/Micro-XRCE-DDS-Agent
    agent=$ROOT/install/microxrcedds_agent/bin/MicroXRCEAgent
fi

step "ROS 2 workspace (building px4_msgs and the agent, when needed, takes 10-20 minutes)"
# these are memory hungry: at most one compile job per 2 GB of RAM
mem_gb=$(awk '/MemTotal/{printf "%d", $2 / 1048576}' /proc/meminfo)
jobs=$((mem_gb / 2))
[ "$jobs" -ge 1 ] || jobs=1
[ "$jobs" -le "$(nproc)" ] || jobs=$(nproc)
source /opt/ros/jazzy/setup.bash
MAKEFLAGS="-j$jobs" colcon build --executor sequential \
    --cmake-args -DUAGENT_USE_SYSTEM_FASTDDS=ON -DUAGENT_USE_SYSTEM_FASTCDR=ON

printf 'PX4_DIR=%s\nPX4_MSGS_WS=%s\nUXRCE_BIN=%s\n' "$PX4" "$msgs_ws" "$agent" > external/gdrone.env

step "Done. Start GDrone with:  ./run.sh"
