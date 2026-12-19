#!/usr/bin/env bash
# GDrone V1 simulation in Docker. The first run builds the image (20-40 minutes; 8 GB image, 12 GB free disk).
#   ./run.sh                                  launcher window
#   ./run.sh --world indoor_maze --headless   command line (same options as GDrone.py; --list shows them)
#   ./run.sh shell                            terminal inside the running simulation
#   ./run.sh build                            rebuild the image (after git pull)
# GDRONE_GPU=nvidia|dri|software overrides the graphics choice.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
IMAGE=gdrone-sim
NAME=gdrone
PKG=/root/drone_ws/src/gdrone_v1_sim

command -v docker >/dev/null || { echo "Docker is not installed. Ubuntu: sudo apt install docker.io"; exit 1; }
docker info >/dev/null 2>&1 || { echo "Cannot reach Docker. Run: sudo usermod -aG docker \$USER   then log out and in."; exit 1; }

build() {
    local root free
    root=$(docker info --format '{{.DockerRootDir}}')
    free=$(df --output=avail -BG "$root" 2>/dev/null | tail -1 | tr -dc 0-9 || true)
    if [ -n "$free" ] && [ "$free" -lt 12 ] && [ -z "${GDRONE_SKIP_DISK_CHECK:-}" ]; then
        echo "Only ${free} GB free where Docker stores images ($root); the build needs about 12 GB."
        echo "Free some space, or set GDRONE_SKIP_DISK_CHECK=1 to try anyway."
        exit 1
    fi
    docker build -t "$IMAGE" -f docker/Dockerfile .
}

case "${1:-}" in
    build) build; exit ;;
    shell) exec docker exec -it "$NAME" bash ;;
esac
docker image inspect "$IMAGE" >/dev/null 2>&1 || build
[ -z "$(docker ps -q -f "name=^${NAME}$")" ] || { echo "GDrone is already running (./run.sh shell, or: docker stop $NAME)."; exit 1; }

if [ $# -eq 0 ]; then cmd=(python3 "$PKG/scripts/GDrone_gui.py"); else cmd=(python3 "$PKG/scripts/GDrone.py" "$@"); fi

# host network: ROS 2 topics and PX4's MAVLink are visible on this computer
args=(--rm --init --name "$NAME" --network host -e ROS_DOMAIN_ID="${ROS_DOMAIN_ID:-0}")
if [ -t 0 ]; then args+=(-it); fi

xauth_file=""
if [ -n "${DISPLAY:-}" ]; then
    xauth_file=$(mktemp /tmp/gdrone-xauth.XXXXXX)
    trap 'rm -f "$xauth_file"' EXIT
    if command -v xauth >/dev/null; then
        xauth nlist "$DISPLAY" 2>/dev/null | sed -e 's/^..../ffff/' | xauth -f "$xauth_file" nmerge - 2>/dev/null || true
    fi
    args+=(-e DISPLAY="$DISPLAY" -e XAUTHORITY=/tmp/.xauth -v "$xauth_file:/tmp/.xauth:ro" -v /tmp/.X11-unix:/tmp/.X11-unix)

    gpu=${GDRONE_GPU:-}
    if [ -z "$gpu" ]; then
        if nvidia-smi >/dev/null 2>&1 && command -v nvidia-container-cli >/dev/null; then gpu=nvidia
        elif [ -e /dev/dri ]; then gpu=dri
        else gpu=software; fi
    fi
    case "$gpu" in
        nvidia) args+=(--gpus all -e NVIDIA_DRIVER_CAPABILITIES=all -e __NV_PRIME_RENDER_OFFLOAD=1 -e __GLX_VENDOR_LIBRARY_NAME=nvidia) ;;
        dri) args+=(--device /dev/dri) ;;
        software) args+=(-e LIBGL_ALWAYS_SOFTWARE=1) ;;
        *) echo "GDRONE_GPU must be nvidia, dri or software"; exit 1 ;;
    esac
    echo "graphics: $gpu"
elif [ $# -eq 0 ]; then
    echo "No display found, so the window cannot open. Use the command line, e.g.: ./run.sh --headless"
    exit 1
fi

docker run "${args[@]}" "$IMAGE" "${cmd[@]}"
