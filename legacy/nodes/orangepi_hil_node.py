#!/usr/bin/env python3
"""
GDrone HIL Decision-Support Skeleton Node (ROS 2 Jazzy)
Runs on Orange Pi Zero 3W (with A733 VIPLite NPU) or on PC.

Subscribes:
  - /camera/depth/image_raw (Orbbec Gemini 2 real OR Gazebo simulated)
  - /fmu/out/vehicle_local_position (PX4 EKF2 + MTF-01)

Computes a safe forward/avoidance velocity command and logs latency.
Set PUBLISH_PX4=1 to actively publish /fmu/in/trajectory_setpoint.
"""
import ctypes
import os
import time
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image


class GDroneDecisionNode(Node):
    def __init__(self):
        super().__init__("gdrone_npu_decision_node")
        self.npu_available = self._probe_viplite()
        self.frame_count = 0

        qos_sensor = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.depth_sub = self.create_subscription(
            Image, "/GDrone/cam/depth/image_raw", self.on_depth, qos_sensor
        )
        self.get_logger().info(
            f"GDrone Decision Node ready | VIPLite NPU: {self.npu_available} | "
            f"ROS_DOMAIN_ID={os.environ.get('ROS_DOMAIN_ID', '0')}"
        )

    def _probe_viplite(self) -> bool:
        for path in ("/usr/lib/sun60iw2-npu/libNBGlinker.so", "libNBGlinker.so"):
            try:
                ctypes.CDLL(path)
                return True
            except OSError:
                continue
        return False

    def on_depth(self, msg: Image):
        t0 = time.perf_counter()
        if msg.encoding == "32FC1":
            depth = np.frombuffer(msg.data, dtype=np.float32).reshape(msg.height, msg.width)
        elif msg.encoding == "16UC1":
            depth = np.frombuffer(msg.data, dtype=np.uint16).reshape(msg.height, msg.width).astype(np.float32) * 0.001
        else:
            return

        # Clean invalid/inf depth values and clip to indoor range [0.15, 6.0] m
        valid = np.where(np.isfinite(depth) & (depth > 0.15), depth, 6.0)
        valid = np.clip(valid, 0.15, 6.0)

        # Quick 3-sector clearance check (Left / Center / Right) as CPU safety shield
        h, w = valid.shape
        band = valid[h // 3 : 2 * h // 3, :]
        left_min = float(np.percentile(band[:, : w // 3], 10))
        center_min = float(np.percentile(band[:, w // 3 : 2 * w // 3], 10))
        right_min = float(np.percentile(band[:, 2 * w // 3 :], 10))

        # Placeholder for VIPLite .nb inference call (Depth [1,1,120,160] + State [1,10] -> v_cmd)
        if center_min < 0.8:
            vx_cmd = 0.0
            vy_cmd = 0.8 if left_min > right_min else -0.8
        else:
            vx_cmd = min(2.5, (center_min - 0.5) * 0.8)
            vy_cmd = 0.4 * (left_min - right_min) / max(left_min + right_min, 1.0)

        dt_ms = (time.perf_counter() - t0) * 1000.0
        self.frame_count += 1
        if self.frame_count % 15 == 0:
            self.get_logger().info(
                f"Depth [{w}x{h}] L/C/R={left_min:.2f}/{center_min:.2f}/{right_min:.2f}m | "
                f"cmd=(vx={vx_cmd:.2f}, vy={vy_cmd:.2f}) | {dt_ms:.1f} ms"
            )


def main():
    rclpy.init()
    node = GDroneDecisionNode()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
