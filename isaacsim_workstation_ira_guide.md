# Isaac Sim 4.5.0 从 pip/conda 转向 Workstation 跑 IRA / People / NavMesh 指南

本文总结本次排障后的稳定方案：使用 **Workstation 安装版 Isaac Sim 4.5.0**，通过官方 `tools/agent_sdg/sdg_scheduler.py` 跑 `Isaacsim.Replicator.Agent`，加载 People 角色，在 `full_warehouse.usd` 中按命令移动，并用 `IRABasicWriter` 输出数据。

---

## 1. 最终结论

本次最终跑通的路线是：

```text
Workstation Isaac Sim 4.5.0
+ /data/cgz/isaacsim/python.sh
+ /data/cgz/isaacsim/tools/agent_sdg/sdg_scheduler.py
+ 原始 full_warehouse.usd
+ camera_num: 1
+ IRABasicWriter 开启 rgb / camera_params / bbox
+ output_dir 对 cmit 用户可写
```

不再建议继续用 pip/conda 环境硬拼 IRA/People/NavMesh 工作流。pip/conda 适合 IsaacLab、RL 和基础 Python API，但在本次排障中，IRA 相关链路遇到过：

```text
NavMesh building failed
Navigation 106.4 / 106.5 扩展版本冲突
start_navmesh_baking_and_wait() 卡住
手动保存 NavMesh USD 后 stale NavMesh
```

Workstation 版使用官方 `python.sh`、官方 `.kit` 环境、官方 `tools/agent_sdg`，更接近 NVIDIA 对 IRA 的测试路径。

---

## 2. 不建议继续使用的方式

### 2.1 不建议继续用 pip/conda 直接跑 IRA

pip/conda 中容易出现：

```text
omni.anim.people-0.6.7 需要 omni.anim.navigation.core == 106.4.0
isaacsim.replicator.agent.core-0.5.14 需要 omni.anim.navigation.schema == 106.4.0
```

但环境中又可能自动加载：

```text
omni.anim.navigation.schema-106.5.0
omni.anim.navigation.core-106.5.3
omni.anim.navigation.bundle-106.5.x
omni.anim.navigation.meshtools-106.5.x
```

导致依赖冲突。

### 2.2 不建议使用手动保存过的 full_warehouse_navmesh*.usd

本次尝试过手动保存：

```text
full_warehouse_navmesh.usd
full_warehouse_navmesh_clean.usd
```

后面 Workstation 跑自定义配置时出现过：

```text
Detected stale NavMesh:
the area count or the area names in the NavMesh do not match the areas in INavigation.
```

最终稳定做法是直接使用官方原始：

```yaml
scene:
  asset_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd
```

---

## 3. Workstation 基础验证

进入 Workstation 安装目录：

```bash
cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES
```

验证 headless 能启动：

```bash
./python.sh -c "from isaacsim import SimulationApp; app=SimulationApp({'headless': True}); print('SimulationApp OK'); app.close()"
```

看到：

```text
SimulationApp OK
```

说明 Workstation 安装本身可用。

---

## 4. 不建议在当前 Docker VNC 里启动 selector

当前 Docker 桌面里 `glxinfo -B` 显示：

```text
OpenGL vendor string: Mesa
OpenGL renderer string: llvmpipe
Accelerated: no
```

虽然 `nvidia-smi` 可以看到 RTX 4090，但 GUI OpenGL/GLX 没有走 NVIDIA。此时运行：

```bash
./isaac-sim.selector.sh
```

可能报：

```text
GLXBadFBConfig
```

这不是 Workstation 安装坏了，而是当前 VNC/noVNC 桌面是 CPU 软件渲染。

建议：

```text
跑 SDG：使用 ./python.sh tools/agent_sdg/sdg_scheduler.py
需要可视化：尝试 ./isaac-sim.streaming.sh
不要依赖 isaac-sim.selector.sh
```

---

