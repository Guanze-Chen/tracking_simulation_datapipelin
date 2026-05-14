# Isaac Sim 数据采集 Roadmap：面向 Lightweight Selector 的身份记忆策略训练数据

> 版本：v1.0  
> 目标场景：机器人第一视角目标人跟随、目标丢失后 safe re-locking、相似干扰人导致的 memory corruption / wrong re-lock  
> 研究主线：Bounded Visual Identity Memory Management Policy for Distractor-Robust Robot Person Re-locking  
> 输出文件：用于训练 lightweight selector 的 synthetic + real 混合数据集，以及可复现实验脚本。

---

## 0. 一句话目标

本路线图不是为了在 Isaac Sim 中训练一个完整 tracker，也不是为了训练机器人搜索策略，而是为了批量生成：

```text
目标人被遮挡 / 出画 / 重现 / 与相似干扰人交叉 / 错误重锁定风险
```

这些真实世界中难以大量采集的高风险片段，并自动导出：

```text
RGB / Depth / bbox / instance id / occlusion / camera pose / 人物身份 / tracklet 标签 / memory-action 标签
```

最终服务于一个 lightweight selector：

```text
candidate tracklet + memory state
    -> candidate_action: positive / negative / shadow / reject
    -> relock_action: allow / reject / uncertain
    -> eviction_score 或 keep/evict
```

---

## 1. 总体技术路线

```text
Isaac Sim / Replicator / IRA
        ↓
场景生成：走廊、广场、办公室、园区道路、拐角、人群区域
        ↓
人物生成：target + distractors + hard negatives
        ↓
机器人第一视角相机轨迹：scripted camera rig / robot-mounted camera
        ↓
事件脚本：遮挡、交叉、出画、重现、同色衣服、多目标干扰
        ↓
Synthetic Data Writer
        ↓
输出 RGB / Depth / bbox / instance / segmentation / camera_params / metadata
        ↓
离线处理：
    YOLO / ByteTrack / ReID / face / pose / depth feature
        ↓
Tracklet Builder
        ↓
Memory Action Label Generator
        ↓
Dataset QA
        ↓
训练 selector：
    LightGBM / XGBoost / MLP / tiny temporal model
        ↓
TPT-Bench + 自采机器狗数据验证
```

---

## 2. 技术边界

### 2.1 本阶段做什么

1. 在 Isaac Sim 中构造机器人第一视角的目标跟随高风险事件。
2. 自动输出目标人和干扰人的身份标签、bbox、深度、可见比例、遮挡比例。
3. 生成 selector 训练所需的 candidate tracklet 样本。
4. 生成 memory action 标签：
   - positive
   - negative
   - shadow
   - reject
   - allow_relock
   - reject_relock
   - uncertain
   - keep / evict
5. 支持 replay evaluation 和 capacity ablation。

### 2.2 本阶段不做什么

1. 不训练 detector / tracker 主干网络。
2. 不训练 ReID backbone。
3. 不训练机器人控制器。
4. 不做 active search / waypoint generation。
5. 不把仿真结果直接当作最终 ICRA 真机结论。
6. 不用 Isaac Sim 替代真实机器狗验证。

---

## 3. 环境与版本建议

### 3.1 推荐硬件

| 项目 | 推荐配置 |
|---|---|
| OS | Ubuntu 22.04 优先；已有 Ubuntu 20.04 也可尝试 |
| GPU | RTX 4090 / A6000 / A100 节点均可；优先使用 4090 工作站跑 Isaac Sim |
| CPU | 16 核以上 |
| 内存 | 64 GB 起步，128 GB 更稳 |
| 存储 | NVMe SSD，至少 2 TB |
| 数据盘 | 建议单独挂载 `/data/isaac_tracking_sdg` |

### 3.2 Isaac Sim 版本建议

你的历史环境中已经使用过 Isaac Sim 4.5.0，因此第一版建议：

```text
优先方案：Isaac Sim 4.5.0
原因：你已有经验，API 和环境风险较低。
```

如果是新机器新装，也可以评估：

```text
Isaac Sim 5.1 / 6.0
优点：Replicator / IRA / action event data generation 相关文档和功能更完整。
风险：API 与 4.5 可能有差异，脚本需要版本适配。
```

### 3.3 Python 环境建议

不要在系统 Python 里直接混装。建议：

```bash
# 项目目录
mkdir -p /data/isaac_tracking_sdg
cd /data/isaac_tracking_sdg

# 存放脚本
mkdir -p scripts configs assets outputs logs tools datasets
```

Isaac Sim 内部脚本建议通过官方 `python.sh` 启动，避免 Python ABI 冲突：

```bash
/path/to/isaac-sim/python.sh scripts/run_episode_generator.py --config configs/episode_v1.yaml
```

---

## 4. 数据集总体设计

### 4.1 数据集名称建议

```text
SimRelock-Identity-v1
```

