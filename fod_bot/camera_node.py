import rclpy
from rclpy.node import Node
from sensor_msgs.msg import CompressedImage
import cv2


class CameraNode(Node):
    def __init__(self):
        super().__init__('camera_node')

        self.publisher_ = self.create_publisher(
            CompressedImage,
            '/camera/image_raw',
            10
        )

        self.cap = cv2.VideoCapture(2)

        if not self.cap.isOpened():
            self.get_logger().error('Cannot open camera!')
            return

        self.timer = self.create_timer(0.1, self.capture_and_publish)
        self.get_logger().info('camera_node started')

    def capture_and_publish(self):
        ret, frame = self.cap.read()
        if not ret:
            return
        _, jpeg = cv2.imencode('.jpg', frame)
        msg = CompressedImage()
        msg.header.stamp = self.get_clock().now().to_msg()
        msg.format = 'jpeg'
        msg.data = list(jpeg.tobytes())
        self.publisher_.publish(msg)

    def destroy_node(self):
        self.cap.release()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = CameraNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()