## 5. 官方默认配置验证

先跑官方默认配置：

```bash
cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES

./python.sh tools/agent_sdg/sdg_scheduler.py \
  -c tools/agent_sdg/default_config.yaml \
  2>&1 | tee sdg_default_run.log
```

检查关键错误：

```bash
grep -n "Error\|Failed\|NavMesh building failed\|stale NavMesh\|Traceback" \
  sdg_default_run.log | tail -100
```

如果没有 `NavMesh building failed`，说明 Workstation 的 IRA/NavMesh 主链路正常。

---

## 6. 最终可用 config.yaml

保存到：

```bash
/data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/config.yaml
```

内容：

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

不能是 `0`。否则会报：

```text
No valid render products found to initialize the writer.
Init recorder fails.
```

同时至少打开一个输出项，例如：

```yaml
rgb: true
camera_params: true
object_info_bounding_box_2d_tight: true
```

---

## 7. people_command.txt 示例

保存到：

```bash
/data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/people_command.txt
```

最小测试版：

```txt
Character_01 GoTo 0 0 0 _
Character_01 GoTo 1 0 0 _
Character_01 Idle 2
```

稍长路线测试版：

```txt
Character_01 GoTo 0 0 0 _
Character_01 GoTo 3 0 0 _
Character_01 GoTo 3 2 0 _
Character_01 GoTo 0 2 0 180
Character_01 Idle 2
```

说明：

```text
Character_01：IRA 生成的人物名称
GoTo x y z heading：移动到指定世界坐标
_：不指定最终朝向
180：最终朝向角度
```

---

## 8. robot_command.txt

当前不使用 robot，可以创建空文件：

```bash
touch /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/robot_command.txt
```

---

## 9. output_dir 权限处理

如果报：

```text
Permission denied: '/data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output'
```

检查：

```bash
id
ls -ld /data/cgz/tracking_sdg/tmp
ls -ld /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
```

如果看到：

```text
drwxr-xr-x 2 root root ... /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
```

说明 `cmit` 用户没有写权限。修复：

```bash
sudo chown -R cmit:cmit /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
chmod -R u+rwX /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
mkdir -p /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output
```

如果容器内 sudo 不方便，在宿主机执行：

```bash
docker exec -u root -it cgz_desk bash
```

进入后：

```bash
chown -R cmit:cmit /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
chmod -R u+rwX /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
mkdir -p /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output
chown -R cmit:cmit /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output
```

验证：

```bash
touch /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output/test.txt
rm /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output/test.txt
```

---

## 10. 正式运行命令

```bash
cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES

./python.sh tools/agent_sdg/sdg_scheduler.py \
  -c /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/config.yaml \
  2>&1 | tee sdg_my_config_camera1.log
```

检查错误：

```bash
grep -n "Error\|Failed\|Permission denied\|No valid render products\|NavMesh building failed\|stale NavMesh\|Traceback" \
  sdg_my_config_camera1.log | tail -100
```

当前已验证可接受的 warning 包括：

```text
Unexpected reference count of 2 for UsdStage ...
TriangleMesh: triangles are too big ...
OgnSdPostRenderVarToHost ...
pxr.AnimGraphSchema is deprecated ...
removePath called on non-existent path ...
```

这些 warning 不影响当前生成结果。

---

## 11. 检查输出

```bash
find /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output -maxdepth 3 -type f | head -50
```

如果安装了 `tree`：

```bash
tree -L 3 /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output
```

如果没有 `tree`：

```bash
find /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output -maxdepth 3 -print | head -100
```

---

## 12. 可视化建议

如果需要可视化，不建议继续使用 VNC/noVNC 桌面启动 selector，因为当前桌面是 llvmpipe。

尝试 Workstation streaming：

```bash
cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES

./isaac-sim.streaming.sh
```

然后使用 Isaac Sim WebRTC Streaming Client 连接。