中文说明：

```text
面向机器人目标人安全重锁定的仿真身份记忆数据集
```

### 4.2 数据集拆分

| Split | 占比 | 用途 |
|---|---:|---|
| train_sim | 70% | selector 训练 |
| val_sim | 10% | 仿真验证 |
| test_sim | 20% | 仿真 holdout |
| real_calib | 真实小数据 | sim-to-real 校准 |
| real_holdout | 真实机器狗数据 | 最终论文验证 |

### 4.3 第一版数据规模目标

| 阶段 | Episode 数 | 每段长度 | 预计帧数 | 目标 |
|---|---:|---:|---:|---|
| MVP | 100 | 20~40s | 60k~120k | 跑通流程 |
| V1 | 500 | 20~60s | 300k~900k | 训练初版 selector |
| V2 | 2000 | 20~60s | 1.2M~3.6M | 做消融和泛化 |
| V3 | 5000+ | 20~80s | 3M~12M | 论文级增强数据 |

按 30 FPS 采集会很大，建议第一版直接保存 10~15 FPS 的训练帧，同时保留原始仿真 metadata。

---

## 5. 场景设计

### 5.1 必做场景类型

| 场景 | 目的 | 推荐数量 |
|---|---|---:|
| 室内走廊 | 遮挡、迎面交叉、转角消失 | 5~10 |
| 办公区 / 大厅 | 多人干扰、局部遮挡 | 5~10 |
| 园区道路 | 户外光照、远距离跟随 | 5~10 |
| 广场 / 开放区域 | 多人相似干扰、目标重现 | 5~10 |
| 商店 / 展厅 | 背景复杂、物体遮挡 | 3~5 |
| 拐角 / 门口 | lost → reappear → relock | 5~10 |

### 5.2 场景资产要求

每个场景需要包含：

```text
可行走区域 NavMesh
静态遮挡物：柱子、墙角、桌子、货架、树、车辆
可变光照：室内灯、窗户、太阳方向
可变背景纹理：地面、墙面、广告牌、玻璃
```

### 5.3 场景随机化参数

```yaml
scene_randomization:
  lighting:
    sun_angle: random
    intensity: [0.5, 2.0]
    color_temperature: [3500, 7500]
  materials:
    floor_texture: random
    wall_texture: random
    background_objects: random_subset
  camera:
    height: [0.45, 0.75]
    pitch_deg: [-12, 8]
    yaw_noise_deg: [-5, 5]
    motion_jitter: true
  weather_outdoor:
    brightness: [0.5, 1.5]
    haze: optional
```

---

## 6. 人物与身份设计

### 6.1 角色定义

| 角色 | 说明 |
|---|---|
| target | 初始被指定并需要持续跟随的人 |
| distractor | 普通干扰人 |
| hard_negative | 与 target 外观相似、容易被 ReID 误认为 target 的干扰人 |
| occluder | 只负责遮挡的路人 |
| group | 多人群体，制造 crowded 场景 |

### 6.2 身份 ID 规则

每个 episode 中至少包含：

```text
target_id = person_000
distractor_ids = person_001 ... person_N
hard_negative_ids = hardneg_001 ... hardneg_K
```

每一帧输出：

```json
{
  "frame_id": 128,
  "visible_persons": [
    {
      "person_id": "person_000",
      "role": "target",
      "bbox_2d_tight": [x1, y1, x2, y2],
      "bbox_2d_loose": [x1, y1, x2, y2],
      "visibility": 0.72,
      "occlusion_ratio": 0.28,
      "depth_median": 3.14,
      "is_target": true
    }
  ]
}
```

### 6.3 Hard Negative 设计

Hard negative 是这个数据集最重要的部分。

建议每个 episode 至少配置：

```text
1 个 target
2~5 个 ordinary distractor
1~3 个 hard negative
```

Hard negative 的外观随机化应覆盖：

```text
同色上衣
相似裤子
相似身高
相似背包
相似朝向
相似行走速度
遮挡后从相近位置出现
```

### 6.4 不要过度追求合成人脸真实度

第一版目标不是训练 face recognition，也不是训练 ReID backbone，所以不需要把人脸做到非常真实。关键是让 selector 学到：

```text
当 appearance / ReID 高分但多证据冲突时，不要轻易 relock 或写入 positive memory。
```

---

## 7. 事件脚本设计

### 7.1 核心事件 taxonomy

| 事件类型 | 名称 | 训练价值 |
|---|---|---|
| E01 | clean_follow | 正常正样本更新 |
| E02 | short_occlusion | 短遮挡后恢复 |
| E03 | long_occlusion | 长遮挡后恢复 |
| E04 | target_exit_reenter | 目标出画后重现 |
| E05 | crossing_with_distractor | 目标与干扰人交叉 |
| E06 | hard_negative_reappear | 相似干扰人先于目标出现 |
| E07 | same_clothes_group | 多个同色人同时出现 |
| E08 | turn_corner_lost | 拐角丢失和重现 |
| E09 | back_view_only | 目标背身、脸不可见 |
| E10 | lighting_change | 光照突变 |
| E11 | partial_body_close_range | 近距离只看到局部身体 |
| E12 | false_detection_noise | 错检 / 低质量 bbox |

