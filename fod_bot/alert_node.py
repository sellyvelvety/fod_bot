"""
NODE 5 — alert_node.py
========================
WHERE TO PUT THIS FILE:
  fod_bot_ws/src/fod_bot/fod_bot/alert_node.py

WHAT IT DOES:
  - Subscribes to /fod/detection  (JSON metadata from fod_detector_node)
  - Subscribes to /robot/current_zone (zone name from zone_detector_node)
  - Subscribes to /fod/annotated_image (annotated JPEG from fod_detector_node)
  - When a FOD is detected, builds a full alert combining: zone + risk + image
  - Publishes final structured alert to /fod/alert (visible in Foxglove Studio)
  - Pushes metadata to Firebase Firestore
  - Uploads annotated image to Firebase Storage

SETUP FIREBASE:
  1. Go to https://console.firebase.google.com
  2. Create a project → enable Firestore + Storage
  3. Go to Project Settings → Service Accounts → Generate new private key
  4. Save the JSON file as: ~/fod_bot_ws/firebase_key.json

INSTALL DEPENDENCIES:
  pip3 install firebase-admin
"""

import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
from std_msgs.msg import String
import json
import datetime
import os
import io
import firebase_admin
from firebase_admin import credentials, firestore, storage


# ─── FIREBASE CONFIGURATION ──────────────────────────────────────────────────
FIREBASE_KEY_PATH    = os.path.expanduser('~/fod_bot_ws/firebase_key.json')
FIREBASE_BUCKET_NAME = 'your-project-id.appspot.com'   # ← Replace with your bucket name


class AlertNode(Node):
    def __init__(self):
        super().__init__('alert_node')

        # ── Firebase init ──
        try:
            cred = credentials.Certificate(FIREBASE_KEY_PATH)
            firebase_admin.initialize_app(cred, {'storageBucket': FIREBASE_BUCKET_NAME})
            self.db     = firestore.client()
            self.bucket = storage.bucket()
            self.firebase_ok = True
            self.get_logger().info("🔥 Firebase connected")
        except Exception as e:
            self.firebase_ok = False
            self.get_logger().warn(f"⚠️  Firebase not connected: {e}")

        # ── Internal state ──
        self.current_zone       = "UNKNOWN"
        self.latest_detection   = None      # dict from /fod/detection
        self.latest_image_bytes = None      # raw JPEG bytes from /fod/annotated_image

        # ── Subscribers ──
        self.create_subscription(String,          '/robot/current_zone',   self.zone_callback,      10)
        self.create_subscription(String,          '/fod/detection',        self.detection_callback, 10)
        self.create_subscription(CompressedImage, '/fod/annotated_image',  self.image_callback,     10)

        # ── Publisher → Foxglove sees this ──
        self.alert_pub = self.create_publisher(String, '/fod/alert', 10)

        self.get_logger().info("✅ alert_node started — waiting for FOD detections...")

    # ─── CALLBACKS ───────────────────────────────────────────────────────────

    def zone_callback(self, msg):
        self.current_zone = msg.data

    def image_callback(self, msg):
        self.latest_image_bytes = bytes(msg.data)

    def detection_callback(self, msg):
        """Triggered every time fod_detector_node finds a FOD."""
        try:
            self.latest_detection = json.loads(msg.data)
        except Exception as e:
            self.get_logger().error(f"Failed to parse detection JSON: {e}")
            return

        self.send_alert()

    # ─── ALERT LOGIC ─────────────────────────────────────────────────────────

    def send_alert(self):
        detection  = self.latest_detection
        zone       = self.current_zone
        timestamp  = datetime.datetime.utcnow().isoformat()
        detections = detection.get("detections", [])

        if not detections:
            return

        # Pick the highest-risk detection to headline the alert
        risk_priority = {"dangerous": 3, "low_danger": 2, "negligible": 1}
        top = max(detections, key=lambda d: risk_priority.get(d["risk_level"], 0))

        # ── Build alert payload ──
        alert = {
            "timestamp":   timestamp,
            "zone":        zone,
            "risk_level":  top["risk_level"],
            "object":      top["object"],
            "confidence":  top["confidence"],
            "total_fods":  len(detections),
            "all_detections": detections,
            "message": (
                f"🚨 FOD DETECTED in Zone {zone} | "
                f"Object: {top['object']} | "
                f"Risk: {top['risk_level'].upper()} | "
                f"Confidence: {top['confidence']:.0%}"
            )
        }

        # ── Publish to Foxglove via /fod/alert ──
        alert_msg = String()
        alert_msg.data = json.dumps(alert)
        self.alert_pub.publish(alert_msg)
        self.get_logger().warn(alert["message"])

        # ── Push to Firebase ──
        if self.firebase_ok:
            self.push_to_firebase(alert, timestamp)

    # ─── FIREBASE PUSH ────────────────────────────────────────────────────────

    def push_to_firebase(self, alert: dict, timestamp: str):
        try:
            # 1. Upload annotated image to Firebase Storage
            image_url = None
            if self.latest_image_bytes:
                filename = f"fod_alerts/{timestamp.replace(':', '-')}.jpg"
                blob = self.bucket.blob(filename)
                blob.upload_from_string(self.latest_image_bytes, content_type='image/jpeg')
                blob.make_public()
                image_url = blob.public_url
                self.get_logger().info(f"📸 Image uploaded: {image_url}")

            # 2. Save metadata to Firestore
            doc_data = {**alert, "image_url": image_url}
            self.db.collection("fod_detections").add(doc_data)
            self.get_logger().info("📋 Alert saved to Firestore")

        except Exception as e:
            self.get_logger().error(f"Firebase push failed: {e}")


def main(args=None):
    rclpy.init(args=args)
    node = AlertNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()