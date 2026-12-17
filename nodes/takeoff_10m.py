#!/usr/bin/env python3
"""Climb GDrone to 10 m via PX4 Offboard Attitude+Thrust (works GPS-denied, zero XY lock needed)."""
import os
import subprocess
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from px4_msgs.msg import (
    OffboardControlMode,
    VehicleAttitudeSetpoint,
    VehicleCommand,
    VehicleLocalPosition,
)


class Takeoff10m(Node):
    def __init__(self, target_alt_m: float = 10.0):
        super().__init__("gdrone_takeoff_10m")
        self.target_alt = float(target_alt_m)
        self.counter = 0
        self.alt_m = 0.0
        self.vz_up = 0.0  # positive up

        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.offboard_pub = self.create_publisher(
            OffboardControlMode, "/fmu/in/offboard_control_mode", 10
        )
        self.att_pub = self.create_publisher(
            VehicleAttitudeSetpoint, "/fmu/in/vehicle_attitude_setpoint_v1", 10
        )
        self.att_pub_legacy = self.create_publisher(
            VehicleAttitudeSetpoint, "/fmu/in/vehicle_attitude_setpoint", 10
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
        self.timer = self.create_timer(0.02, self._loop)  # 50 Hz
        self.get_logger().info(f"Offboard Attitude+Thrust climb to {self.target_alt:.1f} m...")

    def _now_us(self) -> int:
        return int(self.get_clock().now().nanoseconds / 1000)

    def _on_pos(self, msg: VehicleLocalPosition):
        self.alt_m = -float(msg.z)
        self.vz_up = -float(msg.vz)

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
        # PD altitude controller around calibrated hover thrust (~0.45)
        err = self.target_alt - self.alt_m
        desired_vz = max(-2.0, min(3.5, 0.9 * err))
        thrust = 0.45 + 0.14 * (desired_vz - self.vz_up)
        thrust = max(0.15, min(0.85, thrust))

        ocm = OffboardControlMode()
        ocm.timestamp = self._now_us()
        ocm.position = False
        ocm.velocity = False
        ocm.acceleration = False
        ocm.attitude = True
        ocm.body_rate = False
        self.offboard_pub.publish(ocm)

        att = VehicleAttitudeSetpoint()
        att.timestamp = self._now_us()
        att.q_d = [1.0, 0.0, 0.0, 0.0]  # Level hover (roll=0, pitch=0, yaw=0)
        att.thrust_body = [0.0, 0.0, float(-thrust)]  # FRD: negative Z is up
        self.att_pub.publish(att)
        self.att_pub_legacy.publish(att)

        self.counter += 1
        if self.counter == 25:
            self._send_cmd(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
            px4_dir = os.environ.get("PX4_DIR", os.path.expanduser("~/PX4-Autopilot"))
            subprocess.Popen(
                [os.path.join(px4_dir, "build/px4_sitl_default/bin/px4-commander"), "arm", "-f"],
                cwd="/tmp/px4_gdrone_rootfs",
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        elif self.counter == 50:
            # Ensure Offboard mode is engaged after arming
            self._send_cmd(VehicleCommand.VEHICLE_CMD_DO_SET_MODE, 1.0, 6.0)
        elif self.counter > 25 and self.counter % 50 == 0:
            self.get_logger().info(
                f"Altitude: {self.alt_m:.2f} m / {self.target_alt:.1f} m | "
                f"vz={self.vz_up:+.2f} m/s | thrust={thrust:.2f}"
            )


def main():
    rclpy.init()
    node = Takeoff10m(10.0)
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        node.destroy_node()
        rclpy.shutdown()


if __name__ == "__main__":
    main()
