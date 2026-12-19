"""ROS 2 helpers for a running PX4 SITL + Gazebo: MicroXRCEAgent (UDP 8888) + ros_gz_bridge + TF from PX4 odometry + robot_state_publisher.
ros2 launch gdrone_v1_sim px4_hil.launch.py world:=indoor_corridor      (PX4 SITL must be running; source a workspace with px4_msgs first)"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess, IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration

def generate_launch_description():
    share = get_package_share_directory('gdrone_v1_sim')
    agent = os.environ.get('UXRCE_BIN', os.path.expanduser('~/uav_ws/install/microxrcedds_agent/bin/MicroXRCEAgent'))
    return LaunchDescription([
        DeclareLaunchArgument('world', default_value='indoor_corridor'),
        DeclareLaunchArgument('model', default_value='gdrone_v1_0'),
        ExecuteProcess(cmd=[agent, 'udp4', '-p', '8888'], output='log'),
        IncludeLaunchDescription(PythonLaunchDescriptionSource(os.path.join(share, 'launch', 'sim_bridge.launch.py')),
                                 launch_arguments={'world': LaunchConfiguration('world'), 'model': LaunchConfiguration('model'), 'tf_source': 'px4'}.items()),
        ExecuteProcess(cmd=['python3', os.path.join(share, 'scripts', 'px4_tf_bridge.py'), '--ros-args', '-p', 'use_sim_time:=true'], output='screen'),
    ])
