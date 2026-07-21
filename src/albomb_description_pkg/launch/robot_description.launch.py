from launch import LaunchDescription
from launch.substitutions import Command, PathJoinSubstitution
from launch_ros.actions import Node
from launch_ros.substitutions import FindPackageShare


def generate_launch_description():
    model_path = PathJoinSubstitution([
        FindPackageShare('albomb_description_pkg'),
        'urdf',
        'albomb.urdf.xacro',
    ])
    robot_description = {'robot_description': Command(['xacro ', model_path])}

    return LaunchDescription([
        Node(
            package='robot_state_publisher',
            executable='robot_state_publisher',
            name='robot_state_publisher',
            output='screen',
            parameters=[robot_description],
        ),
    ])