### 7.2 每类事件目标数量

第一阶段建议：

| 事件 | MVP | V1 | V2 |
|---|---:|---:|---:|
| clean_follow | 20 | 100 | 300 |
| short_occlusion | 20 | 100 | 300 |
| long_occlusion | 20 | 80 | 250 |
| target_exit_reenter | 20 | 80 | 250 |
| crossing_with_distractor | 30 | 150 | 500 |
| hard_negative_reappear | 30 | 150 | 500 |
| same_clothes_group | 20 | 100 | 300 |
| turn_corner_lost | 20 | 100 | 300 |
| back_view_only | 20 | 100 | 300 |
| lighting_change | 10 | 50 | 150 |
| partial_body_close_range | 10 | 50 | 150 |
| false_detection_noise | 10 | 50 | 150 |

### 7.3 Episode 状态机

每个 episode 建议按照以下结构生成：

```text
Phase 0: init
  target 清晰可见，系统可初始化 positive memory

Phase 1: stable follow
  target 正常行走，采集可靠 positive 样本

Phase 2: risk event
  遮挡 / 交叉 / 出画 / hard negative 出现

Phase 3: ambiguous phase
  出现多个候选，ReID / motion / depth 证据冲突

Phase 4: relock decision
  target 或 hard negative 出现，测试 selector 是否 allow/reject

Phase 5: recovery or failure
  用未来帧确认 candidate_action 是否正确
```

---

## 8. 传感器配置

### 8.1 第一版必备传感器

| 传感器 | 输出 | 用途 |
|---|---|---|
| RGB Camera | RGB 图像 | detector / ReID / face / pose |
| Depth Camera | depth map | depth-scale consistency |
| Camera Params | intrinsics / extrinsics | 3D 投影和对齐 |
| Instance Segmentation | instance id mask | 自动身份标签 |
| 2D BBox Tight | 可见区域 bbox | 对齐 detector 输出 |
| 2D BBox Loose | 包含遮挡估计的 bbox | occlusion / amodal proxy |
| 3D BBox | 人物 3D 位置 | 轨迹和 depth consistency |

### 8.2 可选传感器

| 传感器 | 何时加入 |
|---|---|
| RTX LiDAR | 如果希望更贴近 Unitree + Mid360 |
| IMU / odom | 如果要模拟 robot-egocentric motion |
| Skeleton / joints | 如果 IRA / 人物资产支持稳定输出 |
| Semantic Segmentation | 用于人和背景遮挡分析 |

### 8.3 相机参数建议

为了贴近你真实系统中的 D435i / 机器狗第一视角：

```yaml
camera:
  resolution:
    width: 848
    height: 480
  fps: 15
  height_m: 0.55
  pitch_deg: -5
  horizontal_fov_deg: 70
  depth_enabled: true
  max_depth_m: 10.0
```

如果想贴近检测模型训练输入，可以额外导出：

```yaml
export_resolution:
  width: 1280
  height: 720
  fps: 15
```

### 8.4 采样频率建议

```text
原始仿真内部：30 FPS
训练导出：10~15 FPS
事件边界附近：可提升到 30 FPS
```

重点是 tracklet-level decision，不需要所有 episode 全量 30 FPS。

---

## 9. 自动标注设计

### 9.1 原始标注

每帧输出：

```text
rgb.png
depth.npy 或 depth.png
instance_segmentation.png
semantic_segmentation.png
bbox_2d_tight.json
bbox_2d_loose.json
bbox_3d.json
camera_params.json
scene_state.json
event_state.json
```

### 9.2 衍生标注

由原始标注自动生成：

```text
visibility_ratio
occlusion_ratio
target_in_view
target_lost_flag
target_reappeared_flag
candidate_is_target
candidate_is_hard_negative
candidate_distance_to_last_target
candidate_depth_gap_to_last_target
candidate_motion_consistency
```

### 9.3 occlusion_ratio 建议定义

如果同时有 loose bbox 和 tight bbox，可以用近似定义：

```text
occlusion_ratio = 1 - area(tight_bbox) / area(loose_bbox)
```

如果有 segmentation mask，可以进一步计算：

```text
visibility_ratio = visible_mask_area / full_body_expected_area
```

第一版不需要极其精确，但需要在所有数据中定义一致。

---

## 10. Tracklet 与 Memory-action 标签生成

### 10.1 为什么不能只用 Isaac Sim GT 直接训练

selector 训练时真正面对的是你的实际 pipeline 输出：

