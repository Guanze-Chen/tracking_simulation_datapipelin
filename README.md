# Tracking SDG

本项目用于在 Isaac Sim Workstation / IRA 环境中生成机器人第一视角的目标人跟随、遮挡、出画、重现、身份干扰和 re-lock risk 数据。

当前主线是 Isaac Sim 4.5.0 Workstation。旧 IsaacLab 生成器不是当前主路径。

## 1. 正式启动

正式启动指真实或在线图像流进入下游 tracking pipeline。这个环节依赖另一个项目里的 ROS 节点：

```text
/home/cmit/cgz/face_yolo_gesture_reid/rostopic_image_sub/tracking_pipeline_node.py
```

这个文件不属于本仓库。本仓库负责生成 synthetic episodes、metadata、bbox、QA 和 replay 分析材料；正式在线跟踪由 `face_yolo_gesture_reid` 项目负责。

典型关系是：

```text
相机 / ROS image topic
  -> /home/cmit/cgz/face_yolo_gesture_reid/rostopic_image_sub/tracking_pipeline_node.py
  -> detector / tracker / ReID / memory
  -> 实时跟踪输出
```

正式启动前需要确认：

```bash
cd /home/cmit/cgz/face_yolo_gesture_reid
# 根据该项目自己的环境启动 ROS、模型权重和 topic 配置。
# 本仓库不伪造具体 rosrun/roslaunch 参数，避免误导正式部署。
```

本仓库在正式启动中的作用是提供可控测试片段和标注定义，用来验证下游 pipeline 在以下情况下是否稳定：

```text
target out_of_view
static_occlusion
person_partial_occlusion
identity_interference
relock_risk
```

不要把 Isaac 数据生成命令当成正式 tracker 启动命令。Isaac 生成的是离线数据，`tracking_pipeline_node.py` 处理的是在线图像流。

## 2. Replay 分析、录制

Replay 分析指复盘 Isaac 生成的 episode，检查 overlay 视频、QA、逐帧 metadata，并导出 accepted baseline summary。录制指继续用 Isaac Sim 生成新的场景片段。

### 2.1 进入项目环境

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
export PYTHONPATH=/data/cgz/tracking_sdg
```

### 2.2 查看 accepted baseline 清单

人工验收通过的 baseline 记录在：

```text
configs_l2c/accepted_baselines.yaml
```

导出 summary：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py \
  --registry configs_l2c/accepted_baselines.yaml \
  --output-json reports/accepted_baselines_summary.json
```

输出 JSON：

```text
reports/accepted_baselines_summary.json
```

### 2.3 查看视频和 episode 文件

每个 episode 的基本结构是：

```text
episode/
  rgb/000000.png
  labels/000000.txt
  annotations/frame_labels.jsonl
  camera_params/000000.json
  metadata.json
  preview/overlay.mp4
```

优先查看 registry 中的 `preview_path`。例如：

```text
datasets/task_m_relock_risk_003/episodes/relock_risk_003/preview/overlay.mp4
```

### 2.4 单个 episode QA

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/qa_episode.py \
  --episode-dir datasets/task_m_relock_risk_003/episodes/relock_risk_003 \
  --json
```

关键字段：

```text
event_success_flag
failures
target_lost_frame_count
target_reappeared_after_loss
intended_lost_event_success
intended_partial_occlusion_success
intended_identity_interference_success
partial_occlusion_area_ratio
min_identity_confuser_distance_px
```

### 2.5 从已有原始输出重新生成 metadata / overlay

当代码里的 annotation schema 或 QA 逻辑更新后，旧 episode 可能需要重新转换：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_003.yaml \
  --convert-existing \
  --stop-on-failure
```

只在已有 raw episode 与 config 匹配时使用 `--convert-existing`。不要用它给没有真实证据的事件强行补 label。

### 2.6 录制新的 Isaac 场景

录制前先检查是否已有 Isaac / Kit 进程占用 GPU：

```bash
ps -eo pid,etime,cmd | grep -E "scripts/run_workstation_ira_episode.py|scripts/sdg_scheduler_profiled.py|isaacsim/kit/python/bin/python3" | grep -v grep || true
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || true
```

Dry-run：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_003.yaml \
  --dry-run
```

正式生成：

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_003.yaml \
  --run \
  --stop-on-failure
```

### 2.7 当前项目记忆

历史决策、候选失败原因、人工验收记录和下一步规划记录在：

```text
2026-05-12-memory.md
docs/superpowers/specs/
docs/superpowers/plans/
```
