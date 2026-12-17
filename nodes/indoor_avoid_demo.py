#!/usr/bin/env python3
"""
GDrone GPS-Denied Indoor Corridor Flight + Depth Obstacle Avoidance Demo
Uses:
  - PX4 EKF2 + MTF-01 Optical Flow & LiDAR (/fmu/out/vehicle_local_position_v1)
  - Orbbec Gemini 2 Depth (/camera/depth/image_raw)
  - PX4 Offboard Velocity Control (/fmu/in/trajectory_setpoint, NED frame)
"""
import math
import os
import subprocess
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image
from px4_msgs.msg import (
    OffboardControlMode,
    TrajectorySetpoint,
    VehicleCommand,
    VehicleLocalPosition,
)


class IndoorAvoidDemo(Node):
    def __init__(self, target_alt_m: float = 1.5, max_speed: float = 2.0):
        super().__init__("gdrone_indoor_avoid_demo")
        self.target_z_ned = -abs(target_alt_m)
        self.max_speed = float(max_speed)

        self.counter = 0
        self.phase = "TAKEOFF"  # TAKEOFF -> FLY -> HOVER_END
        self.pos_x = 0.0
        self.pos_y = 0.0
        self.pos_z = 0.0
        self.heading = 0.0
        self.start_yaw = None
        self.start_x = 0.0
        self.start_y = 0.0
        self.xy_valid = False
        self.sectors = [6.0, 6.0, 6.0, 6.0, 6.0]  # FarL, L, C, R, FarR (meters)
        self.has_depth = False

        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.offboard_pub = self.create_publisher(
            OffboardControlMode, "/fmu/in/offboard_control_mode", 10
        )
        self.sp_pub = self.create_publisher(
            TrajectorySetpoint, "/fmu/in/trajectory_setpoint", 10
        )
        self.cmd_pub = self.create_publisher(
            VehicleCommand, "/fmu/in/vehicle_command", 10
        )
        self.create_subscription(
            VehicleLocalPosition, "/fmu/out/vehicle_local_position_v1", self._on_pos, qos
        )
        self.create_subscription(
            VehicleLocalPosition, "/fmu/out/vehicle_local_position", self._on_pos, qos
        )
        self.create_subscription(
            Image, "/GDrone/cam/depth/image_raw", self._on_depth, qos
        )
        self.timer = self.create_timer(0.05, self._loop)  # 20 Hz
        self.get_logger().info(
            f"GDrone Indoor Avoidance Demo started | alt={target_alt_m:.1f}m | max_v={max_speed:.1f}m/s"
        )

    def _now_us(self) -> int:
        return int(self.get_clock().now().nanoseconds / 1000)

    def _on_pos(self, msg: VehicleLocalPosition):
        self.pos_x = float(msg.x)
        self.pos_y = float(msg.y)
        self.pos_z = float(msg.z)
        self.heading = float(msg.heading)
        self.xy_valid = bool(msg.xy_valid)
        if self.start_yaw is None and math.isfinite(self.heading):
            self.start_yaw = self.heading
            self.start_x = self.pos_x
            self.start_y = self.pos_y
            self.get_logger().info(f"Locked corridor heading: {math.degrees(self.start_yaw):.1f} deg")

    def _on_depth(self, msg: Image):
        if msg.encoding == "32FC1":
            d = np.frombuffer(msg.data, dtype=np.float32).reshape(msg.height, msg.width)
        elif msg.encoding == "16UC1":
            d = np.frombuffer(msg.data, dtype=np.uint16).reshape(msg.height, msg.width).astype(np.float32) * 0.001
        else:
            return

        h, w = d.shape
        # Upper-mid band avoids seeing the floor when pitching forward at speed
        band = d[int(h * 0.18) : int(h * 0.48), :]
        clean = np.where(np.isfinite(band) & (band > 0.15), band, 10.0)
        clean = np.clip(clean, 0.15, 10.0)

        # 5 horizontal sectors from left to right
        edges = np.linspace(0, w, 6, dtype=int)
        self.sectors = [
            float(np.percentile(clean[:, edges[i] : edges[i + 1]], 10))
            for i in range(5)
        ]
        self.has_depth = True

    def _send_cmd(self, command: int, param1: float = 0.0, param2: float = 0.0):
        msg = VehicleCommand()
        msg.timestamp = self._now_us()
        msg.command = command
        msg.param1 = float(param1)
        msg.param2 = float(param2)
        msg.target_system = 1
        msg.target_component = 1
        msg.source_system = 1
        msg.source_component = 1
        msg.from_external = True
        self.cmd_pub.publish(msg)

    def _loop(self):
        ocm = OffboardControlMode()
        ocm.timestamp = self._now_us()
        ocm.position = False
        ocm.velocity = True
        ocm.acceleration = False
        ocm.attitude = False
        ocm.body_rate = False
        self.offboard_pub.publish(ocm)

        # Altitude hold (NED: negative Z is up)
        vz = float(np.clip(1.2 * (self.target_z_ned - self.pos_z), -1.2, 1.2))
        vx_body, vy_body = 0.0, 0.0
        yaw_ref = self.start_yaw if self.start_yaw is not None else self.heading
        cos_y, sin_y = math.cos(yaw_ref), math.sin(yaw_ref)

        # Progress along corridor (+X body) and lateral offset (+Y body = Right)
        dx_w = self.pos_x - self.start_x
        dy_w = self.pos_y - self.start_y
        along_m = dx_w * cos_y + dy_w * sin_y
        lateral_m = -dx_w * sin_y + dy_w * cos_y

        fl, l, c, r, fr = self.sectors

        if self.phase == "TAKEOFF":
            if -self.pos_z >= (-self.target_z_ned - 0.18) and self.counter > 60:
                self.phase = "FLY"
                self.get_logger().info("Takeoff complete -> Entering indoor corridor avoidance!")

        elif self.phase == "FLY":
            # Stop safely before end wall (arena end wall at 46.0 m)
            if along_m >= 42.0:
                self.phase = "HOVER_END"
                self.get_logger().info(f"Reached corridor end at {along_m:.2f}m -> Hovering!")
            else:
                # Forward speed scales smoothly with center clearance
                if c < 1.15:
                    vx_body = 0.0
                elif c < 3.0:
                    vx_body = self.max_speed * ((c - 1.15) / (3.0 - 1.15))
                else:
                    vx_body = self.max_speed

                # Lateral avoidance (Body FRD: +Y is Right, -Y is Left)
                left_clear = 0.65 * l + 0.35 * fl
                right_clear = 0.65 * r + 0.35 * fr

                steer = 0.0
                if c < 3.2 or min(l, r) < 1.8:
                    diff = right_clear - left_clear  # >0 => right is clearer => +vy_body (Right)
                    if abs(diff) < 0.25 and c < 2.5:
                        steer = -1.1 if lateral_m > 0.0 else 1.1
                    else:
                        steer = float(np.clip(diff * 0.9, -1.6, 1.6))

                if fl < 1.2:
                    steer += (1.2 - fl) * 1.2
                if fr < 1.2:
                    steer -= (1.2 - fr) * 1.2

                if c > 3.5:
                    steer += float(np.clip(-0.35 * lateral_m, -0.6, 0.6))

                vy_body = float(np.clip(steer, -1.6, 1.6))

        # Transform body-frame (vx_body, vy_body) to world NED velocity
        vx_ned = vx_body * cos_y - vy_body * sin_y
        vy_ned = vx_body * sin_y + vy_body * cos_y

        sp = TrajectorySetpoint()
        sp.timestamp = self._now_us()
        sp.position = [float("nan"), float("nan"), float("nan")]
        sp.velocity = [float(vx_ned), float(vy_ned), float(vz)]
        sp.yaw = float(yaw_ref)
        self.sp_pub.publish(sp)

        self.counter += 1
        if self.counter == 20:
            self._send_cmd(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
            px4_dir = os.environ.get("PX4_DIR", os.path.expanduser("~/PX4-Autopilot"))
            subprocess.Popen(
                [os.path.join(px4_dir, "build/px4_sitl_default/bin/px4-commander"), "arm", "-f"],
                cwd="/tmp/px4_gdrone_rootfs",
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif self.counter == 40:
            self._send_cmd(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
        elif self.counter % 20 == 0:
            self.get_logger().info(
                f"[{self.phase}] along={along_m:.2f}m lat={lateral_m:+.2f}m alt={-self.pos_z:.2f}m | "
                f"L/C/R={l:.1f}/{c:.1f}/{r:.1f}m | v_body=({vx_body:.2f}, {vy_body:+.2f})"
            )


def main():
    rclpy.init()
    node = IndoorAvoidDemo(target_alt_m=1.5, max_speed=2.0)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