```text
YOLO detection
ByteTrack / BoT-SORT track id
ReID embedding
face / pose / depth evidence
```

所以必须先用你的 pipeline 跑一遍仿真 RGB，再把 pipeline 输出与 Isaac Sim GT 对齐。

### 10.2 离线处理流程

```text
RGB frames
  -> YOLO person detector
  -> ByteTrack / BoT-SORT
  -> candidate tracklets
  -> ReID embedding extraction
  -> face / pose / depth feature extraction
  -> match candidate bbox with GT instance
  -> generate candidate labels
  -> generate memory-action labels
```

### 10.3 Candidate 与 GT 匹配规则

```python
if IoU(candidate_bbox, target_gt_bbox) > 0.5:
    candidate_gt_identity = "target"
elif max_IoU(candidate_bbox, any_distractor_gt_bbox) > 0.5:
    candidate_gt_identity = matched_distractor_id
else:
    candidate_gt_identity = "unknown_or_false_detection"
```

对遮挡和远距离片段可以放宽：

```text
IoU 阈值：0.3~0.5
中心点距离阈值：bbox diagonal 的 0.5 倍以内
depth 差：小于 1m
```

### 10.4 Memory-action 标签规则 V1

#### candidate_action

| 条件 | 标签 |
|---|---|
| candidate 是 target，且连续 T 帧稳定 | positive |
| candidate 是 target，但处于刚重现 / 遮挡后不确定阶段 | shadow |
| candidate 是 hard negative 或 distractor，且与 target 相似 | negative |
| candidate 是 false detection 或质量太差 | reject |
| candidate 当前不确定，未来 N 帧证明是 target | shadow_then_positive |
| candidate 当前不确定，未来 N 帧证明是 distractor | shadow_then_negative |

#### relock_action

| 条件 | 标签 |
|---|---|
| target_lost 后 candidate 是 target，且未来持续正确 | allow |
| target_lost 后 candidate 是 distractor / hard negative | reject |
| 未来窗口仍无法确认 | uncertain |

#### eviction_action

| 条件 | 标签 |
|---|---|
| slot stale 且长期未匹配 | evict |
| slot 高质量、近期有效、与当前 target 一致 | keep |
| slot 与 hard negative 混淆严重 | evict_or_downgrade |
| positive slot 被证明污染 | evict_and_mark_corruption |

### 10.5 Future consistency 窗口

建议设置：

```yaml
future_window:
  short: 15 frames     # 约 1s，15 FPS
  medium: 45 frames    # 约 3s
  long: 75 frames      # 约 5s
```

如果候选在未来 3 秒内持续与 target GT 匹配，则可标为 positive / allow_relock；如果未来 3 秒证明是 distractor，则标为 negative / reject_relock。

---

## 11. 数据格式设计

### 11.1 目录结构

```text
SimRelock-Identity-v1/
  metadata/
    dataset_info.json
    label_schema.json
    split.json

  episodes/
    ep_000001/
      config.yaml
      scene.usd.optional
      rgb/
        000000.png
        000001.png
      depth/
        000000.npy
      instance/
        000000.png
      annotations/
        frame_labels.jsonl
        gt_persons.jsonl
        camera_params.jsonl
        event_state.jsonl
      pipeline_outputs/
        detections.jsonl
        tracks.jsonl
        reid_features.npy
        pose_features.jsonl
      memory_samples/
        candidate_samples.jsonl
        relock_samples.jsonl
        eviction_samples.jsonl
      preview/
        video_overlay.mp4
        timeline.png

  splits/
    train_sim.txt
    val_sim.txt
    test_sim.txt

  tools/
    build_tracklets.py
    generate_memory_labels.py
    qa_dataset.py
```

### 11.2 frame_labels.jsonl 示例

```json
{
  "episode_id": "ep_000001",
  "frame_id": 128,
  "timestamp": 8.533,
  "event_type": "crossing_with_distractor",
  "target_visible": true,
  "target_occlusion_ratio": 0.42,
  "target_bbox_2d_tight": [412, 146, 512, 392],
  "target_depth_median": 3.18,
  "camera_pose_world": [0.1, 0.2, 0.55, 0, 0, 0, 1],
  "persons": [
    {
      "person_id": "person_000",
      "role": "target",
      "bbox_2d_tight": [412, 146, 512, 392],
      "bbox_2d_loose": [390, 120, 535, 410],
      "visibility_ratio": 0.58,
      "occlusion_ratio": 0.42,
      "depth_median": 3.18
    },
    {
      "person_id": "hardneg_001",
      "role": "hard_negative",
      "bbox_2d_tight": [520, 150, 625, 395],
      "visibility_ratio": 0.91,
      "occlusion_ratio": 0.09,
      "depth_median": 3.05
    }
  ]
}
```

### 11.3 candidate_samples.jsonl 示例

