from setuptools import setup

package_name = 'fod_bot'

setup(
    name=package_name,
    version='1.0.0',
    packages=[package_name],
    data_files=[
        ('share/ament_index/resource_index/packages', ['resource/' + package_name]),
        ('share/' + package_name, ['package.xml']),
    ],
    install_requires=['setuptools'],
    zip_safe=True,
    maintainer='selma',
    maintainer_email='selma@example.com',
    description='FOD Detection Robot ROS2 nodes',
    license='MIT',
    entry_points={
        'console_scripts': [
            'camera_node     = fod_bot.camera_node:main',
            'fake_camera     = fod_bot.fake_camera_node:main',
            'zone_detector   = fod_bot.zone_detector_node:main',
            'fod_detector    = fod_bot.fod_detector_node:main',
            'navigation_node = fod_bot.navigation_node:main',
            'alert_node      = fod_bot.alert_node:main',
        ],
    },
)
