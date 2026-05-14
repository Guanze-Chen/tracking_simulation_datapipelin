# Isaac Sim 4.5.0 人物跟随摄像头方案：IRA 数据管线 + Follow Camera

本文总结两个主要可行方案，用于在 Isaac Sim 4.5.0 中让摄像头持续看到移动人物，并继续使用 `Isaacsim.Replicator.Agent`（IRA）/ `sdg_scheduler.py` / `IRABasicWriter` 将 RGB、相机参数、bbox 等数据落盘。

适用场景：

- 已经在 Workstation 安装版 Isaac Sim 4.5.0 跑通 `tools/agent_sdg/sdg_scheduler.py`；
- 已经能通过 `people_command.txt` 控制 `Character_01` 移动；
- 希望相机“跟着人物走”或“始终看向人物”；
- 希望继续复用 IRA 的数据生成管线，而不是完全自己写 Replicator writer。

---

## 1. 当前已跑通的基础管线

当前推荐继续基于 Workstation 安装版：

```bash
cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES

./python.sh tools/agent_sdg/sdg_scheduler.py \
  -c /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/config.yaml \
  2>&1 | tee sdg_run.log
```

基础 `config.yaml`：

```yaml
isaacsim.replicator.agent:
  version: 0.5.1

  global:
    seed: 123456
    simulation_length: 120

  scene:
    asset_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd

  sensor:
    camera_num: 1

  character:
    asset_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/People/Characters/
    command_file: /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/people_command.txt
    filters: ""
    num: 1

  robot:
    command_file: /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/robot_command.txt
    nova_carter_num: 0
    transporter_num: 0
    write_data: false

  replicator:
    writer: IRABasicWriter
    parameters:
      output_dir: /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output
      rgb: true
      camera_params: true
      object_info_bounding_box_2d_tight: true
      object_info_bounding_box_2d_loose: false
      object_info_bounding_box_3d: false
```

关键点：

```yaml
sensor:
  camera_num: 1
```

不能为 `0`。否则 `IRABasicWriter` 没有 render product，会报：

```text
No valid render products found to initialize the writer.
```

---

## 2. 人物移动命令示例

`people_command.txt` 可以先使用：

```txt
Character_01 GoTo 0 0 0 _
Character_01 GoTo 3 0 0 _
Character_01 GoTo 3 2 0 _
Character_01 GoTo 0 2 0 180
Character_01 Idle 2
```

说明：

- `Character_01`：人物名称；
- `GoTo x y z heading`：走到指定世界坐标；
- `_`：不指定最终朝向；
- `180`：最终朝向角度；
- `Idle 2`：停留 2 秒。

---

# 3. 方案一：使用 IRA 自带 Camera Aiming / Camera Randomization

## 3.1 思路

IRA 本身支持生成 camera，并且默认会让 camera 看向 stage 中的 characters。也就是说，在不改 scheduler 的情况下，可以先使用：

```yaml
sensor:
  camera_num: 1
```

让 IRA 生成相机，再通过 IRA 的 camera randomization settings 控制：

- 是否看向人物；
- 相机距离人物多远；
- 相机高度；
- 相机俯视角；
- 人物 focus height；
- 相机内参是否随机。

这个方案的特点：

```text
优点：
1. 不需要大改 sdg_scheduler.py；
2. 仍然使用官方 IRA + IRABasicWriter；
3. 很适合快速得到“人物在画面中”的数据。

缺点：
1. 更像自动布置相机，不是真正每帧跟随；
2. 如果人物路线很长，固定相机不一定始终覆盖；
3. 对“机器狗第一视角跟随”模拟不够真实。
```

---

## 3.2 可设置的 camera 参数

可以在 Python 里设置：

```python
import carb

settings = carb.settings.get_settings()

# 启用 camera 朝向人物
settings.set("/persistent/exts/isaacsim.replicator.agent/aim_camera_to_character", True)

# 相机看向人物的高度，例如胸口/上半身
settings.set("/persistent/exts/isaacsim.replicator.agent/character_focus_height", 1.2)

# 控制相机与人物之间的距离
settings.set("/persistent/exts/isaacsim.replicator.agent/min_camera_distance", 3.0)
settings.set("/persistent/exts/isaacsim.replicator.agent/max_camera_distance", 5.0)

# 控制相机高度
settings.set("/persistent/exts/isaacsim.replicator.agent/min_camera_height", 1.2)
settings.set("/persistent/exts/isaacsim.replicator.agent/max_camera_height", 1.8)

# 控制相机俯视角
settings.set("/persistent/exts/isaacsim.replicator.agent/min_camera_look_down_angle", 0)
settings.set("/persistent/exts/isaacsim.replicator.agent/max_camera_look_down_angle", 25)

# 关闭相机内参随机，减少数据不确定性
settings.set("/persistent/exts/isaacsim/replicator.agent/randomize_camera_info", False)
```

