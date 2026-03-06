import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
import cv2
import numpy as np


class FakeCameraNode(Node):
    def __init__(self):
        super().__init__('camera_node')
        self.publisher_ = self.create_publisher(
            CompressedImage, '/camera/image_raw', 10
        )
        self.frame_count = 0
        self.timer = self.create_timer(1.0, self.publish_fake_image)
        self.get_logger().info('✅ Fake camera started!')

    def publish_fake_image(self):
        zones = [
            ((0, 0, 255),     'RED'),
            ((0, 255, 255),   'YELLOW'),
            ((255, 255, 255), 'WHITE'),
            ((0, 255, 0),     'GREEN'),
        ]
        idx   = self.frame_count % 4
        color = zones[idx][0]
        name  = zones[idx][1]

        # Create image
        img = np.zeros((480, 640, 3), dtype=np.uint8)
        img[:240, :] = (80, 80, 80)  # top = gray sky
        img[240:, :] = color          # bottom = zone color

        # Draw fake FOD every other frame
        if self.frame_count % 2 == 0:
            cv2.circle(img, (320, 380), 25, (200, 200, 200), -1)
            cv2.putText(img, 'FOD', (300, 385),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 2)
            self.get_logger().warn('⚠️  Fake FOD object in frame!')

        self.frame_count += 1

        _, jpeg = cv2.imencode('.jpg', img)
        msg = CompressedImage()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.format = 'jpeg'
        msg.data = list(jpeg.tobytes())
        self.publisher_.publish(msg)
        self.get_logger().info(f'📸 Frame {self.frame_count} — Zone: {name}')


def main(args=None):
    rclpy.init(args=args)
    node = FakeCameraNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()
