"""
NODE 2 — zone_detector_node.py
================================
WHERE TO PUT THIS FILE:
  fod_bot_ws/src/fod_bot/fod_bot/zone_detector_node.py

WHAT IT DOES:
  - Subscribes to /camera/image_raw (JPEG from camera_node)
  - Reads the BOTTOM HALF of the image (floor area, not sky)
  - Counts pixels for each zone color: RED / YELLOW / WHITE / GREEN
  - Publishes the dominant color as a string to /robot/current_zone
  - NO OpenCV — uses Pillow (PIL) for image processing

INSTALL DEPENDENCY:
  pip3 install Pillow

ZONE COLOR MAP:
  RED    → Zone 1
  YELLOW → Zone 2
  WHITE  → Zone 3
  GREEN  → Zone 4
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String
from PIL import Image
import io


class ZoneDetectorNode(Node):
    def __init__(self):
        super().__init__('zone_detector_node')

        # Subscriber: receives images from camera_node
        self.subscription = self.create_subscription(
            CompressedImage,
            '/camera/image_raw',
            self.image_callback,
            10
        )

        # Publisher: sends detected zone name
        self.publisher_ = self.create_publisher(String, '/robot/current_zone', 10)

        self.get_logger().info("✅ zone_detector_node started — listening to /camera/image_raw")

    def image_callback(self, msg):
        # Decode JPEG bytes → PIL Image
        jpeg_bytes = bytes(msg.data)
        image = Image.open(io.BytesIO(jpeg_bytes)).convert("RGB")

        # Only analyze the BOTTOM HALF of the image (the floor)
        width, height = image.size
        floor_crop = image.crop((0, height // 2, width, height))

        # Count color pixels
        zone = self.detect_dominant_zone(floor_crop)

        # Publish zone
        out_msg = String()
        out_msg.data = zone
        self.publisher_.publish(out_msg)
        self.get_logger().info(f"📍 Current Zone: {zone}")

    def detect_dominant_zone(self, image):
        """
        Counts how many pixels match each zone color using HSV-like ranges.
        Returns the zone with the most matching pixels.
        """
        pixels = list(image.getdata())

        counts = {"RED": 0, "YELLOW": 0, "WHITE": 0, "GREEN": 0, "UNKNOWN": 0}

        for r, g, b in pixels:
            zone = self.classify_pixel(r, g, b)
            counts[zone] += 1

        # Remove UNKNOWN before finding dominant
        color_counts = {k: v for k, v in counts.items() if k != "UNKNOWN"}
        dominant = max(color_counts, key=color_counts.get)

        # Only trust the result if at least 10% of pixels matched
        total = sum(color_counts.values())
        if color_counts[dominant] < total * 0.10:
            return "UNKNOWN"

        return dominant

    def classify_pixel(self, r, g, b):
        """
        Classifies a single RGB pixel into a zone color.
        Tune these thresholds to match your actual painted floor colors.
        """
        # RED: high red, low green, low blue
        if r > 150 and g < 80 and b < 80:
            return "RED"

        # GREEN: high green, low red, low blue
        if g > 150 and r < 80 and b < 80:
            return "GREEN"

        # YELLOW: high red + high green, low blue
        if r > 150 and g > 150 and b < 80:
            return "YELLOW"

        # WHITE: all channels high
        if r > 200 and g > 200 and b > 200:
            return "WHITE"

        return "UNKNOWN"


def main(args=None):
    rclpy.init(args=args)
    node = ZoneDetectorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()