```json
{
  "sample_id": "ep_000001_track_007_t0128",
  "episode_id": "ep_000001",
  "track_id": 7,
  "frame_start": 120,
  "frame_end": 150,
  "event_type": "crossing_with_distractor",
  "gt_identity": "hardneg_001",
  "gt_role": "hard_negative",
  "target_state": "lost_or_uncertain",
  "features": {
    "reid_sim_to_pos_max": 0.82,
    "reid_sim_to_neg_max": 0.77,
    "pos_neg_margin": 0.05,
    "tracklet_length": 31,
    "bbox_stability": 0.81,
    "motion_consistency": 0.42,
    "depth_scale_consistency": 0.35,
    "occlusion_score": 0.12,
    "time_since_target_lost": 1.4,
    "face_consistency": 0.0,
    "pose_visibility": 0.63
  },
  "labels": {
    "candidate_action": "negative",
    "relock_action": "reject",
    "eviction_label": "keep_negative",
    "is_wrong_relock_risk": true,
    "is_memory_corruption_risk": true
  }
}
```

---

## 12. Isaac Sim 实现模块拆分

### 12.1 configs/

```text
configs/
  dataset_v1.yaml
  scene_corridor.yaml
  scene_square.yaml
  sensor_d435i.yaml
  characters_v1.yaml
  event_crossing.yaml
  event_occlusion.yaml
  writer_v1.yaml
```

### 12.2 scripts/

```text
scripts/
  run_episode_generator.py
  spawn_scene.py
  spawn_characters.py
  assign_character_paths.py
  attach_robot_camera.py
  setup_sensors.py
  setup_replicator_writer.py
  randomize_domain.py
  export_metadata.py
```

### 12.3 tools/

```text
tools/
  run_yolo_bytetrack.py
  extract_reid_features.py
  build_tracklets.py
  match_tracklets_to_gt.py
  generate_memory_action_labels.py
  qa_episode.py
  make_preview_video.py
  split_dataset.py
```

---

## 13. Episode 生成脚本接口设计

命令示例：

```bash
/path/to/isaac-sim/python.sh scripts/run_episode_generator.py \
  --config configs/dataset_v1.yaml \
  --event crossing_with_distractor \
  --num_episodes 100 \
  --output /data/isaac_tracking_sdg/SimRelock-Identity-v1/episodes
```

配置示例：

```yaml
dataset:
  name: SimRelock-Identity-v1
  output_dir: /data/isaac_tracking_sdg/SimRelock-Identity-v1
  fps: 15
  episode_length_sec: [20, 60]
  seed: 42

scene:
  type: corridor
  usd_path: assets/scenes/corridor_01.usd
  navmesh: true

characters:
  num_targets: 1
  num_distractors: [2, 6]
  num_hard_negatives: [1, 3]
  clothing_similarity_to_target: [0.6, 0.95]
  animation_set:
    - walk
    - idle
    - turn
    - stop
    - cross_path

camera:
  mode: robot_first_person
  resolution: [848, 480]
  fps: 15
  height_m: [0.45, 0.75]
  pitch_deg: [-12, 8]
  jitter:
    translation_std: 0.015
    rotation_std_deg: 0.8

events:
  type: crossing_with_distractor
  target_lost_duration_sec: [0.5, 3.0]
  crossing_distance_m: [0.2, 1.0]
  hard_negative_appear_delay_sec: [0.0, 2.0]

writer:
  rgb: true
  depth: true
  bbox_2d_tight: true
  bbox_2d_loose: true
  bbox_3d: true
  instance_segmentation: true
  semantic_segmentation: true
  camera_params: true
  custom_event_metadata: true
```

---

## 14. Domain Randomization 策略

### 14.1 视觉随机化

```text
人物衣服颜色 / 材质
背包 / 帽子 / 外套
光照强度 / 色温 / 方向
相机曝光 / 噪声 / 模糊
背景纹理
静态遮挡物位置
行人数量
行人速度
机器人相机抖动
```

### 14.2 身份混淆随机化

这是你的任务最关键的随机化：

```text
target 与 hard negative 的衣服颜色相似度
target 与 hard negative 的身高相似度
target 与 hard negative 的运动方向相似度
hard negative 出现时间
hard negative 出现位置
target lost 后 hard negative 是否先出现
hard negative 是否与 target 交叉
```

### 14.3 不建议随机化过猛

过猛随机化会导致数据不真实。建议分三个等级：

| 等级 | 用途 |
|---|---|
| DR-Lite | 最贴近真实机器狗数据，用于最终 selector 微调 |
| DR-Medium | 训练主力，提升泛化 |
| DR-Heavy | 压力测试，不作为主训练集 |

---

## 15. Quality Assurance

### 15.1 每个 episode 自动检查

必须自动检查：

