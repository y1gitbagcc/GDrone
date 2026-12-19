# GDrone V1 simulation: Ubuntu 24.04, ROS 2 Jazzy, Gazebo Harmonic, PX4 SITL, Micro XRCE-DDS Agent.
# Build from the repository root (run.sh does this):  docker build -t gdrone-sim -f docker/Dockerfile .
FROM ros:jazzy-ros-base

# the versions this simulation is tested with
ARG PX4_COMMIT=e1c28e27550114e85ddb8760ab3355eaa7a89d8a
ARG PX4_MSGS_COMMIT=7f7ebd2a372d0fa93f6c2b6a53c291b4ed4f608e
ARG XRCE_AGENT_TAG=v2.4.3

ENV DEBIAN_FRONTEND=noninteractive GZ_DISTRO=harmonic

RUN apt-get update && apt-get install -y --no-install-recommends curl gnupg lsb-release ca-certificates \
 && curl -fsSL https://packages.osrfoundation.org/gazebo.gpg -o /usr/share/keyrings/pkgs-osrf-archive-keyring.gpg \
 && echo "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/pkgs-osrf-archive-keyring.gpg] http://packages.osrfoundation.org/gazebo/ubuntu-stable $(lsb_release -cs) main" \
      > /etc/apt/sources.list.d/gazebo-stable.list \
 && apt-get update && apt-get install -y \
      gz-harmonic ros-jazzy-ros-gz ros-jazzy-robot-state-publisher ros-jazzy-xacro ros-jazzy-tf2-ros ros-jazzy-rviz2 \
      git cmake ninja-build g++ make python3-pip python3-pyqt5 libopencv-dev libxml2-utils \
      fonts-dejavu-core libgl1-mesa-dri iproute2 procps xvfb xauth \
 && rm -rf /var/lib/apt/lists/*

# PX4 (without ROS sourced, so it links against the Gazebo Harmonic packages above)
RUN git clone --filter=blob:none https://github.com/PX4/PX4-Autopilot.git /root/PX4-Autopilot \
 && cd /root/PX4-Autopilot && git checkout -q "$PX4_COMMIT" \
 && git submodule update --init --filter=blob:none Tools/simulation/gz \
 && python3 -m pip install --break-system-packages --no-cache-dir -r Tools/setup/requirements.txt "numpy<2"

# build PX4 once before adding GDrone, so a change in the model or airframe only rebuilds what changed
RUN cd /root/PX4-Autopilot && make px4_sitl_default

# px4_msgs and the XRCE-DDS agent
RUN git clone --filter=blob:none https://github.com/PX4/px4_msgs.git /root/uav_ws/src/px4_msgs \
 && git -C /root/uav_ws/src/px4_msgs checkout -q "$PX4_MSGS_COMMIT" \
 && git clone --depth 1 --branch "$XRCE_AGENT_TAG" https://github.com/eProsima/Micro-XRCE-DDS-Agent.git /root/uav_ws/src/Micro-XRCE-DDS-Agent \
 && cd /root/uav_ws && bash -c 'source /opt/ros/jazzy/setup.bash && colcon build --cmake-args -DUAGENT_USE_SYSTEM_FASTDDS=ON -DUAGENT_USE_SYSTEM_FASTCDR=ON' \
 && rm -rf build log

# only what the PX4 install needs, so editing the scripts does not rebuild PX4
COPY gdrone_v1_sim/px4    /root/drone_ws/src/gdrone_v1_sim/px4
COPY gdrone_v1_sim/models /root/drone_ws/src/gdrone_v1_sim/models
COPY gdrone_v1_sim/worlds /root/drone_ws/src/gdrone_v1_sim/worlds
RUN /root/drone_ws/src/gdrone_v1_sim/px4/install_to_px4.sh /root/PX4-Autopilot

# this package
COPY gdrone_v1_sim /root/drone_ws/src/gdrone_v1_sim
RUN cd /root/drone_ws && bash -c 'source /opt/ros/jazzy/setup.bash && colcon build' && rm -rf build log \
 && printf 'source /opt/ros/jazzy/setup.bash\nsource /root/uav_ws/install/local_setup.bash\nsource /root/drone_ws/install/local_setup.bash\n' >> /root/.bashrc

COPY docker/entrypoint.sh /entrypoint.sh
COPY docker/smoke_test.sh docker/check_topics.py docker/check_gui.py /root/
RUN chmod +x /entrypoint.sh

# UDP only: host and container share the network but not shared memory
ENV FASTDDS_BUILTIN_TRANSPORTS=UDPv4 QT_QPA_PLATFORM=xcb QT_X11_NO_MITSHM=1
WORKDIR /root
# replaces the base image's entrypoint, which would source ROS and put a second "gz" first on PATH
ENTRYPOINT ["/entrypoint.sh"]
CMD ["python3", "/root/drone_ws/src/gdrone_v1_sim/scripts/GDrone_gui.py"]
