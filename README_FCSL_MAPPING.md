# FCSL 차량 매핑 실행 가이드

이 문서는 Jetson Orin Nano에서 Hokuyo Ethernet LiDAR 네트워크를 설정하고, 차량 bringup과 Cartographer 매핑을 실행하는 절차를 정리한다.

## 현재 차량 설정

| 항목 | 값 |
|---|---|
| Jetson Ethernet 인터페이스 | `enP8p1s0` |
| Jetson 고정 IP | `192.168.0.15/24` |
| Hokuyo IP | `192.168.0.10` |
| Hokuyo TCP 포트 | `10940` |
| NetworkManager 프로필 | `Wired connection 1` |
| LiDAR 토픽 | `/scan` |
| LiDAR 프레임 | `laser_link` |

다른 차량에서 사용할 때는 먼저 실제 Ethernet 인터페이스 이름을 확인하고 아래 명령의 `enP8p1s0`을 변경한다.

```bash
ip -brief link
nmcli device status
```

## 1. 최초 1회 네트워크 설정

Hokuyo용 NetworkManager 프로필에 고정 IP와 자동 연결을 저장한다.

```bash
sudo nmcli connection modify "Wired connection 1" \
  connection.interface-name enP8p1s0 \
  connection.autoconnect yes \
  connection.autoconnect-priority 100 \
  connection.autoconnect-retries 0 \
  ipv4.method manual \
  ipv4.addresses 192.168.0.15/24 \
  ipv4.gateway "" \
  ipv4.dns "" \
  ipv4.never-default yes \
  ipv6.method disabled
```

설정을 즉시 활성화한다.

```bash
sudo nmcli connection up "Wired connection 1"
```

설정이 저장됐는지 확인한다.

```bash
nmcli -f connection.interface-name,connection.autoconnect,connection.autoconnect-retries,ipv4.method,ipv4.addresses \
  connection show "Wired connection 1"
```

다음 값이 표시되어야 한다.

```text
connection.interface-name: enP8p1s0
connection.autoconnect: yes
connection.autoconnect-retries: 0
ipv4.method: manual
ipv4.addresses: 192.168.0.15/24
```

## 2. 부팅 후 네트워크 확인

Hokuyo 전원과 Ethernet 케이블을 연결한 뒤 다음을 확인한다.

```bash
nmcli device show enP8p1s0 | grep GENERAL.CONNECTION
ip -4 addr show enP8p1s0
ip link show enP8p1s0
```

정상 상태에는 다음 내용이 포함되어야 한다.

```text
GENERAL.CONNECTION: Wired connection 1
inet 192.168.0.15/24
LOWER_UP
```

프로필이 활성화되지 않았다면 다시 올린다.

```bash
sudo nmcli connection up "Wired connection 1"
```

LiDAR 연결을 직접 확인한다.

```bash
ping -I enP8p1s0 -c 3 192.168.0.10
nc -vz 192.168.0.10 10940
```

프로젝트 진단 스크립트로 전체 상태를 확인한다.

```bash
source /opt/ros/humble/setup.bash
source ~/ros2_ws/install/setup.bash
ros2 run hokuyo_bringup check_hokuyo_network.sh
```

모든 항목이 `[OK]`여야 한다.

## 3. 실행 전 공통 환경 설정

새 터미널마다 아래 순서로 workspace를 불러온다.

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash
```

`rc_bringup`이 검색되는지 확인할 수 있다.

```bash
ros2 pkg prefix rc_bringup
```

정상 출력 예시:

```text
/home/fcsl/vesc_ws/install/rc_bringup
```

## 4. Launch 1: 차량 및 센서 bringup

첫 번째 터미널에서 실행한다.

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch f1tenth_stack bringup_launch.py
```

이 launch는 다음 기능을 실행한다.

- Hokuyo LiDAR 및 `/scan`
- VESC driver
- joystick, 안전 필터 및 `/cmd_vel`
- `vesc_to_odom_node` 및 raw `/odom`
- `robot_state_publisher` 및 URDF 기반 센서 TF

동일한 시점에 `hokuyo_bringup/hokuyo.launch.py` 또는 `rc_bringup/joy_drive.launch.py`를 따로 실행하지 않는다. 중복 드라이버가 동일한 장치에 접근할 수 있다.

bringup 입력과 출력을 확인한다.

```bash
ros2 topic hz /scan
ros2 topic hz /sensors/core
ros2 topic hz /odom
ros2 run tf2_ros tf2_echo base_link laser_link
```

## 5. Launch 2: Cartographer 매핑

