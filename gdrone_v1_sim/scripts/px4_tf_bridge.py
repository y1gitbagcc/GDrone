#!/usr/bin/env python3
"""PX4 uXRCE-DDS -> ROS 2 TF:  /fmu/out/vehicle_odometry (NED/FRD) -> odom -> base_link (ENU/FLU),
and renames Gazebo's rotor_N_joint states to the URDF joint names (/gz/joint_states -> /joint_states).
Run directly with python3 (GDrone.py and launch/px4_hil.launch.py start it)."""
import math
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from geometry_msgs.msg import TransformStamped
from sensor_msgs.msg import JointState
from tf2_ros import TransformBroadcaster
from px4_msgs.msg import VehicleOdometry

R_ENU_NED = np.array([[0, 1, 0], [1, 0, 0], [0, 0, -1.0]])      # NED vector -> ENU vector
R_FRD_FLU = np.diag([1.0, -1.0, -1.0])                           # FLU vector -> FRD vector (its own inverse)
MOTOR_JOINT = {0: 'rotor_FR_joint', 1: 'rotor_RL_joint', 2: 'rotor_FL_joint', 3: 'rotor_RR_joint'}   # PX4 motor order

def quat_wxyz_to_R(q):
    w, x, y, z = q
    return np.array([[1-2*(y*y+z*z), 2*(x*y-z*w), 2*(x*z+y*w)], [2*(x*y+z*w), 1-2*(x*x+z*z), 2*(y*z-x*w)], [2*(x*z-y*w), 2*(y*z+x*w), 1-2*(x*x+y*y)]])

def R_to_quat_xyzw(R):
    t = np.trace(R)
    if t > 0:
        s = math.sqrt(t + 1) * 2; w = s / 4; x = (R[2, 1]-R[1, 2]) / s; y = (R[0, 2]-R[2, 0]) / s; z = (R[1, 0]-R[0, 1]) / s
    elif R[0, 0] > R[1, 1] and R[0, 0] > R[2, 2]:
        s = math.sqrt(1 + R[0, 0]-R[1, 1]-R[2, 2]) * 2; w = (R[2, 1]-R[1, 2]) / s; x = s / 4; y = (R[0, 1]+R[1, 0]) / s; z = (R[0, 2]+R[2, 0]) / s
    elif R[1, 1] > R[2, 2]:
        s = math.sqrt(1 + R[1, 1]-R[0, 0]-R[2, 2]) * 2; w = (R[0, 2]-R[2, 0]) / s; x = (R[0, 1]+R[1, 0]) / s; y = s / 4; z = (R[1, 2]+R[2, 1]) / s
    else:
        s = math.sqrt(1 + R[2, 2]-R[0, 0]-R[1, 1]) * 2; w = (R[1, 0]-R[0, 1]) / s; x = (R[0, 2]+R[2, 0]) / s; y = (R[1, 2]+R[2, 1]) / s; z = s / 4
    return x, y, z, w

class Bridge(Node):
    def __init__(self):
        super().__init__('px4_tf_bridge')
        self.br = TransformBroadcaster(self)
        qos = QoSProfile(reliability=ReliabilityPolicy.BEST_EFFORT, history=HistoryPolicy.KEEP_LAST, depth=1)
        self.create_subscription(VehicleOdometry, '/fmu/out/vehicle_odometry', self.on_odom, qos)
        self.pub_js = self.create_publisher(JointState, '/joint_states', 10)
        self.create_subscription(JointState, '/gz/joint_states', self.on_js, 10)
        self.n = 0

    def on_odom(self, m):
        R = R_ENU_NED @ quat_wxyz_to_R(m.q) @ R_FRD_FLU          # FLU body -> ENU world
        p = R_ENU_NED @ np.array([m.position[0], m.position[1], m.position[2]])
        if not np.all(np.isfinite(p)): return
        t = TransformStamped(); t.header.stamp = self.get_clock().now().to_msg(); t.header.frame_id = 'odom'; t.child_frame_id = 'base_link'
        t.transform.translation.x, t.transform.translation.y, t.transform.translation.z = map(float, p)
        t.transform.rotation.x, t.transform.rotation.y, t.transform.rotation.z, t.transform.rotation.w = map(float, R_to_quat_xyzw(R))
        self.br.sendTransform(t)

    def on_js(self, m):
        out = JointState(); out.header = m.header
        for n, pos in zip(m.name, m.position):
            if n.startswith('rotor_') and n.endswith('_joint') and n[6:-6].isdigit():
                out.name.append(MOTOR_JOINT[int(n[6:-6])]); out.position.append(pos)
        if out.name: self.pub_js.publish(out)

rclpy.init(); rclpy.spin(Bridge())
