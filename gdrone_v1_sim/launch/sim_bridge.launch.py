"""ROS 2 side of a running PX4/Gazebo sim: ros_gz_bridge (clock, IMU, cameras, depth, lidar, odometry, TF, joints) + robot_state_publisher.
ros2 launch gdrone_v1_sim sim_bridge.launch.py world:=default model:=gdrone_v1_0   (PX4 names the model 'gdrone_v1_0'; plain gz uses 'gdrone_v1')"""
import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, OpaqueFunction
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node

def _setup(context):
    w = LaunchConfiguration('world').perform(context); m = LaunchConfiguration('model').perform(context)
    px4tf = LaunchConfiguration('tf_source').perform(context) == 'px4'      # px4: odom->base_link from PX4's estimate; gz: from Gazebo ground truth
    base = f'/world/{w}/model/{m}'
    share = get_package_share_directory('gdrone_v1_sim')
    urdf = open(os.path.join(share, 'urdf', 'gdrone_v1_full.urdf')).read()
    bridges = [
        '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
        f'{base}/link/base_link/sensor/imu_sensor/imu@sensor_msgs/msg/Imu[gz.msgs.IMU',
        f'{base}/link/base_link/sensor/magnetometer_sensor/magnetometer@sensor_msgs/msg/MagneticField[gz.msgs.Magnetometer',
        f'{base}/link/base_link/sensor/air_pressure_sensor/air_pressure@sensor_msgs/msg/FluidPressure[gz.msgs.FluidPressure',
        f'{base}/link/lidar_sensor_link/sensor/lidar/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
        'camera/color/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
        'camera/color/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
        'camera/depth/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
        'camera/depth/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
        'camera/depth/image_raw/points@sensor_msgs/msg/PointCloud2[gz.msgs.PointCloudPacked',
        'camera/left_ir/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
        'camera/left_ir/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
        'camera/right_ir/image_raw@sensor_msgs/msg/Image[gz.msgs.Image',
        'camera/right_ir/camera_info@sensor_msgs/msg/CameraInfo[gz.msgs.CameraInfo',
        f'{base}/joint_state@sensor_msgs/msg/JointState[gz.msgs.Model',
    ]
    if not px4tf:
        bridges += [f'/model/{m}/odometry@nav_msgs/msg/Odometry[gz.msgs.Odometry', f'/model/{m}/pose@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V']
    js = '/gz/joint_states' if px4tf else '/joint_states'
    cameras = [b for b in bridges if b.startswith('camera/')]
    bridges = [b for b in bridges if not b.startswith('camera/')]
    return [
        # cameras only while somebody subscribes: Gazebo then skips rendering them, which keeps the sim (and flight) fast
        Node(package='ros_gz_bridge', executable='parameter_bridge', name='camera_bridge', arguments=cameras,
             parameters=[{'lazy': True}], output='screen'),
        Node(package='ros_gz_bridge', executable='parameter_bridge', arguments=bridges, output='screen',
             remappings=[(f'/model/{m}/pose', '/tf'), (f'{base}/joint_state', js), (f'/model/{m}/odometry', '/odom'),
                         (f'{base}/link/base_link/sensor/imu_sensor/imu', '/imu/data'), (f'{base}/link/lidar_sensor_link/sensor/lidar/scan', '/mtf/range_scan'),
                         (f'{base}/link/base_link/sensor/magnetometer_sensor/magnetometer', '/mag'), (f'{base}/link/base_link/sensor/air_pressure_sensor/air_pressure', '/baro')]),
        Node(package='robot_state_publisher', executable='robot_state_publisher', parameters=[{'robot_description': urdf, 'use_sim_time': True}]),
        Node(package='tf2_ros', executable='static_transform_publisher', arguments=['--frame-id', 'map', '--child-frame-id', 'odom']),
    ]

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument('world', default_value='default'),
        DeclareLaunchArgument('model', default_value='gdrone_v1_0'),
        DeclareLaunchArgument('tf_source', default_value='px4'),
        OpaqueFunction(function=_setup),
    ])