bringup을 계속 실행한 상태에서 두 번째 터미널을 열고 실행한다.

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch stack_master mapping_launch.xml map_name:=test_map
```

`test_map`은 원하는 공백 없는 맵 이름으로 변경할 수 있다.

매핑 데이터 흐름은 다음과 같다.

```text
/odom + /sensors/imu/raw
          -> EKF
          -> /early_fusion/odom + odom -> base_link

/scan + /early_fusion/odom + TF
          -> Cartographer
          -> /map + map -> odom
```

정상 동작을 확인한다.

```bash
ros2 topic hz /early_fusion/odom
ros2 topic hz /map
ros2 run tf2_ros tf2_echo odom base_link
ros2 run tf2_ros tf2_echo map odom
```

매핑을 마치면 `mapping_launch.xml`을 실행한 터미널에서 `y`를 눌러 맵을 저장한다.

## 6. RViz2로 매핑 확인

Cartographer는 RViz2 없이도 맵을 생성한다. 실시간으로 확인하려면 별도 터미널에서 실행한다.

```bash
source /opt/ros/humble/setup.bash
source ~/race_stack/install/local_setup.bash
rviz2
```

RViz2에서 다음 display를 설정한다.

- Global Options / Fixed Frame: `map`
- Map: `/map`
- LaserScan: `/scan`
- TF
- RobotModel: `/robot_description`

## 7. `test_map` 글로벌 웨이포인트 생성

이 문서에서는 임시 맵을 만들지 않고 아래 맵만 계속 사용한다.

```text
/home/fcsl/race_stack/src/race_stack/stack_master/maps/test_map
```

매핑 및 bringup 관련 프로세스를 종료한 뒤 planner를 실행한다. `map_name`을 생략하면 존재하지 않는 기본 맵 `latest`를 찾으므로 반드시 `test_map`을 명시한다.

```bash
cd ~/race_stack
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch stack_master planner_launch.xml map_name:=test_map
```

planner는 다음 작업을 수행한다.

- 저장된 `test_map.png`, `test_map.yaml` 로드
- 트랙 중심선 및 경계 추출
- minimum-curvature 글로벌 경로 생성
- shortest-path 경로 생성
- 속도 섹터 및 추월 섹터 선택 GUI 실행

두 섹터 GUI에서 구간을 선택한 뒤 각각 `Done`을 누른다. 결과는 같은 맵 폴더에 저장된다.

```text
test_map/
├── test_map.png
├── test_map.yaml
├── test_map.pbstream
├── pf_map.png
├── pf_map.yaml
├── global_waypoints.json
├── speed_scaling.yaml
└── ot_sectors.yaml
```

파일별 역할은 다음과 같다.

| 파일 | 역할 |
|---|---|
| `global_waypoints.json` | 중심선, 글로벌 경로, shortest path, 트랙 경계 |
| `speed_scaling.yaml` | 웨이포인트 ID 기준 속도 섹터와 배율 |
| `ot_sectors.yaml` | 추월 섹터 및 활성화 여부 |

`speed_scaling.yaml`의 `start`와 `end`는 거리나 좌표가 아니라 글로벌 웨이포인트 ID이다. 시작 웨이포인트가 변경되면 모든 섹터를 다시 지정해야 한다.

생성 확인:

```bash
ls -lh ~/race_stack/src/race_stack/stack_master/maps/test_map/global_waypoints.json
ls -lh ~/race_stack/src/race_stack/stack_master/maps/test_map/speed_scaling.yaml
ls -lh ~/race_stack/src/race_stack/stack_master/maps/test_map/ot_sectors.yaml
```

planner와 섹터 GUI 작업이 모두 끝났으면 `Ctrl+C`로 종료한다. 실제 주행 중에는 `planner_launch.xml`을 함께 실행하지 않는다.

## 8. 웨이포인트 자율주행 실행

기존 관련 노드가 남아 있으면 토픽과 하드웨어 드라이버가 중복될 수 있다. 실행 전 기존 bringup, localization, planner, waypoint publisher, sector tuner, state machine 및 controller를 모두 종료한다.

### 터미널 1: FCSL 차량 및 센서 bringup

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch f1tenth_stack bringup_launch.py
```

이 bringup에는 FCSL 안전 명령 mux가 포함돼 있다.

- `LB`를 누르는 동안: 수동주행
- `X`를 누르는 동안: 자동주행
- 아무 버튼도 누르지 않음: 정지
- 수동과 자동이 동시에 요청되면 `LB` 수동주행 우선
- joystick 또는 명령 timeout 발생 시 정지
- 현재 자동주행 속도 상한: `0.3 m/s`
- 현재 자동 조향각 상한: `0.5 rad`

확인:

```bash
ros2 node list | grep safe_cmd_mux
ros2 param get /safe_cmd_mux auto_enable_button
ros2 topic info -v /cmd_vel
```