```text
target 是否在 Phase 0 可见
target 是否至少 lost 一次
hard negative 是否进入画面
是否真的发生 crossing / occlusion / reappear
bbox 是否为空
depth 是否有效
instance id 是否连续
camera_params 是否完整
帧数是否满足要求
```

### 15.2 质量指标

```text
target_visible_ratio
target_lost_duration
num_hard_negatives_visible
max_occlusion_ratio
min_pos_neg_distance
identity_ambiguity_score
bbox_valid_ratio
depth_valid_ratio
event_success_flag
```

### 15.3 过滤规则

丢弃以下 episode：

```text
target 从未清晰出现
hard negative 没有进入画面
遮挡事件没有发生
相机完全看不到目标
depth 大面积无效
人物穿模严重
轨迹不自然到影响训练
```

---

## 16. Selector 训练流程

### 16.1 第一版模型

优先级：

```text
P0: LightGBM / XGBoost
P1: MLP
P2: tiny temporal transformer
```

### 16.2 输入特征

```text
reid_sim_to_positive_slots
reid_sim_to_negative_slots
positive_negative_margin
tracklet_length
bbox_stability
motion_consistency
face_consistency
pose_visibility
depth_scale_consistency
occlusion_score
time_since_target_lost
memory_slot_age
memory_slot_quality
memory_capacity_status
event_type
```

### 16.3 输出任务

```text
Task A: candidate_action classification
  positive / negative / shadow / reject

Task B: relock_action classification
  allow / reject / uncertain

Task C: eviction ranking
  keep / evict 或 slot score
```

### 16.4 Loss

```text
candidate_action: cross entropy
relock_action: cross entropy / focal loss
eviction: binary CE 或 pairwise ranking loss
```

### 16.5 类别不均衡处理

真实和仿真里 clean positive 会很多，但 high-risk negative / wrong relock 更关键。建议：

```text
过采样 hard_negative_reappear / crossing / occlusion
对 wrong_relock_risk 样本加权
每个 batch 固定包含一定比例 ambiguous / negative 样本
```

---

## 17. 与真实数据和 TPT-Bench 的融合

### 17.1 推荐三源数据

```text
Isaac Sim:
  造高风险事件，自动标注，覆盖长尾。

TPT-Bench:
  公开 robot-egocentric replay benchmark，用于预训练和公开对比。

自采机器狗数据:
  真实域校准、最终 holdout test、论文说服力核心。
```

### 17.2 训练比例建议

第一版：

```text
Isaac Sim: 50%
TPT-Bench: 30%
自采机器狗: 20%
```

后期：

```text
Isaac Sim: 30%
TPT-Bench: 30%
自采机器狗: 40%
```

最终测试：

```text
自采机器狗 holdout: 主结果
TPT-Bench: 公开辅助结果
Isaac Sim test: 消融和压力测试
```

---

## 18. 评估指标

### 18.1 Selector-level

```text
candidate_action accuracy / F1
hard_negative reject recall
shadow promotion accuracy
relock_action accuracy
false allow rate
false reject rate
eviction mistake rate
```

### 18.2 Memory-level

```text
Memory Corruption Rate
False Positive Memory Update Rate
Negative Memory Pollution Rate
Slot Purity
Stale Memory Error Rate
Bounded Memory Robustness
```

### 18.3 Tracking / Robot-following level

```text
Wrong Re-lock Rate
Relock Accuracy
Wrong-person Following Time
Do-not-follow Accuracy
Recovery Time
Long-Occlusion Recovery Rate
Latency / FPS
```

---

## 19. Milestone 计划

### M0：环境验证，1 周

目标：

```text
跑通 Isaac Sim + Replicator
导出 RGB / Depth / bbox / instance / camera_params
```

交付：

```text
scripts/minimal_capture.py
outputs/demo_episode_000/
preview_video.mp4
```

通过标准：

```text
能生成 1 个 target + 2 个 distractor 的 10 秒视频
每帧有 bbox 和 instance id
```

---

### M1：单场景单事件，1~2 周

目标：

```text
走廊场景中实现 crossing_with_distractor
```

交付：

```text
configs/event_crossing.yaml
scripts/run_episode_generator.py
100 个 crossing episodes
```

通过标准：

```text
至少 80% episode 发生有效交叉
hard negative 至少 1 次进入 target 附近区域
```

---

### M2：多事件 taxonomy，2~4 周

目标：

```text
实现 E01~E12 主要事件
```

交付：

```text
high_risk_scenario_list.md
1000 个 synthetic episodes
qa_report.csv
```

通过标准：

```text
每类事件至少 50 个有效 episode
自动 QA 通过率 > 80%
```

---

### M3：pipeline 对齐，2 周

目标：

```text
用真实 pipeline 跑仿真 RGB，生成 candidate tracklets
```

交付：

```text
tools/run_yolo_bytetrack.py
tools/build_tracklets.py
tools/match_tracklets_to_gt.py
```

通过标准：

