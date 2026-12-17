#!/usr/bin/env python3
"""Live 2x2 viewer for Orbbec Gemini 2 (RGB, Depth, Left IR, Right IR) over ROS 2."""
import cv2
import numpy as np
import rclpy
from rclpy.node import Node
from rclpy.qos import QoSProfile, ReliabilityPolicy, HistoryPolicy
from sensor_msgs.msg import Image


class Gemini2Viewer(Node):
    def __init__(self):
        super().__init__("gemini2_live_viewer")
        self.rgb_img = None
        self.depth_vis = None
        self.left_ir = None
        self.right_ir = None
        self.center_dist_m = float("nan")

        qos = QoSProfile(
            reliability=ReliabilityPolicy.BEST_EFFORT,
            history=HistoryPolicy.KEEP_LAST,
            depth=1,
        )
        self.create_subscription(Image, "/GDrone/cam/color/image_raw", self._on_rgb, qos)
        self.create_subscription(Image, "/GDrone/cam/depth/image_raw", self._on_depth, qos)
        self.create_subscription(Image, "/GDrone/cam/left_ir/image_raw", self._on_left_ir, qos)
        self.create_subscription(Image, "/GDrone/cam/right_ir/image_raw", self._on_right_ir, qos)
        self.create_timer(0.033, self._render)  # ~30 FPS
        self.get_logger().info("Gemini 2 2x2 Viewer started (RGB | Depth / Left IR | Right IR). Press 'q' to close.")

    def _on_rgb(self, msg: Image):
        arr = np.frombuffer(msg.data, dtype=np.uint8).reshape(msg.height, msg.width, -1)
        self.rgb_img = cv2.cvtColor(arr, cv2.COLOR_RGB2BGR) if msg.encoding.lower() in ("rgb8", "r8g8b8") else arr.copy()

    def _on_left_ir(self, msg: Image):
        arr = np.frombuffer(msg.data, dtype=np.uint8).reshape(msg.height, msg.width)
        self.left_ir = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)

    def _on_right_ir(self, msg: Image):
        arr = np.frombuffer(msg.data, dtype=np.uint8).reshape(msg.height, msg.width)
        self.right_ir = cv2.cvtColor(arr, cv2.COLOR_GRAY2BGR)

    def _on_depth(self, msg: Image):
        if msg.encoding == "32FC1":
            d = np.frombuffer(msg.data, dtype=np.float32).reshape(msg.height, msg.width)
        elif msg.encoding == "16UC1":
            d = np.frombuffer(msg.data, dtype=np.uint16).reshape(msg.height, msg.width).astype(np.float32) * 0.001
        else:
            return
        h, w = d.shape
        c_patch = d[h // 2 - 4 : h // 2 + 4, w // 2 - 4 : w // 2 + 4]
        valid_c = c_patch[np.isfinite(c_patch) & (c_patch > 0.1)]
        self.center_dist_m = float(np.median(valid_c)) if valid_c.size > 0 else float("nan")

        clipped = np.where(np.isfinite(d), np.clip(d, 0.15, 6.0), 6.0)
        norm = ((clipped - 0.15) / (6.0 - 0.15) * 255.0).astype(np.uint8)
        vis = cv2.applyColorMap(255 - norm, cv2.COLORMAP_TURBO)
        cv2.drawMarker(vis, (w // 2, h // 2), (255, 255, 255), cv2.MARKER_CROSS, 18, 2)
        self.depth_vis = vis

    def _tile(self, img, title: str, color=(0, 255, 0), w=480, h=300):
        if img is None:
            canvas = np.zeros((h, w, 3), dtype=np.uint8)
            cv2.putText(canvas, f"{title} (waiting...)", (12, h // 2), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (140, 140, 140), 2)
            return canvas
        out = cv2.resize(img, (w, h))
        cv2.putText(out, title, (10, 26), cv2.FONT_HERSHEY_SIMPLEX, 0.68, color, 2)
        return out

    def _render(self):
        dist_txt = f"{self.center_dist_m:.2f} m" if np.isfinite(self.center_dist_m) else ">10 m"
        top = np.hstack([
            self._tile(self.rgb_img, "Gemini 2 RGB (86 deg)", (0, 255, 0)),
            self._tile(self.depth_vis, f"Gemini 2 Depth | Center: {dist_txt}", (255, 255, 255)),
        ])
        bot = np.hstack([
            self._tile(self.left_ir, "Left Stereo IR (+25 mm, mono8)", (0, 220, 255)),
            self._tile(self.right_ir, "Right Stereo IR (-25 mm, mono8)", (0, 220, 255)),
        ])
        cv2.imshow("GDrone - Orbbec Gemini 2 (RGB | Depth / Left IR | Right IR)", np.vstack([top, bot]))
        if (cv2.waitKey(1) & 0xFF) == ord("q"):
            rclpy.shutdown()


def main():
    rclpy.init()
    node = Gemini2Viewer()
    try:
        rclpy.spin(node)
    except KeyboardInterrupt:
        pass
    finally:
        cv2.destroyAllWindows()
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()
