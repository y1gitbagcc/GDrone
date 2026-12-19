"""TF tree: robot_state_publisher (+ zero joint states for the rotors) + RViz.  ros2 launch gdrone_v1_sim description.launch.py"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, ExecuteProcess
from launch.conditions import IfCondition
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def generate_launch_description():
    share = get_package_share_directory('gdrone_v1_sim')
    urdf = open(os.path.join(share, 'urdf', 'gdrone_v1_full.urdf')).read()
    return LaunchDescription([
        DeclareLaunchArgument('use_sim_time', default_value='false'),
        DeclareLaunchArgument('rviz', default_value='true'),
        DeclareLaunchArgument('jsp', default_value='true', description='publish zero rotor joint states (false when the gz bridge is running)'),
        Node(package='robot_state_publisher', executable='robot_state_publisher', parameters=[{'robot_description': urdf, 'use_sim_time': LaunchConfiguration('use_sim_time')}]),
        ExecuteProcess(cmd=['python3', os.path.join(share, 'scripts', 'zero_joint_states.py')], condition=IfCondition(LaunchConfiguration('jsp'))),
        Node(package='rviz2', executable='rviz2', arguments=['-d', os.path.join(share, 'rviz', 'gdrone.rviz')], condition=IfCondition(LaunchConfiguration('rviz'))),
    ])