建议把 settings 设置放在 `SimulationManager.set_up_simulation_from_config_file()` 之前，或者放在自定义 scheduler 初始化时执行。

---

# 4. 方案二：真正的 Follow Camera，每帧跟随人物

## 4.1 思路

真正的 Follow Camera 是每帧读取人物位置，然后移动相机：

```text
target_pos = Character_01 世界坐标
camera_pos = target_pos + offset
camera_rot = look_at(camera_pos, target_pos + focus_height)
```

这样可以实现：

```text
人物走到哪里，相机跟到哪里；
相机始终朝向人物；
IRABasicWriter 继续使用原本的 render product 落盘。
```

这个方案更适合模拟：

- 机器狗跟随人物视角；
- 第三人称跟随视角；
- 侧后方观察视角；
- 目标丢失/重识别/搜索策略的数据采集。

---

## 4.2 推荐工程方式

保留 IRA 负责：

```text
1. 加载 full_warehouse.usd；
2. 加载 Character；
3. 执行 people_command.txt；
4. 创建 camera 和 render product；
5. 使用 IRABasicWriter 输出数据。
```

额外添加一个 Follow Camera Controller 负责：

```text
1. 找到 Character_01；
2. 找到 IRA 创建的 Camera prim；
3. 每帧更新 Camera prim 的 translate / orient；
4. 让 writer 继续记录这个移动相机的视角。
```

推荐做法是复制官方 scheduler：

```bash
cd /data/cgz/isaacsim

cp tools/agent_sdg/sdg_scheduler.py \
   /data/cgz/tracking_sdg/sdg_scheduler_follow_camera.py
```

然后在自定义 scheduler 里加入 Follow Camera 逻辑。

---

## 4.3 打印 Camera 和 Character 路径

因为 IRA 创建的 Camera 路径可能因版本/配置不同而变化，建议先打印所有 Camera prim：

```python
import omni.usd

stage = omni.usd.get_context().get_stage()

for prim in stage.Traverse():
    if prim.GetTypeName() == "Camera":
        print("[Camera]", prim.GetPath())

for prim in stage.Traverse():
    path = str(prim.GetPath())
    if "Character" in path:
        print("[Character Candidate]", prim.GetPath(), prim.GetTypeName())
```

常见 camera 路径可能类似：

```text
/World/Cameras/Camera_01
/Root/Cameras/Camera_0
```

以实际输出为准。

---

## 4.4 Follow Camera Controller 核心代码

下面代码是核心逻辑，用于每帧移动相机并看向人物。

