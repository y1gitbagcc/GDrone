#!/usr/bin/env python3
"""
GDrone ROS 2 TF Broadcaster (Static Sensor Tree + Dynamic odom -> base_link)

Publishes:
  - /tf_static : Exact CAD & Orbbec Gemini 2 Datasheet v1.0 sensor frames
                 (base_link -> gemini2_link -> depth/left_ir/right_ir/color optical frames + imu,
                  base_link -> lidar_sensor_link, base_link -> flow_link)
  - /tf        : Dynamic odom -> base_link from PX4 /fmu/out/vehicle_odometry (NED/FRD -> ENU/FLU)
"""
import math
import os
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy, DurabilityPolicy
from geometry_msgs.msg import TransformStamped
from visualization_msgs.msg import Marker, MarkerArray
from tf2_ros import StaticTransformBroadcaster, TransformBroadcaster
from px4_msgs.msg import VehicleOdometry


def _quat_mul(q1, q2):
    w1, x1, y1, z1 = q1
    w2, x2, y2, z2 = q2
    return (
        w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
        w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
        w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
        w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2,
    )


class GDroneTfBroadcaster(Node):
    def __init__(self):
        super().__init__("gdrone_tf_broadcaster")
        self.static_br = StaticTransformBroadcaster(self)
        self.dyn_br = TransformBroadcaster(self)

        self._publish_static_tree()

        # Publish GDrone 3D mesh markers on /GDrone/visual_markers for RViz2
        marker_qos = QoSProfile(
            reliability=ReliabilityPolicy.RELIABLE,
            durability=DurabilityPolicy.TRANSIENT_LOCAL,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.marker_pub = self.create_publisher(MarkerArray, "/GDrone/visual_markers", marker_qos)
        self._publish_rviz_model()
        self.create_timer(2.0, self._publish_rviz_model)

        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.create_subscription(VehicleOdometry, "/fmu/out/vehicle_odometry", self._on_odom, qos)
        self.get_logger().info("GDrone TF Broadcaster active (/tf_static + dynamic odom -> base_link + RViz markers).")

    def _publish_rviz_model(self):
        repo_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        meshes_dir = os.path.join(repo_root, "models", "gdrone", "meshes")
        now = self.get_clock().now().to_msg()
        s45 = math.sin(-math.pi / 4.0)
        c45 = math.cos(-math.pi / 4.0)

        parts = [
            ("gdrone_cf_plates.dae", 1.0, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.16, 0.16, 0.18, 1.0), True),
            ("gdrone_prop_guards.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.18, 0.20, 0.22, 1.0), False),
            ("gdrone_tpu_parts.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.96, 0.38, 0.06, 1.0), False),
            ("gdrone_petg_parts.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.22, 0.25, 0.29, 1.0), False),
            ("gdrone_battery.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.10, 0.42, 0.85, 1.0), False),
            ("gdrone_gemini2.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.08, 0.08, 0.09, 1.0), False),
            ("gdrone_orangepi.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.05, 0.40, 0.88, 1.0), False),
            ("gdrone_motors.stl", 0.001, (0.0, 0.0, 0.0), (0.0, 0.0, s45, c45), (0.82, 0.84, 0.88, 1.0), False),
            ("prop_t6143_3_fr_ccw.stl", 0.001, (0.0855, -0.1075, 0.0419), (0.0, 0.0, 0.0, 1.0), (0.92, 0.32, 0.12, 1.0), False),
            ("prop_t6143_3_fl_cw.stl", 0.001, (0.0855, 0.1075, 0.0419), (0.0, 0.0, 0.0, 1.0), (0.92, 0.32, 0.12, 1.0), False),
            ("prop_t6143_3_rl_ccw.stl", 0.001, (-0.0855, 0.1075, 0.0419), (0.0, 0.0, 0.0, 1.0), (0.25, 0.25, 0.28, 1.0), False),
            ("prop_t6143_3_rr_cw.stl", 0.001, (-0.0855, -0.1075, 0.0419), (0.0, 0.0, 0.0, 1.0), (0.25, 0.25, 0.28, 1.0), False),
        ]

        arr = MarkerArray()
        for idx, (fname, sc, pos, quat, rgba, use_mat) in enumerate(parts):
            m = Marker()
            m.header.frame_id = "base_link"
            m.header.stamp = now
            m.ns = "gdrone_body"
            m.id = idx
            m.type = Marker.MESH_RESOURCE
            m.action = Marker.ADD
            m.mesh_resource = "file://" + os.path.join(meshes_dir, fname)
            m.mesh_use_embedded_materials = use_mat
            m.pose.position.x, m.pose.position.y, m.pose.position.z = pos
            m.pose.orientation.x, m.pose.orientation.y, m.pose.orientation.z, m.pose.orientation.w = quat
            m.scale.x = m.scale.y = m.scale.z = sc
            m.color.r, m.color.g, m.color.b, m.color.a = rgba
            arr.markers.append(m)
        self.marker_pub.publish(arr)

    def _make_tf(self, parent: str, child: str, xyz, q_xyzw, stamp):
        t = TransformStamped()
        t.header.stamp = stamp
        t.header.frame_id = parent
        t.child_frame_id = child
        t.transform.translation.x = float(xyz[0])
        t.transform.translation.y = float(xyz[1])
        t.transform.translation.z = float(xyz[2])
        t.transform.rotation.x = float(q_xyzw[0])
        t.transform.rotation.y = float(q_xyzw[1])
        t.transform.rotation.z = float(q_xyzw[2])
        t.transform.rotation.w = float(q_xyzw[3])
        return t

    def _publish_static_tree(self):
        now = self.get_clock().now().to_msg()
        ident = (0.0, 0.0, 0.0, 1.0)
        # Standard ROS 2 optical frame rotation (FLU -> RDF: Z forward, X right, Y down)
        q_opt = (-0.5, 0.5, -0.5, 0.5)
        # Pitch +90 deg downward (MTF-01 LiDAR facing -Z)
        s45 = math.sin(math.pi / 4.0)
        q_down = (0.0, s45, 0.0, s45)

        tfs = [
            # Orbbec Gemini 2 housing (exact CAD mount in FLU)
            self._make_tf("base_link", "gemini2_link", (0.1183, 0.0, 0.0733), ident, now),
            # Gemini 2 optical centers (Datasheet v1.0: 50 mm IR baseline, -14 mm RGB)
            self._make_tf("gemini2_link", "gemini2_depth_optical_frame", (0.0, 0.025, 0.0), q_opt, now),
            self._make_tf("gemini2_link", "gemini2_left_ir_optical_frame", (0.0, 0.025, 0.0), q_opt, now),
            self._make_tf("gemini2_link", "gemini2_right_ir_optical_frame", (0.0, -0.025, 0.0), q_opt, now),
            self._make_tf("gemini2_link", "gemini2_color_optical_frame", (0.0, -0.014, 0.0), q_opt, now),
            self._make_tf("gemini2_link", "gemini2_imu_frame", (0.0, 0.0, 0.0), ident, now),
            # MTF-01 / MTF-02P exact CAD sensor positions (ToF LiDAR vs Optical Flow lens, 6.8 mm apart)
            self._make_tf("base_link", "lidar_sensor_link", (-0.0045, 0.0043, 0.0115), q_down, now),
            self._make_tf("base_link", "flow_link", (0.0023, 0.0043, 0.0131), ident, now),
        ]
        self.static_br.sendTransform(tfs)

    def _on_odom(self, msg: VehicleOdometry):
        if not (np.all(np.isfinite(msg.position)) and np.all(np.isfinite(msg.q))):
            return
        # PX4 NED [N, E, D] -> ROS 2 ENU [E, N, -D]
        x_enu = float(msg.position[1])
        y_enu = float(msg.position[0])
        z_enu = -float(msg.position[2])

        # PX4 quaternion q=[w, x, y, z] (FRD -> NED) -> ROS 2 (FLU -> ENU)
        # R_enu_flu = R_enu_ned * R_ned_frd * R_frd_flu
        s = math.sqrt(0.5)
        q_enu_ned = (0.0, s, s, 0.0)      # (w,x,y,z) swaps X/Y and flips Z
        q_frd_flu = (0.0, 1.0, 0.0, 0.0)  # 180 deg around X flips Y and Z
        q_px4 = (float(msg.q[0]), float(msg.q[1]), float(msg.q[2]), float(msg.q[3]))
        w, x, y, z = _quat_mul(_quat_mul(q_enu_ned, q_px4), q_frd_flu)

        now = self.get_clock().now().to_msg()
        t = self._make_tf("odom", "base_link", (x_enu, y_enu, z_enu), (x, y, z, w), now)
        self.dyn_br.sendTransform(t)


def main():
    rclpy.init()
    node = GDroneTfBroadcaster()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
