# FOD Robot — ROS 2 Node Setup Guide

## 📁 Where to Put Each File

```
~/fod_robot_ws/
├── src/
│   └── fod_robot/
│       ├── package.xml           ← package.xml (this folder)
│       ├── setup.py              ← setup.py    (this folder)
│       ├── setup.cfg             ← create manually (see below)
│       ├── resource/
│       │   └── fod_robot         ← empty file, just create it
│       └── fod_robot/
│           ├── __init__.py       ← empty file, just create it
│           ├── camera_node.py
│           ├── zone_detector_node.py
│           ├── fod_detector_node.py
│           ├── navigation_node.py
│           └── alert_node.py
└── models/
    └── fod_model.pt              ← your trained YOLOv8n model
```

---

## 🚀 Step-by-Step Setup

### 1. Create the workspace
```bash
mkdir -p ~/fod_robot_ws/src
cd ~/fod_robot_ws/src
ros2 pkg create --build-type ament_python fod_robot
```

### 2. Copy all node files into the package
```bash
# Copy all 5 node .py files into:
~/fod_robot_ws/src/fod_robot/fod_robot/
```

### 3. Create setup.cfg (required by ROS 2)
Create the file `~/fod_robot_ws/src/fod_robot/setup.cfg` with this content:
```
[develop]
script_dir=$base/lib/fod_robot

[install]
install_scripts=$base/lib/fod_robot
```

### 4. Create the empty __init__.py
```bash
touch ~/fod_robot_ws/src/fod_robot/fod_robot/__init__.py
```

### 5. Install Python dependencies
```bash
pip3 install ultralytics Pillow firebase-admin
sudo apt install -y python3-picamera2
pip3 install RPi.GPIO
```

### 6. Build the package
```bash
cd ~/fod_robot_ws
colcon build
source install/setup.bash
```

---

## ▶️ Running the Nodes

Open **5 separate terminals** on the Raspberry Pi. In each one:
```bash
source ~/fod_robot_ws/install/setup.bash
```

Then run one node per terminal:

| Terminal | Command |
|----------|---------|
| 1 | `ros2 run fod_robot camera_node` |
| 2 | `ros2 run fod_robot zone_detector` |
| 3 | `ros2 run fod_robot fod_detector` |
| 4 | `ros2 run fod_robot navigation_node` |
| 5 | `ros2 run fod_robot alert_node` |

---

## 🔌 GPIO Wiring Reference

### Ultrasonic Sensors (HC-SR04)
| Sensor | Pin | GPIO |
|--------|-----|------|
| US1 FRONT TRIG | obstacle detection | GPIO 23 |
| US1 FRONT ECHO | obstacle detection | GPIO 24 |
| US2 SIDE TRIG  | straight tracking  | GPIO 27 |
| US2 SIDE ECHO  | straight tracking  | GPIO 22 |

### Motors (L298N driver)
| Signal | GPIO |
|--------|------|
| ENA (left speed PWM)  | GPIO 12 |
| IN1 (left forward)    | GPIO 5  |
| IN2 (left backward)   | GPIO 6  |
| ENB (right speed PWM) | GPIO 13 |
| IN3 (right forward)   | GPIO 19 |
| IN4 (right backward)  | GPIO 26 |

> ⚠️ Change these pin numbers in navigation_node.py to match your actual wiring.

---

## 🌐 ROS 2 Topics Overview

| Topic | Type | Publisher | Subscribers |
|-------|------|-----------|-------------|
| `/camera/image_raw` | CompressedImage | camera_node | zone_detector, fod_detector |
| `/robot/current_zone` | String | zone_detector | navigation_node, alert_node |
| `/fod/detection` | String (JSON) | fod_detector | alert_node |
| `/fod/annotated_image` | CompressedImage | fod_detector | alert_node |
| `/fod/alert` | String (JSON) | alert_node | Foxglove Studio |

---

## 📺 Foxglove Studio Setup

1. Install Foxglove Studio on your PC: https://foxglove.dev
2. Connect to the Raspberry Pi via WebSocket:
   - On Pi: `ros2 launch foxglove_bridge foxglove_bridge_launch.xml`
   - In Foxglove: Open Connection → `ws://<raspberry-pi-ip>:8765`
3. Add panels:
   - **Image panel** → subscribe to `/fod/annotated_image`
   - **Log panel** → subscribe to `/fod/alert`

---

## 🔥 Firebase Setup

1. Go to https://console.firebase.google.com
2. Create a project
3. Enable **Firestore Database** and **Storage**
4. Go to Project Settings → Service Accounts → Generate new private key
5. Save as `~/fod_robot_ws/firebase_key.json`
6. In `alert_node.py`, set `FIREBASE_BUCKET_NAME` to your bucket name

---

## 🎨 Zone Color Tuning

In `zone_detector_node.py`, the `classify_pixel()` function uses RGB thresholds.
You **must tune these values** to match your actual painted floor colors under your lighting conditions.

Quick way to find your RGB values:
```python
from PIL import Image
img = Image.open("test_photo.jpg")
# Click a pixel in your zone and print its RGB
print(img.getpixel((320, 400)))  # (R, G, B)
```