```python
from pxr import UsdGeom, Gf
import omni.usd


def get_world_translation(prim):
    xform = UsdGeom.Xformable(prim)
    matrix = xform.ComputeLocalToWorldTransform(0)
    return matrix.ExtractTranslation()


def ensure_translate_op(prim):
    xform = UsdGeom.Xformable(prim)
    for op in xform.GetOrderedXformOps():
        if op.GetOpType() == UsdGeom.XformOp.TypeTranslate:
            return op
    return xform.AddTranslateOp()


def ensure_orient_op(prim):
    xform = UsdGeom.Xformable(prim)
    for op in xform.GetOrderedXformOps():
        if op.GetOpType() == UsdGeom.XformOp.TypeOrient:
            return op
    return xform.AddOrientOp()


def look_at_quat(camera_pos, target_pos, up=Gf.Vec3d(0, 0, 1)):
    """
    USD Camera 默认看向 local -Z 方向，local +Y 为 up。
    这里构造 camera-to-world rotation。
    """
    forward = (target_pos - camera_pos).GetNormalized()
    right = Gf.Cross(forward, up).GetNormalized()
    true_up = Gf.Cross(right, forward).GetNormalized()

    # Camera local axes:
    # local X = right
    # local Y = true_up
    # local -Z = forward
    m = Gf.Matrix3d(
        right[0], right[1], right[2],
        true_up[0], true_up[1], true_up[2],
        -forward[0], -forward[1], -forward[2],
    )

    return Gf.Quatd(m)


class FollowCameraController:
    def __init__(
        self,
        character_path="/World/Characters/Character_01",
        camera_path=None,
        offset=(-3.0, 0.0, 1.5),
        focus_height=1.2,
        smooth=0.15,
    ):
        self.character_path = character_path
        self.camera_path = camera_path
        self.offset = Gf.Vec3d(*offset)
        self.focus_height = focus_height
        self.smooth = smooth

        self.stage = None
        self.character_prim = None
        self.camera_prim = None
        self.translate_op = None
        self.orient_op = None
        self.last_camera_pos = None

    def setup(self):
        self.stage = omni.usd.get_context().get_stage()

        self.character_prim = self.stage.GetPrimAtPath(self.character_path)
        if not self.character_prim or not self.character_prim.IsValid():
            raise RuntimeError(f"Cannot find character prim: {self.character_path}")

        if self.camera_path is None:
            self.camera_path = self.find_first_camera()

        self.camera_prim = self.stage.GetPrimAtPath(self.camera_path)
        if not self.camera_prim or not self.camera_prim.IsValid():
            raise RuntimeError(f"Cannot find camera prim: {self.camera_path}")

        self.translate_op = ensure_translate_op(self.camera_prim)
        self.orient_op = ensure_orient_op(self.camera_prim)

        print(f"[FollowCamera] character = {self.character_path}")
        print(f"[FollowCamera] camera    = {self.camera_path}")

    def find_first_camera(self):
        cameras = []
        for prim in self.stage.Traverse():
            if prim.GetTypeName() == "Camera":
                cameras.append(str(prim.GetPath()))

        if not cameras:
            raise RuntimeError("No Camera prim found. Keep sensor.camera_num: 1 in config.")

        # 优先使用 IRA 常见目录下的 camera
        for p in cameras:
            if "/World/Cameras" in p or "/Cameras" in p:
                return p

        return cameras[0]

    def update(self):
        target_root = get_world_translation(self.character_prim)
        target_focus = target_root + Gf.Vec3d(0, 0, self.focus_height)

        desired_camera_pos = target_root + self.offset

        if self.last_camera_pos is None:
            camera_pos = desired_camera_pos
        else:
            camera_pos = self.last_camera_pos * (1.0 - self.smooth) + desired_camera_pos * self.smooth

        quat = look_at_quat(camera_pos, target_focus)

        self.translate_op.Set(camera_pos)
        self.orient_op.Set(quat)

        self.last_camera_pos = camera_pos
```

---

## 4.5 在 scheduler 主循环中调用

伪代码如下：

```python
follow_camera = FollowCameraController(
    character_path="/World/Characters/Character_01",
    camera_path=None,
    offset=(-3.0, 0.0, 1.5),
    focus_height=1.2,
    smooth=0.15,
)

follow_camera.setup()

while simulation_is_running:
    follow_camera.update()
    await sim_app.app.next_update_async()
```

注意：

```text
FollowCameraController.setup() 必须在 IRA 已经创建 Character 和 Camera 之后执行；
update() 应该在每帧 render / writer capture 之前调用。
```

由于官方 `sdg_scheduler.py` 的结构可能会随着版本变化，最稳做法是：

```text
1. 先打印 camera / character path；
2. 找到官方 scheduler 里的 simulation loop；
3. 在每帧 update 前插入 follow_camera.update()；
4. 确认 output RGB 中人物是否始终在画面里。
```

---

## 4.6 常用跟随视角参数

### 机器狗第一视角近似

```python
offset = (-2.0, 0.0, 1.0)
focus_height = 1.2
smooth = 0.2
```

### 第三人称跟随视角

```python
offset = (-4.0, 0.0, 2.0)
focus_height = 1.2
smooth = 0.15
```

### 侧后方观察视角

```python
offset = (-3.0, 1.5, 1.6)
focus_height = 1.2
smooth = 0.15
```

说明：当前 offset 是 **世界坐标 offset**。这足够做第一版验证。后续如果要模拟“机器狗始终在人物后方”，需要把 offset 从世界坐标改成人物局部朝向坐标。

---

# 5. 方案三：基于 Look At Behavior 的模块化 Behavior Script

## 5.1 官方思路