如果只是做数据生成，继续使用：

```bash
./python.sh tools/agent_sdg/sdg_scheduler.py -c your_config.yaml
```

---

## 13. 常见错误与处理

### 13.1 GLXBadFBConfig

原因：

```text
当前 VNC/noVNC 桌面是 Mesa llvmpipe，不是 NVIDIA OpenGL。
```

处理：

```text
不要跑 isaac-sim.selector.sh
使用 ./python.sh headless
或使用 ./isaac-sim.streaming.sh
```

---

### 13.2 NavMesh building failed

pip/conda 环境中容易出现。Workstation 中优先使用官方原始：

```yaml
scene:
  asset_path: /data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/Environments/Simple_Warehouse/full_warehouse.usd
```

不要优先使用手动保存过的 `full_warehouse_navmesh*.usd`。

---

### 13.3 Detected stale NavMesh

通常是手动保存 USD 时残留旧 NavMesh/Area/Cache。

处理：

```text
改回官方原始 full_warehouse.usd
不要使用 full_warehouse_navmesh.usd / full_warehouse_navmesh_clean.usd
```

---

### 13.4 Permission denied: output

修 output 父目录权限：

```bash
sudo chown -R cmit:cmit /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
chmod -R u+rwX /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe
```

---

### 13.5 No valid render products found

原因：

```yaml
sensor:
  camera_num: 0
```

或 writer 输出全关。

处理：

```yaml
sensor:
  camera_num: 1

replicator:
  parameters:
    rgb: true
    camera_params: true
    object_info_bounding_box_2d_tight: true
```

---

### 13.6 ROS2 Bridge startup failed

如果当前只是跑 IRA / People / SDG，可以先忽略。它不是 recorder 或 NavMesh 失败的主因。

---

## 14. 推荐目录结构

```text
/data/cgz/isaacsim/
├── python.sh
├── tools/
│   └── agent_sdg/
│       ├── sdg_scheduler.py
│       └── default_config.yaml

/data/cgz/isaacsim_assets/Assets/Isaac/4.5/Isaac/
├── Environments/
│   └── Simple_Warehouse/
│       └── full_warehouse.usd
└── People/
    └── Characters/

/data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/
├── config.yaml
├── people_command.txt
├── robot_command.txt
└── output/
```

---

## 15. 最小复现命令汇总

```bash
mkdir -p /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output

touch /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/robot_command.txt

cat > /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/people_command.txt <<'EOF'
Character_01 GoTo 0 0 0 _
Character_01 GoTo 1 0 0 _
Character_01 Idle 2
EOF

cd /data/cgz/isaacsim
export OMNI_KIT_ACCEPT_EULA=YES

./python.sh tools/agent_sdg/sdg_scheduler.py \
  -c /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/config.yaml \
  2>&1 | tee sdg_run.log

grep -n "Error\|Failed\|NavMesh building failed\|stale NavMesh\|Traceback" sdg_run.log | tail -100

find /data/cgz/tracking_sdg/tmp/ira_full_warehouse_probe/output -maxdepth 3 -type f | head -50
```

---

## 16. 本次排障形成的经验

1. pip/conda Isaac Sim 能跑 IsaacLab，不代表能稳定跑 IRA / People / NavMesh / SDG Scheduler。
2. Workstation 版更适合完整 App 工作流。
3. Docker 里 `nvidia-smi` 正常，不代表 GUI OpenGL 正常，要看 `glxinfo -B`。
4. `llvmpipe` 桌面不要跑 `isaac-sim.selector.sh`，优先用 headless 或 streaming。
5. `camera_num: 0` 会导致 writer 没有 render product。
6. `output_dir` 父目录必须对当前用户可写。
7. 原始官方 `full_warehouse.usd` 在 Workstation 下比手动保存的 NavMesh USD 更稳定。
8. Warning 不等于失败，重点看 `Error / Failed / Traceback / NavMesh building failed`。