정상 상태에서는 `/safe_cmd_mux`가 존재하고 `auto_enable_button`은 `2`이며, `/cmd_vel` publisher는 `safe_cmd_mux` 하나여야 한다. `teleop_node`의 출력은 `/cmd_vel_teleop`으로 분리된다.

### 터미널 2: `test_map` localization

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch state_estimation state_estimation_launch.xml \
  mapping_bool:=False \
  map_name:=test_map \
  frenet_bool:=True
```

확인:

```bash
ros2 topic hz /car_state/odom
ros2 topic hz /car_state/frenet/odom
ros2 run tf2_ros tf2_echo map base_link
```

### 터미널 3: 웨이포인트, 섹터, state machine 및 controller

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch stack_master fcsl_time_trials_launch.xml map_name:=test_map
```

이 launch는 다음 노드를 함께 실행한다.

- FCSL용 `global_parameters`
- global trajectory publisher
- speed `sector_tuner`
- `ot_interpolator`
- time-trial `state_machine`
- FCSL wheelbase를 사용하는 PP controller

확인:

```bash
ros2 topic echo /state --once
ros2 topic hz /global_waypoints
ros2 topic hz /global_waypoints_scaled
ros2 topic hz /local_waypoints
ros2 topic hz /drive
ros2 topic hz /cmd_vel
```

정상적인 데이터 흐름은 다음과 같다.

```text
global_waypoints.json
        -> /global_waypoints
        -> sector_tuner
        -> /global_waypoints_scaled
        -> state_machine
        -> /local_waypoints
        -> controller
        -> /drive (AckermannDriveStamped)
        -> safe_cmd_mux
        -> /cmd_vel (Twist)
        -> cmd_vel_to_vesc
        -> VESC
```

## 9. 통합 RViz 시각화

위 세 터미널을 유지한 상태에서 네 번째 터미널에 실행한다.

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash

ros2 launch stack_master fcsl_rviz_launch.xml
```

전용 RViz는 `/map`, `/scan`, TF, 로봇 모델, 글로벌·shortest·local 웨이포인트, 트랙 경계, 속도·추월 섹터, lookahead 및 steering marker를 표시한다. Fixed Frame은 `map`이다.

## 10. 현재 확인된 문제와 해결해야 할 항목

### 자동주행 시작 시 localization이 크게 흔들리는 문제

수동주행에서는 localization이 정상이나 X 버튼으로 자동주행을 허용하는 순간 RViz의 pose, scan 또는 controller marker가 크게 흔들리는 현상이 확인됐다. 아직 해결되지 않았으므로 차량을 바닥에 놓은 자동주행 시험을 진행하지 않는다.

현재 유력한 원인은 다음과 같다.

- 차량 heading과 첫 local waypoint의 `psi_rad` 불일치
- controller가 시작 직후 큰 조향각을 반복 출력
- FCSL 차량에 대해 PP 파라미터가 아직 보정되지 않음
- 조향 명령 기반 odometry와 실제 조향각 사이의 gain 또는 부호 오차
- 잘못된 lookahead point 선택

바퀴를 띄운 상태에서 다음 값을 기록해 원인을 구분한다.

```bash
ros2 topic echo /drive --once
ros2 topic echo /cmd_vel --once
ros2 topic echo /car_state/pose --once
ros2 topic echo /local_waypoints --once
```

확인할 조건:

- `/drive.drive.speed`가 비정상적으로 크지 않아야 한다.
- `/drive.drive.steering_angle`이 시작부터 지속적으로 `±0.5 rad` 근처에 붙지 않아야 한다.
- `/cmd_vel.linear.x`는 `0.3 m/s`를 넘지 않아야 한다.
- `/drive.drive.steering_angle`과 `/cmd_vel.angular.z`의 부호와 크기가 대응해야 한다.
- 차량 yaw와 첫 local waypoint의 `psi_rad`가 같은 진행 방향이어야 한다.

원인 확인 전에는 `joy_drive.launch.py`의 자동 제한을 더 낮춰 시험한다.

```python
'max_auto_speed': 0.1,
'max_steering_angle': 0.15,
```

### FCSL controller 파라미터 미보정

현재 `stack_master/config/FCSL/l1_params.yaml`은 초기 동작을 위한 보수적 기본 설정이며 실차에서 검증된 최종 튜닝값이 아니다. `wheelbase`는 기존 FCSL bringup 값인 `0.324 m`를 사용한다. lookahead와 조향 관련 파라미터는 저속 실차 시험을 통해 조정해야 한다.

### X 버튼 번호 확인 필요

안전 mux는 Logitech F710 XInput 기준 `X=buttons[2]`, `LB=buttons[4]`로 설정돼 있다. 실제 controller mapping이 다를 수 있으므로 확인한다.

```bash
ros2 topic echo /joy
```

X를 눌렀을 때 `buttons[2]`가 `1`인지 확인한다. bringup 터미널에는 `Command mode: AUTO`, 버튼을 놓으면 `Command mode: STOP`이 출력돼야 한다.

### 글로벌 시작점과 섹터 인덱스

차량을 물리적으로 Sector2에 놓는 것은 local waypoint 선택 위치만 바꾸며 글로벌 `S=0`, waypoint ID 또는 섹터 번호는 변경하지 않는다. 글로벌 시작점을 바꾸면 `global_waypoints.json`과 두 섹터 YAML을 다시 생성해야 한다. 현재 운용 방침은 임시 맵 없이 `test_map`만 계속 사용하는 것이다.

### 존재하지 않는 기본 맵 `latest`

다음처럼 `map_name`을 생략하면 planner는 존재하지 않는 `latest/latest.yaml`을 찾다가 실패한다.

```bash
ros2 launch stack_master planner_launch.xml
```

항상 다음처럼 실행한다.

```bash
ros2 launch stack_master planner_launch.xml map_name:=test_map
```

### 전체 colcon 빌드의 simulator 오류

전체 workspace 빌드 시 `f110_gym`의 `egg_base: gym does not exist` 오류가 발생할 수 있다. 실차 작업에서는 필요한 패키지만 선택 빌드하거나 simulator 패키지를 제외한다.

```bash
colcon build --symlink-install --packages-skip f110_gym f1tenth_gym_ros
```

가능하면 변경한 패키지만 선택 빌드한다.

```bash
colcon build --symlink-install --packages-select stack_master
colcon build --symlink-install --packages-select global_planner
```

### 중복 VESC package 경고

`vesc_driver`와 `vesc_ackermann`이 `vesc_ws`와 `race_stack` 양쪽에 존재한다. 새 터미널에서는 source 순서를 항상 일정하게 유지하고 하드웨어 드라이버를 중복 실행하지 않는다.

```bash
source /opt/ros/humble/setup.bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash
```

## 11. Planner Python 의존성

현재 웨이포인트 생성에 성공한 핵심 버전은 다음과 같다.

```text
numpy                           1.24.4
scipy                           1.8.0
matplotlib                      3.5.1
opencv-python                   4.5.4
scikit-image                    0.19.2
trajectory-planning-helpers     0.79
quadprog                        0.1.13
casadi                          3.7.2
scikit-learn                    1.3.2
joblib                          1.5.3
threadpoolctl                   3.6.0
tqdm                            installed
global-racetrajectory-optimization 0.0.1 (editable install)
```

`quadprog 0.1.7`은 현재 ARM64 환경에서 undefined-symbol 오류가 발생했으므로 사용하지 않는다. NumPy 2.x는 Ubuntu의 OpenCV, Matplotlib 및 SciPy와 ABI 충돌하므로 사용하지 않는다.

## 12. 문제 해결

### `NO-CARRIER` 또는 `state DOWN`

고정 IP가 있어도 물리 링크가 연결되지 않은 상태다. Hokuyo 전원, Ethernet 케이블, 커넥터와 포트 LED를 확인한다. 정상 상태는 `LOWER_UP`이다.

### Hokuyo `could not open ethernet port`

먼저 네트워크 진단을 실행한다. 기존 Hokuyo 드라이버가 연결을 점유한 경우 모든 드라이버를 종료한 뒤 하나만 실행한다.

```bash
pkill -f urg_node_driver
ros2 run hokuyo_bringup check_hokuyo_network.sh
```

### `package 'rc_bringup' not found`

현재 터미널에서 `vesc_ws`가 source되지 않았다.

```bash
source ~/vesc_ws/install/setup.bash
source ~/race_stack/install/local_setup.bash
```

### VESC `Invalid checksum` 또는 `Out-of-sync`

`vesc_driver_node`가 중복 실행됐는지 확인한다.

```bash
pgrep -af vesc_driver_node
sudo fuser -v /dev/ttyVESC
```

VESC driver는 하나만 실행되어야 한다.

### `/map`이 발행되지 않음

Cartographer 입력을 순서대로 확인한다.

```bash
ros2 topic hz /scan
ros2 topic hz /odom
ros2 topic hz /early_fusion/odom
ros2 run tf2_ros tf2_echo base_link laser_link
ros2 run tf2_ros tf2_echo odom base_link
```

완전한 TF 트리는 다음과 같아야 한다.

```text
map -> odom -> base_link -> chassis -> laser_link
                                  -> imu_link
```
