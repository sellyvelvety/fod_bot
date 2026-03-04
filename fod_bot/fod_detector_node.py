"""
NODE 3 — fod_detector_node.py
================================
WHERE TO PUT THIS FILE:
  fod_bot_ws/src/fod_bot/fod_bot/fod_detector_node.py

WHAT IT DOES:
  - Subscribes to /camera/image_raw
  - Runs YOLOv8n on each frame to detect FOD objects
  - Classifies each detection into: dangerous / low_danger / negligible
  - Publishes detection result to /fod/detection as a JSON string
  - Also publishes the annotated image (with bounding boxes) to /fod/annotated_image

INSTALL DEPENDENCY:
  pip3 install ultralytics Pillow

YOUR MODEL:
  - Place your trained YOLOv8n model at:
    ~/fod_bot_ws/models/fod_model.pt
  - Classes in your model should be named:
    dangerous, low_danger, negligible
    (or map them inside CLASS_RISK_MAP below)
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String
from ultralytics import YOLO
from PIL import Image, ImageDraw, ImageFont
import io
import json
import os


# ─── MAP YOUR MODEL CLASS NAMES TO RISK LEVELS ──────────────────────────────
# Edit this dict to match your model's actual class names
CLASS_RISK_MAP = {
    "metal":       "dangerous",
    "tool":        "dangerous",
    "bolt":        "dangerous",
    "screw":       "dangerous",
    "wire":        "low_danger",
    "plastic":     "low_danger",
    "gravel":      "negligible",
    "dust":        "negligible",
    # fallback: if class not listed → dangerous (safe default)
}

CONFIDENCE_THRESHOLD = 0.60  # Only report detections above 60% confidence

# Risk level → bounding box color
RISK_COLORS = {
    "dangerous":  "red",
    "low_danger": "orange",
    "negligible": "yellow",
}


class FodDetectorNode(Node):
    def __init__(self):
        super().__init__('fod_detector_node')

        # Load YOLOv8n model
        model_path = os.path.expanduser('~/fod_bot_ws/models/fod_model.pt')
        self.model = YOLO(model_path)
        self.get_logger().info(f"🧠 YOLOv8n model loaded from {model_path}")

        # Subscriber: raw images
        self.subscription = self.create_subscription(
            CompressedImage,
            '/camera/image_raw',
            self.image_callback,
            10
        )

        # Publisher 1: detection metadata as JSON string
        self.detection_pub = self.create_publisher(String, '/fod/detection', 10)

        # Publisher 2: annotated image with bounding boxes drawn
        self.annotated_pub = self.create_publisher(CompressedImage, '/fod/annotated_image', 10)

        self.get_logger().info("✅ fod_detector_node started — listening to /camera/image_raw")

    def image_callback(self, msg):
        # Decode JPEG → PIL Image
        jpeg_bytes = bytes(msg.data)
        image = Image.open(io.BytesIO(jpeg_bytes)).convert("RGB")

        # Run YOLOv8n inference
        results = self.model(image, conf=CONFIDENCE_THRESHOLD, verbose=False)

        detections = []
        draw = ImageDraw.Draw(image)

        for result in results:
            for box in result.boxes:
                confidence = float(box.conf[0])
                class_id   = int(box.cls[0])
                class_name = self.model.names[class_id]
                risk_level = CLASS_RISK_MAP.get(class_name, "dangerous")

                # Bounding box coordinates
                x1, y1, x2, y2 = [int(v) for v in box.xyxy[0]]

                # Draw bounding box on image
                color = RISK_COLORS.get(risk_level, "red")
                draw.rectangle([x1, y1, x2, y2], outline=color, width=3)
                draw.text(
                    (x1, y1 - 15),
                    f"{class_name} ({risk_level}) {confidence:.0%}",
                    fill=color
                )

                detections.append({
                    "object":     class_name,
                    "risk_level": risk_level,
                    "confidence": round(confidence, 2),
                    "bbox":       [x1, y1, x2, y2]
                })

        # Only publish if at least one FOD detected
        if detections:
            # Publish detection metadata
            detection_msg = String()
            detection_msg.data = json.dumps({
                "timestamp":  self.get_clock().now().to_msg().sec,
                "detections": detections
            })
            self.detection_pub.publish(detection_msg)

            # Publish annotated image
            annotated_msg = CompressedImage()
            annotated_msg.header.stamp = self.get_clock().now().to_msg()
            annotated_msg.format = "jpeg"
            buf = io.BytesIO()
            image.save(buf, format="JPEG")
            annotated_msg.data = list(buf.getvalue())
            self.annotated_pub.publish(annotated_msg)

            self.get_logger().warn(f"⚠️  FOD DETECTED: {len(detections)} object(s)")


def main(args=None):
    rclpy.init(args=args)
    node = FodDetectorNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()