#!/usr/bin/env python3
"""Exit 0 when every bridge delivers data: cameras, IMU, lidar, PX4 (/fmu/out) and the odom -> base_link TF."""
import sys
import time

import rclpy
from px4_msgs.msg import VehicleOdometry
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data as QOS
from rosgraph_msgs.msg import Clock
from sensor_msgs.msg import Image, Imu, LaserScan
from tf2_msgs.msg import TFMessage

TOPICS = {"/camera/color/image_raw": Image, "/camera/depth/image_raw": Image, "/camera/left_ir/image_raw": Image,
          "/camera/right_ir/image_raw": Image, "/imu/data": Imu, "/mtf/range_scan": LaserScan,
          "/fmu/out/vehicle_odometry": VehicleOdometry}

rclpy.init()
node = Node("check_topics")
count = {name: 0 for name in [*TOPICS, "tf odom->base_link"]}


def on(name):
    def callback(_):
        count[name] += 1
    return callback


def on_tf(msg):
    if any(t.header.frame_id == "odom" and t.child_frame_id == "base_link" for t in msg.transforms):
        count["tf odom->base_link"] += 1


for topic, kind in TOPICS.items():
    node.create_subscription(kind, topic, on(topic), QOS)
node.create_subscription(TFMessage, "/tf", on_tf, 50)
clock = []
node.create_subscription(Clock, "/clock", lambda m: clock.append((time.time(), m.clock.sec + m.clock.nanosec * 1e-9)), QOS)

end = time.time() + 90
while time.time() < end and not all(v >= 5 for v in count.values()):
    rclpy.spin_once(node, timeout_sec=0.05)
for name, n in count.items():
    print(f"  {name:30s} {n} messages")
if len(clock) > 1:
    print(f"  simulation speed: {(clock[-1][1] - clock[0][1]) / max(clock[-1][0] - clock[0][0], 1e-6):.2f}x real time")
node.destroy_node()
rclpy.shutdown()
sys.exit(0 if all(count.values()) else 1)
