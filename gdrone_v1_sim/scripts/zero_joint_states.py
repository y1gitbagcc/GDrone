#!/usr/bin/env python3
"""Publishes zero JointState for the rotor joints (no joint_state_publisher needed). Use jsp:=false when the Gazebo bridge provides real states."""
import rclpy
from rclpy.node import Node
from sensor_msgs.msg import JointState

class Z(Node):
    def __init__(self):
        super().__init__('zero_joint_states')
        self.names = [f'rotor_{k}_joint' for k in ('FL', 'FR', 'RL', 'RR')]
        self.pub = self.create_publisher(JointState, 'joint_states', 10)
        self.create_timer(1 / 30, self.tick)
    def tick(self):
        m = JointState(); m.header.stamp = self.get_clock().now().to_msg(); m.name = self.names; m.position = [0.0] * 4; self.pub.publish(m)

rclpy.init(); rclpy.spin(Z())
