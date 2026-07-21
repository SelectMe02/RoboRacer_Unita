import os

from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node


def launch_setup(context, *args, **kwargs):
    actions = []

    hokuyo_launch_file = '/home/fcsl/ros2_ws/src/hokuyo_bringup/launch/hokuyo.launch.py'
    if os.path.exists(hokuyo_launch_file):
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource([hokuyo_launch_file]),
                launch_arguments=[
                    ('ip_address', LaunchConfiguration('ip_address')),
                    ('ip_port', LaunchConfiguration('ip_port')),
                    ('laser_frame_id', LaunchConfiguration('laser_frame_id')),
                ],
            )
        )
    else:
        actions.append(
            Node(
                package='urg_node',
                executable='urg_node_driver',
                name='urg_node',
                output='screen',
                parameters=[{
                    'ip_address': LaunchConfiguration('ip_address'),
                    'ip_port': LaunchConfiguration('ip_port'),
                    'laser_frame_id': LaunchConfiguration('laser_frame_id'),
                }],
            )
        )

    joy_drive_launch_file = '/home/fcsl/ros2_ws/src/rc_bringup/launch/joy_drive.launch.py'
    if os.path.exists(joy_drive_launch_file):
        actions.append(
            IncludeLaunchDescription(
                PythonLaunchDescriptionSource([joy_drive_launch_file]),
            )
        )
    else:
        actions.append(
            Node(
                package='joy',
                executable='joy_node',
                name='joy_node',
                output='screen',
            )
        )
        actions.append(
            Node(
                package='teleop_twist_joy',
                executable='teleop_node',
                name='teleop_twist_joy',
                output='screen',
            )
        )

    return actions


def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'ip_address',
            default_value='192.168.0.10',
            description='Hokuyo Ethernet IP address',
        ),
        DeclareLaunchArgument(
            'ip_port',
            default_value='10940',
            description='Hokuyo Ethernet TCP port',
        ),
        DeclareLaunchArgument(
            'laser_frame_id',
            default_value='laser',
            description='Frame ID used for LaserScan messages',
        ),
        OpaqueFunction(function=launch_setup),
    ])