Isaac Sim 4.5.0 的 Modular Behavior Scripting 中提供了 `look_at_behavior.py` 示例。官方说明该脚本可以让 prim 持续朝向指定位置或另一个 prim，尤其适合 camera 或 sensor 跟踪移动目标。

这个官方行为本质上是：

```text
让相机转向目标
```

它不一定负责：

```text
让相机平移跟随目标
```

因此可以扩展为：

```text
Follow + LookAt Behavior
```

---

## 5.2 自定义 FollowTargetCameraBehavior 设计

建议新建：

```text
follow_target_camera_behavior.py
```

行为逻辑：

```text
on_init:
  暴露 targetPrimPath、offset、focusHeight、smooth

on_play:
  找到 target prim 和 camera prim

on_update:
  读取 target 世界坐标
  设置 camera 世界坐标为 target + offset
  设置 camera rotation look_at target
```

伪代码：

```python
class FollowTargetCameraBehavior:
    def on_init(self):
        self.target_prim_path = "/World/Characters/Character_01"
        self.offset = (-3.0, 0.0, 1.5)
        self.focus_height = 1.2
        self.smooth = 0.15

    def on_play(self):
        self.stage = omni.usd.get_context().get_stage()
        self.target_prim = self.stage.GetPrimAtPath(self.target_prim_path)
        self.camera_prim = self.prim

    def on_update(self, current_time, delta_time):
        target_pos = get_world_translation(self.target_prim)
        camera_pos = target_pos + Gf.Vec3d(*self.offset)
        target_focus = target_pos + Gf.Vec3d(0, 0, self.focus_height)

        self.set_camera_pose(camera_pos, target_focus)
```

这个方案优点：

```text
1. 行为可以挂在 Camera prim 上；
2. 更符合 Omniverse/Replicator modular behavior 的思路；
3. 后续可以在 UI 中配置 target、offset、smooth；
4. 复用性比直接改 scheduler 更好。
```

缺点：

```text
1. 初次开发成本高；
2. 要确认 Behavior Script 与 IRA 动态创建 camera 的时序；
3. 要确认 writer 绑定的 render product 是否对应这个 camera。
```

---

# 6. 方案对比

| 方案 | 改动量 | 能否真正跟随 | 是否复用 IRABasicWriter | 稳定性 | 推荐阶段 |
|---|---:|---:|---:|---:|---|
| 方案一：IRA 自带 camera aiming | 低 | 否，主要是看向人物 | 是 | 高 | 快速验证 |
| 方案二：修改 scheduler，加 FollowCameraController | 中 | 是 | 是 | 中高 | 当前最推荐 |
| 方案三：Behavior Script 扩展 look_at_behavior | 中高 | 是 | 是，但要处理时序 | 中 | 后续工程化 |

---

# 7. 推荐路线

## 第一阶段：快速拿数据

使用方案一：

```text
camera_num: 1
aim_camera_to_character: True
rgb: true
camera_params: true
bbox: true
```

目标：验证人物移动 + 数据落盘 + bbox 是否正常。

## 第二阶段：加入 FollowCameraController

使用方案二：

```text
复制 sdg_scheduler.py
加入每帧 camera follow + look_at
继续用 IRABasicWriter 输出
```

目标：生成“人物始终在画面中”的连续跟随视角数据。

## 第三阶段：转向机器狗第一视角

将 camera offset 改成接近机器狗传感器安装位置：

```python
offset = (-2.0, 0.0, 1.0)
focus_height = 1.2
```

后续进一步把 camera 挂到虚拟机器人 / follower prim 上，使其更接近真实四足机器人视角。

---

# 8. 输出数据检查

运行后检查：

```bash
find /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output -maxdepth 3 -type f | head -50
```

检查图片：

```bash
find /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output -type f \
  \( -name "*.png" -o -name "*.jpg" -o -name "*.jpeg" \) | head
```

检查 bbox / metadata：

```bash
find /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output -type f \
  \( -name "*.json" -o -name "*.npy" -o -name "*.npz" \) | head
```

---

# 9. 风险与注意事项

## 9.1 相机路径不固定

IRA 自动生成 camera，路径可能变化。不要一开始硬编码 camera path，第一版建议自动遍历。

## 9.2 Character 路径也可能不固定

如果 `/World/Characters/Character_01` 找不到，需要遍历所有 prim，搜索包含 `Character` 的路径。

## 9.3 世界坐标 offset 不等于人物后方