```text
candidate tracklet 与 GT identity 可自动对齐
输出 candidate_samples.jsonl
```

---

### M4：memory-action label 生成，2 周

目标：

```text
生成 positive / negative / shadow / reject / relock 标签
```

交付：

```text
tools/generate_memory_action_labels.py
memory_action_label_protocol.md
candidate_samples.jsonl
relock_samples.jsonl
```

通过标准：

```text
抽样 200 个样本人工检查，标签正确率 > 90%
```

---

### M5：训练初版 selector，1~2 周

目标：

```text
训练 LightGBM / MLP selector
```

交付：

```text
train_selector.py
eval_selector.py
selector_lgbm.pkl
selector_mlp.onnx
```

通过标准：

```text
hard negative reject recall > baseline threshold gate
false allow rate 明显下降
```

---

### M6：仿真 replay + capacity ablation，2 周

目标：

```text
证明 bounded memory policy 有价值
```

交付：

```text
capacity_ablation.csv
memory_metrics.csv
failure_cases/
```

通过标准：

```text
相比 positive-only / threshold gate：
Wrong Re-lock Rate 下降
Memory Corruption Rate 下降
Wrong-person Following Time 下降
```

---

### M7：真实数据校准，2~4 周

目标：

```text
用自采机器狗 high-risk clips 做校准和微调
```

交付：

```text
real_calib_dataset/
finetuned_selector.onnx
real_validation_report.md
```

通过标准：

```text
selector 在真实视频中的 false allow rate 不高于仿真测试
不明显增加 recovery time
```

---

### M8：真机验证，4 周

目标：

```text
固定底层控制，只替换 memory policy
```

对比：

```text
baseline
positive-only
threshold gate
ours rule
ours learned
```

交付：

```text
robot_demo_video.mp4
real_robot_eval_table.csv
latency_report.md
failure_case_analysis.md
```

通过标准：

```text
Wrong Re-lock Rate 明显下降
Memory Corruption Rate 明显下降
Wrong-person Following Time 明显下降
Jetson 端 selector 延迟可接受
```

---

## 20. 最小可执行任务清单

### 第 1 周必须完成

```text
[ ] 确定 Isaac Sim 版本
[ ] 跑通一个空场景 + 相机
[ ] 导出 RGB / Depth
[ ] 添加 1 个 target human
[ ] 添加 2 个 distractor humans
[ ] 导出 bbox_2d_tight / instance id
[ ] 生成 10 秒 preview video
```

### 第 2 周必须完成

```text
[ ] 实现 crossing event
[ ] 实现 short occlusion event
[ ] 实现 target exit/reenter event
[ ] 输出 event_state.jsonl
[ ] 输出 frame_labels.jsonl
[ ] 自动 QA 检查 target visibility
```

### 第 3~4 周必须完成

```text
[ ] 批量生成 100 个 MVP episodes
[ ] 跑 YOLO + ByteTrack
[ ] 匹配 tracklet 与 GT identity
[ ] 生成 candidate_samples.jsonl
[ ] 人工检查 100 条样本
```

### 第 5~6 周必须完成

```text
[ ] 生成 memory-action label
[ ] 训练 LightGBM selector
[ ] 和 threshold gate 对比
[ ] 输出第一版 ablation 表
```

---

## 21. 风险与应对

### 风险 1：人物资产不够真实，ReID 分布和真实差距大

应对：

```text
不要让 selector 直接依赖原图；
用 ReID margin、tracklet stability、depth consistency、occlusion、future consistency 等结构化特征；
最终必须用真实机器狗数据微调。
```

### 风险 2：仿真事件太规则，selector 学到脚本规律

应对：

```text
随机化出现时间、位置、速度、人数、遮挡物、光照；
同一事件至少 3 种路径模板；
训练和测试使用不同场景资产。
```

### 风险 3：标签规则太 heuristic

应对：

```text
V1 用规则生成伪标签；
V2 对高风险样本人工抽查；
V3 用真实数据进行校准；
论文中明确 label 由 GT identity + future consistency 生成，而不是人为主观规则。
```

### 风险 4：Isaac Sim 工程成本过高

应对：

```text
第一版不用完整机器狗动力学；
用 scripted camera rig 模拟机器狗第一视角；
等数据闭环跑通后，再替换为 robot-mounted camera。
```

### 风险 5：真机结果没有明显提升

应对：

```text
不要只看 IDF1 / MOTA；
主打 wrong relock rate、memory corruption rate、wrong-person following time；
选择 high-risk 场景做真实验证。
```

---

## 22. 推荐优先级

### P0：必须做

```text
Isaac Sim RGB-D + bbox + instance id 导出
高风险事件脚本
candidate tracklet 对齐 GT identity
memory-action label generator
LightGBM / MLP selector
仿真 replay + capacity ablation
真实机器狗 holdout 验证
```

### P1：建议做

