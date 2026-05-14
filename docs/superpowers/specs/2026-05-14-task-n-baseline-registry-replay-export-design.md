# Task N Baseline Registry, Replay Export, And README Design

## Goal

Turn the currently accepted one-off Isaac Sim episodes into a small, explicit baseline catalog that can be reused for replay analysis, QA checks, and later selector-data generation.

Task N is not another scene-generation task. It is a data-management and reproducibility slice:

```text
accepted episodes
  -> registry file
  -> QA/export summary
  -> README usage paths
```

The immediate value is that future work can answer, without rereading long memory logs:

```text
which episodes are accepted?
where is each preview?
what event windows and metadata states are expected?
which QA metrics prove the labels are valid?
how do I run live tracking versus offline replay/recording analysis?
```

## Scope

In scope:

- Create a machine-readable accepted-baseline registry.
- Register the current accepted baseline episodes by path, scenario type, event windows, preview path, QA status, and manual-review status.
- Add a lightweight export/report script that reads the registry and emits a summary table plus optional JSON.
- Rewrite `README.md` in Chinese with two main sections:
  - 正式启动: Isaac/ROS/live pipeline path using `/home/cmit/cgz/face_yolo_gesture_reid/rostopic_image_sub/tracking_pipeline_node.py`.
  - Replay 分析、录制: generated episode replay, QA, preview, and metadata inspection.
- Keep all labels evidence-backed. Do not add new scenario labels or frame states during Task N.

Out of scope:

- Generating new Isaac episodes.
- Running the face-yolo live tracker end-to-end from this repo.
- Training selector models.
- Adding ID-switch scoring from downstream tracker output.
- Moving or deleting existing dataset directories.

## Recommended Approach

Use a simple repo-native registry file plus a small Python report command.

Preferred approach:

```text
configs/accepted_baselines.yaml or configs_l2c/accepted_baselines.yaml
scripts/export_baseline_summary.py
README.md
```

Trade-off:

- This is simple, auditable, and enough for current scale.
- It avoids a database or complex dataset manifest format before the accepted baseline set stabilizes.
- The downside is that registry entries are manually curated, but that is acceptable because manual video review is part of acceptance.

Alternative A: derive accepted baselines automatically from `2026-05-12-memory.md`.

- Advantage: less duplicate entry.
- Rejected because memory is human narrative, not a stable machine interface.

Alternative B: create a full dataset manifest package now.

- Advantage: closer to future training dataset needs.
- Rejected for Task N because selector sample generation is not yet implemented; premature schema design would likely churn.

## Registry Design

The registry should be a YAML list under a top-level `baselines` key.

Each entry should include:

```yaml
id: task_m_relock_risk_003
task: M
status: accepted
manual_review: accepted
scenario_type: relock_risk
episode_dir: datasets/task_m_relock_risk_003/episodes/relock_risk_003
preview_path: datasets/task_m_relock_risk_003/episodes/relock_risk_003/preview/overlay.mp4
config_path: configs_l2c/task_m_relock_risk_003.yaml
events:
  - type: identity_interference
    frame_range: [40, 160]
  - type: out_of_view
    frame_range: [207, 295]
first_reappearing_frame: 296
expected_qa:
  qa_pass: true
  target_lost_frame_count: 89
  target_reappeared_after_loss: true
notes: first accepted re-lock-risk baseline
```

Required fields:

```text
id
status
scenario_type
episode_dir
preview_path
events
manual_review
```

Optional fields:

```text
config_path
first_reappearing_frame
expected_qa
notes
```

Initial registry entries should include the strongest accepted baselines only, not every failed candidate:

```text
Task H accepted out_of_view quality baseline
Task K accepted physical/static obstacle baseline if still considered accepted
Task L1 accepted dynamic multi-person crossing baseline
Task L2-B accepted parallel dynamic occlusion baseline
Task L2-C accepted identity-interference baseline
Task M accepted re-lock-risk baseline
```

Failed candidates remain documented in memory and plans, not in the accepted registry.

## Export Script Design

Create a small command:

```bash
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py \
  --registry configs_l2c/accepted_baselines.yaml \
  --output-json reports/accepted_baselines_summary.json
```

Behavior:

- Load registry YAML.
- For each baseline, read `metadata.json` and/or run existing QA logic if available.
- Check that the episode directory and preview path exist.
- Report configured event windows and key QA metrics.
- Emit a human-readable text table to stdout.
- Optionally write JSON for downstream scripts.

The script should fail non-zero when:

```text
registry is invalid
required fields are missing
episode_dir does not exist
preview_path does not exist
QA fails for an entry marked accepted
```

The script should not mutate episodes.

## README Design

Rewrite `README.md` in Chinese around two workflows.

### Part 1: 正式启动

Purpose:

```text
用于真实/在线图像流进入 tracking pipeline 的正式启动说明。
```

Must mention:

```text
/home/cmit/cgz/face_yolo_gesture_reid/rostopic_image_sub/tracking_pipeline_node.py
```

The README should clearly say that this file belongs to the downstream tracking project, not this synthetic-data repo. This repo provides synthetic episodes and metadata; formal online tracking startup depends on the face-yolo/ROS pipeline.

The section should include:

- Environment assumptions.
- Where this repo fits in the pipeline.
- The expected role of `tracking_pipeline_node.py`.
- A placeholder-safe command template only if exact ROS launch arguments are not known from this repo.
- A warning not to confuse Isaac generation with live tracker startup.

### Part 2: Replay 分析、录制

Purpose:

```text
用于复盘 Isaac 生成数据、检查 overlay 视频、跑 QA、导出 summary、为后续 selector 样本生成做准备。
```

The section should include:

- How to inspect accepted previews.
- How to run episode QA.
- How to export the accepted-baseline summary.
- Where RGB, labels, `frame_labels.jsonl`, `camera_params`, `metadata.json`, and `preview/overlay.mp4` live.
- How to regenerate metadata from existing raw episode data with `--convert-existing` when needed.
- How to launch a new scenario set only after checking no Isaac process is still running.

## Data Flow

```text
accepted episode directories
  + accepted_baselines.yaml
  + existing QA functions
        ↓
export_baseline_summary.py
        ↓
stdout table
reports/accepted_baselines_summary.json
        ↓
README replay instructions
future selector-data exporter
```

## Testing And Validation

Task N should include tests for:

- Registry schema validation.
- Missing required fields.
- Missing episode path / missing preview path failure.
- Export summary for a tiny synthetic fixture.

Manual verification should include:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
PYTHONPATH=/data/cgz/tracking_sdg python scripts/export_baseline_summary.py --registry <registry>
```

README verification is manual:

```text
Chinese structure has exactly two top-level usage sections:
  正式启动
  Replay 分析、录制
```

## Acceptance

Task N is accepted when:

```text
accepted_baselines.yaml exists and includes current accepted baselines
export_baseline_summary.py runs successfully on the registry
summary JSON is written under reports/
README.md is Chinese and split into formal-startup and replay-analysis/recording workflows
tests pass
memory is updated with Task N result
```

## Self-Review

Placeholder scan:

```text
No TODO/TBD placeholders remain. Exact ROS launch arguments are intentionally not invented because this repo does not own the downstream face-yolo launch system.
```

Scope check:

```text
This is one coherent implementation slice: registry, export, README, tests, documentation. It does not generate new data or train models.
```

Ambiguity check:

```text
The registry is the source of truth for accepted synthetic baselines. Memory remains historical narrative. README explains usage, not acceptance state.
```
