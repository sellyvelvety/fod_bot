"""
NODE 4 — navigation_node.py
=============================
WHERE TO PUT THIS FILE:
    ~/ros2_ws/src/fod_bot/fod_bot/navigation_node.py

WHAT IT DOES:
    - US1 (front) → stops robot if obstacle detected
    - US2 (side)  → keeps robot straight along runway edge
    - Controls 2WD motors via L298N driver on GPIO
    - Subscribes to /robot/current_zone for awareness

    ON LAPTOP → runs in simulation mode (no GPIO errors)
    ON PI     → controls real motors and sensors

WIRING (change pin numbers to match yours):
    US1 FRONT:   TRIG=23  ECHO=24
    US2 SIDE:    TRIG=27  ECHO=22
    LEFT MOTOR:  ENA=12   IN1=5    IN2=6
    RIGHT MOTOR: ENB=13   IN3=19   IN4=26

INSTALL (Pi only):
    pip3 install RPi.GPIO --break-system-packages
"""

import rclpy
from rclpy.node import Node
from std_msgs.msg import String
import time

# RPi.GPIO only exists on Raspberry Pi — safe fallback for laptop
try:
    import RPi.GPIO as GPIO  # type: ignore
    ON_PI = True
except ImportError:
    GPIO = None
    ON_PI = False


# ── PIN CONFIGURATION — change to match your wiring ──────────────────────────
US1_TRIG = 23   # Front ultrasonic TRIG
US1_ECHO = 24   # Front ultrasonic ECHO
US2_TRIG = 27   # Side ultrasonic TRIG
US2_ECHO = 22   # Side ultrasonic ECHO

ENA  = 12       # Left motor speed PWM
IN1  = 5        # Left motor forward
IN2  = 6        # Left motor backward
ENB  = 13       # Right motor speed PWM
IN3  = 19       # Right motor forward
IN4  = 26       # Right motor backward

# ── DISTANCE THRESHOLDS (cm) ──────────────────────────────────────────────────
OBSTACLE_STOP_DIST = 30   # US1: stop if obstacle closer than this
SIDE_TOO_CLOSE     = 15   # US2: steer left if too close to edge
SIDE_TOO_FAR       = 45   # US2: steer right if drifted too far
BASE_SPEED         = 60   # Motor PWM duty cycle (0-100)


class NavigationNode(Node):
    def __init__(self):
        super().__init__('navigation_node')

        # Track current zone (for logging)
        self.current_zone = 'UNKNOWN'
        self.create_subscription(
            String, '/robot/current_zone', self.zone_callback, 10
        )

        # Setup GPIO only if on Raspberry Pi
        if ON_PI:
            GPIO.setmode(GPIO.BCM)
            GPIO.setwarnings(False)

            for pin in [US1_TRIG, US2_TRIG]:
                GPIO.setup(pin, GPIO.OUT)
                GPIO.output(pin, False)

            for pin in [US1_ECHO, US2_ECHO]:
                GPIO.setup(pin, GPIO.IN)

            for pin in [ENA, IN1, IN2, ENB, IN3, IN4]:
                GPIO.setup(pin, GPIO.OUT)

            self.pwm_left  = GPIO.PWM(ENA, 100)
            self.pwm_right = GPIO.PWM(ENB, 100)
            self.pwm_left.start(0)
            self.pwm_right.start(0)

            self.get_logger().info('✅ navigation_node started — GPIO active (Raspberry Pi)')
        else:
            self.pwm_left  = None
            self.pwm_right = None
            self.get_logger().warn('⚠️  RPi.GPIO not found — simulation mode (laptop)')

        # Navigation loop every 0.1 seconds
        self.create_timer(0.1, self.navigation_loop)

    def zone_callback(self, msg):
        self.current_zone = msg.data

    # ── ULTRASONIC READING ────────────────────────────────────────────────────
    def get_distance(self, trig, echo):
        """Returns distance in cm. Returns 999 if not on Pi."""
        if not ON_PI:
            return 999  # Simulate no obstacle on laptop

        GPIO.output(trig, True)
        time.sleep(0.00001)
        GPIO.output(trig, False)

        pulse_start = time.time()
        timeout = pulse_start + 0.04

        while GPIO.input(echo) == 0:
            pulse_start = time.time()
            if pulse_start > timeout:
                return 999

        pulse_end = time.time()
        timeout = pulse_end + 0.04

        while GPIO.input(echo) == 1:
            pulse_end = time.time()
            if pulse_end > timeout:
                return 999

        distance = ((pulse_end - pulse_start) * 34300) / 2
        return round(distance, 1)

    # ── MOTOR COMMANDS ────────────────────────────────────────────────────────
    def move_forward(self):
        if not ON_PI:
            return
        GPIO.output(IN1, True);  GPIO.output(IN2, False)
        GPIO.output(IN3, True);  GPIO.output(IN4, False)
        self.pwm_left.ChangeDutyCycle(BASE_SPEED)
        self.pwm_right.ChangeDutyCycle(BASE_SPEED)

    def stop(self):
        if not ON_PI:
            return
        GPIO.output(IN1, False); GPIO.output(IN2, False)
        GPIO.output(IN3, False); GPIO.output(IN4, False)
        self.pwm_left.ChangeDutyCycle(0)
        self.pwm_right.ChangeDutyCycle(0)

    def steer_left(self):
        if not ON_PI:
            return
        GPIO.output(IN1, True);  GPIO.output(IN2, False)
        GPIO.output(IN3, True);  GPIO.output(IN4, False)
        self.pwm_left.ChangeDutyCycle(BASE_SPEED)
        self.pwm_right.ChangeDutyCycle(BASE_SPEED // 2)

    def steer_right(self):
        if not ON_PI:
            return
        GPIO.output(IN1, True);  GPIO.output(IN2, False)
        GPIO.output(IN3, True);  GPIO.output(IN4, False)
        self.pwm_left.ChangeDutyCycle(BASE_SPEED // 2)
        self.pwm_right.ChangeDutyCycle(BASE_SPEED)

    # ── NAVIGATION LOGIC ──────────────────────────────────────────────────────
    def navigation_loop(self):
        front_dist = self.get_distance(US1_TRIG, US1_ECHO)
        side_dist  = self.get_distance(US2_TRIG, US2_ECHO)

        self.get_logger().debug(
            f'US1(front)={front_dist}cm | US2(side)={side_dist}cm | Zone={self.current_zone}'
        )

        # Priority 1 — obstacle in front → STOP
        if front_dist < OBSTACLE_STOP_DIST:
            self.stop()
            self.get_logger().warn(f'OBSTACLE at {front_dist}cm — STOPPED')
            return

        # Priority 2 — side correction to stay straight
        if side_dist < SIDE_TOO_CLOSE:
            self.steer_left()
            self.get_logger().info(f'Too close to edge ({side_dist}cm) — steering LEFT')
        elif side_dist > SIDE_TOO_FAR:
            self.steer_right()
            self.get_logger().info(f'Drifting from edge ({side_dist}cm) — steering RIGHT')
        else:
            self.move_forward()

    def destroy_node(self):
        if ON_PI:
            self.stop()
            self.pwm_left.stop()
            self.pwm_right.stop()
            GPIO.cleanup()
        super().destroy_node()


def main(args=None):
    rclpy.init(args=args)
    node = NavigationNode()
    rclpy.spin(node)
    node.destroy_node()
    rclpy.shutdown()