```text
domain randomization 分级
hard negative 外观相似度控制
pose / visible joints 输出
depth-scale consistency
preview video 自动生成
标签 QA 工具
```

### P2：后续增强

```text
RTX LiDAR
完整 Go2/ANYmal 机器人运动
ROS2 bridge 实时 replay
复杂人群仿真
更真实的人体服装和动画资产
tiny temporal transformer selector
```

---

## 23. 论文实验对应关系

| 论文问题 | Isaac Sim 数据如何支持 |
|---|---|
| selector 是否比 threshold gate 更稳 | crossing / hard negative / relock 事件 |
| bounded memory 是否比 unlimited memory 更好 | capacity ablation |
| shadow memory 是否有价值 | target lost 后 reappear 事件 |
| negative memory 是否有价值 | same-clothes / hard negative 事件 |
| eviction 是否有价值 | 长 episode + 多干扰人 |
| sim 是否能迁移到 real | TPT-Bench + 自采机器狗验证 |

---

## 24. 最终交付物清单

```text
docs/
  roadmap.md
  memory_action_label_protocol.md
  high_risk_scenario_list.md
  dataset_card.md

configs/
  dataset_v1.yaml
  sensor_d435i.yaml
  event_*.yaml

scripts/
  run_episode_generator.py
  setup_sensors.py
  spawn_characters.py
  setup_replicator_writer.py

tools/
  run_yolo_bytetrack.py
  extract_reid_features.py
  match_tracklets_to_gt.py
  generate_memory_action_labels.py
  qa_dataset.py
  train_selector.py
  eval_selector.py

datasets/
  SimRelock-Identity-v1/
    episodes/
    splits/
    metadata/

models/
  selector_lgbm.pkl
  selector_mlp.onnx

reports/
  qa_report.csv
  capacity_ablation.csv
  sim_eval_report.md
  real_eval_report.md
  failure_case_analysis.md
```

---

## 25. 最终建议

第一版不要贪大，不要一上来做完整 Go2 仿真和闭环控制。最小闭环应该是：

```text
Isaac Sim scripted camera + animated humans
    -> synthetic RGB-D + GT identity
    -> 跑你现有 YOLO/ByteTrack/ReID pipeline
    -> 生成 candidate tracklet
    -> 用 GT + future consistency 生成 memory-action label
    -> 训练 LightGBM / MLP selector
    -> 在 TPT-Bench 和真实机器狗数据上验证
```

如果这个闭环跑通，你的 Isaac Sim 数据就不是“看起来很酷的仿真”，而是真正服务于论文核心问题：

```text
在相似干扰和目标丢失场景下，学习一个有限容量视觉身份记忆动作策略，降低 wrong re-lock、memory corruption 和持续误跟。
```

---

## 参考资料

1. NVIDIA Isaac Sim Replicator Overview  
   https://docs.isaacsim.omniverse.nvidia.com/4.2.0/replicator_tutorials/tutorial_replicator_getting_started.html

2. Isaac Sim Replicator Writers  
   https://docs.isaacsim.omniverse.nvidia.com/5.1.0/py/source/extensions/isaacsim.replicator.writers/docs/index.html

3. Isaac Sim Replicator Domain Randomization  
   https://docs.isaacsim.omniverse.nvidia.com/4.5.0/py/source/extensions/isaacsim.replicator.domain_randomization/docs/index.html

4. NVIDIA Physical AI: Domain Randomization with Replicator  
   https://docs.nvidia.com/learning/physical-ai/getting-started-with-isaac-sim/latest/synthetic-data-generation-for-perception-model-training-in-isaac-sim/03-domain-randomization-with-replicator.html

5. Isaac Sim Replicator.Agent / Actor Simulation and Synthetic Data Generation  
   https://docs.isaacsim.omniverse.nvidia.com/6.0.0/action_and_event_data_generation/tutorial_replicator_agent.html

6. Isaac Sim Replicator.Agent Customization  
   https://docs.isaacsim.omniverse.nvidia.com/5.0.0/action_and_event_data_generation/ext_replicator-agent/customization.html

7. Isaac Sim Writer Control / TaoWriter for people annotations  
   https://docs.isaacsim.omniverse.nvidia.com/4.2.0/replicator_tutorials/ext_replicator-agent/writer_control.html

8. Isaac Sim ROS / ROS2 Bridge  
   https://docs.isaacsim.omniverse.nvidia.com/4.2.0/features/external_communication/ext_omni_isaac_ros_bridge.html

9. Isaac Sim ROS2 Camera Publishing  
   https://docs.isaacsim.omniverse.nvidia.com/5.0.0/ros2_tutorials/tutorial_ros2_camera_publishing.html

10. Isaac Sim RTX LiDAR Sensors  
   https://docs.isaacsim.omniverse.nvidia.com/4.5.0/ros2_tutorials/tutorial_ros2_rtx_lidar.html