第一版 `offset=(-3,0,1.5)` 是世界坐标偏移。如果人物转弯，相机不会自动保持在人物背后，只是始终保持相对世界偏移。后续应使用人物朝向计算局部坐标 offset。

## 9.4 Writer 只记录绑定 render product 的 camera

不要把 `camera_num` 改成 0。如果自己新建 camera，但 writer 没绑定它，数据不会落盘。最稳做法是：让 IRA 创建 camera/render product，然后移动这个 camera prim。

## 9.5 修改 scheduler 比 Behavior Script 更快

当前阶段优先改 scheduler，因为已经跑通数据管线。Behavior Script 更适合后续工程化。

---

# 10. 附录：参考资料与链接

## A. Isaac Sim 4.5.0 - Replicator Agent Tutorial

说明 IRA config、`sdg_scheduler.py`、scene、sensor、character、robot、replicator writer 等基础流程。

https://docs.isaacsim.omniverse.nvidia.com/4.5.0/replicator_tutorials/tutorial_replicator_agent.html

## B. Isaac Sim 4.5.0 - Agent Control

说明 IRA 支持 human character 和 robot agent，支持 `GoTo`、`Idle`、`LookAround`、`Queue` 等命令。

https://docs.isaacsim.omniverse.nvidia.com/4.5.0/replicator_tutorials/ext_replicator-agent/agent_control.html

## C. Isaac Sim 4.5.0 - Camera Control

说明 IRA camera randomization，默认 camera 会 look at characters，并支持 `aim_camera_to_character`、`character_focus_height`、camera distance、camera height、look down angle 等设置。

https://docs.isaacsim.omniverse.nvidia.com/4.5.0/replicator_tutorials/ext_replicator-agent/camera_control.html

## D. Isaac Sim 4.5.0 - Modular Behavior Scripting

说明 Modular Behavior Script 工作流，并介绍 `look_at_behavior.py`，可让 camera/sensor 持续朝向指定位置或移动 prim。

https://docs.isaacsim.omniverse.nvidia.com/4.5.0/replicator_tutorials/tutorial_replicator_modular_scripting.html

## E. Isaac Sim 4.5.0 - Camera Sensors

说明 Isaac Sim 中 camera 是 USD Camera prim，图像数据通过 camera/render product 获取，可与 Replicator 数据生成管线配合。

https://docs.isaacsim.omniverse.nvidia.com/4.5.0/sensors/isaacsim_sensors_camera.html

## F. Isaac Sim 4.5.0 - Release Notes

说明 Isaac Sim 4.5.0 的 Replicator 相关更新，包括 modular behavior scripting workflow 等内容。

https://docs.isaacsim.omniverse.nvidia.com/4.5.0/overview/release_notes.html

## G. Isaac Lab Camera API：set_world_poses_from_view

虽然这是 Isaac Lab API，不是当前 IRA 主线，但其中 `set_world_poses_from_view(eyes, targets)` 的思想很有参考价值：给定 camera eye 和 target look-at 点，设置 camera pose。它对应 Follow Camera 的核心数学逻辑。

https://isaac-sim.github.io/IsaacLab/main/source/api/lab/isaaclab.sensors.html

## H. NVIDIA Forum：Camera Target / LookAt 相关讨论

说明 Omniverse 中让 camera 持续看向目标的常见做法，和官方 camera target / look-at 行为相关。

https://forums.developer.nvidia.com/t/how-create-camera-target/316565

## I. NVIDIA Forum：Agent SDG Motion Blur 讨论

与 Agent SDG 数据生成有关，虽然主题是 motion blur，但说明 Agent SDG 常用于生成行人移动合成数据，后续如果人物移动导致图像模糊，可以参考该方向处理。

https://forums.developer.nvidia.com/t/agent-sdg-removing-motion-blur/327726

---

# 11. 最终建议

当前最推荐路径：

```text
先使用方案一快速验证：
IRA 自带 camera aiming + IRABasicWriter

再实现方案二：
复制 sdg_scheduler.py
加入 FollowCameraController
每帧更新 IRA 创建的 camera prim
继续使用 IRABasicWriter 落盘
```

不要一开始就重写完整数据管线。你已经跑通 Workstation + IRA + full_warehouse + 人物移动 + writer，下一步最稳的是在这个基础上“移动已有 camera prim”，而不是重新创建 camera/render product/writer。
