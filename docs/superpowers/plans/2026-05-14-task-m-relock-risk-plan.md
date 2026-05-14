# Task M Re-Lock Risk Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate and validate one short two-person re-lock-risk episode that combines `identity_interference` with a later target interruption and reappearance.

**Architecture:** Reuse the existing v2 event schema and QA instead of adding a new frame-level `relock_risk` state. Represent the sequence with calibrated `identity_interference` and `out_of_view` windows, then verify that the target reappears and the confuser remains relevant around the interruption.

**Tech Stack:** Python 3.10, Isaac Sim 4.5 Workstation, Workstation IRA People commands, YAML scenario configs, existing v2 metadata/QA, preview overlay generation.

---

## Files

Create:

- `configs_l2c/task_m_relock_risk_001.yaml`: first relock-risk candidate based on L2-C geometry plus an L-turn.
- `configs_l2c/task_m_relock_risk_002.yaml`: second candidate if 001 does not produce both identity interference and target absence.
- `configs_l2c/task_m_relock_risk_003.yaml`: accepted candidate based on the Task H-style out-of-view route plus early parallel identity interference.
- `docs/superpowers/plans/2026-05-14-task-m-relock-risk-plan.md`: this execution plan.

Modify:

- `2026-05-12-memory.md`: record accepted/rejected candidates, calibrated windows, QA, metadata spot checks, and manual review status.

No production Python change is planned for the first Task M slice. Existing support for `identity_interference`, `out_of_view`, `reappearing`, and intended-event QA is sufficient. If generation shows a real QA gap, stop and create a focused TDD patch instead of weakening labels.

## Acceptance

Task M is accepted only when one episode has:

```text
qa_pass: true
scenario_type: relock_risk
target_visible_ratio < 1.0
target_lost_frame_count > 0
target_reappeared_after_loss: true
intended_identity_interference_success: true
intended_lost_event_success: true
intended_partial_occlusion_success: null
partial_occlusion_area_ratio: null
metadata spot checks show:
  identity window uses target_event_state=visible and target_bbox_policy=required
  target/confuser identity_role is tracked_target / identity_confuser
  lost window uses target_event_state=out_of_view and target_bbox_policy=absent_expected
  first visible frame after loss uses target_event_state=reappearing
manual video review confirms plausible re-lock ambiguity
```

## Preflight Commands

Use these commands before each Isaac launch:

```bash
cd /data/cgz/tracking_sdg
ps -eo pid,etime,cmd | grep -E "scripts/run_workstation_ira_episode.py|scripts/sdg_scheduler_profiled.py|isaacsim/kit/python/bin/python3" | grep -v grep || true
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader || true
```

Expected:

```text
no running Isaac/Kit process
no active compute app on the target GPU
```

## Task 1: Create Candidate 001 Config

**Files:**
- Create: `configs_l2c/task_m_relock_risk_001.yaml`

- [ ] **Step 1: Write candidate 001 config**

Create:

```yaml
scenario_set_id: task_m_relock_risk_001
output_root: /data/cgz/tracking_sdg/datasets/task_m_relock_risk_001
work_root: /data/cgz/tracking_sdg/tmp/task_m_relock_risk_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 420
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.8
  camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 90
  follow_lag_ramp_frames: 120
  stationary_lock_frames: 45
  stationary_movement_epsilon: 0.01
  max_forward_turn_degrees_per_frame: 1.5

episodes:
  - episode_id: relock_risk_001
    scenario_type: relock_risk
    route_template: two_person_cross
    target_character_name: Character
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.5, 0.0, 0.0]
      - [3.5, 2.0, 0.0]
      - [5.0, 2.0, 0.0]
    distractors:
      - character_name: Character_01
        waypoints:
          - [-0.25, 0.50, 0.0]
          - [3.25, 0.50, 0.0]
          - [3.25, 1.8, 0.0]
          - [4.8, 1.8, 0.0]
    intended_events:
      - type: identity_interference
        approx_frame_range: [40, 180]
      - type: out_of_view
        approx_frame_range: [180, 300]
```

- [ ] **Step 2: Dry-run candidate 001**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_001.yaml \
  --dry-run
```

Expected:

```text
one request for relock_risk_001
characters include Character and Character_01
follow_camera_mode is target-joint
```

## Task 2: Generate Candidate 001

**Files:**
- Read: `configs_l2c/task_m_relock_risk_001.yaml`
- Output: `datasets/task_m_relock_risk_001/episodes/relock_risk_001`

- [ ] **Step 1: Run preflight**

Run the preflight commands from this plan.

Expected:

```text
no residual Isaac process
no active GPU compute process
```

- [ ] **Step 2: Launch generation**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_001.yaml \
  --run
```

Expected:

```text
episode output exists
preview/overlay.mp4 exists
initial broad-window QA may fail before calibration
```

Do not treat broad-window QA failure as a bug. The first run is for evidence collection.

## Task 3: Analyze Candidate 001 Evidence

**Files:**
- Read: `datasets/task_m_relock_risk_001/episodes/relock_risk_001/annotations/frame_labels.jsonl`

- [ ] **Step 1: Compute visible/lost/identity evidence ranges**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python - <<'PY'
import json, math
from pathlib import Path

path = Path("datasets/task_m_relock_risk_001/episodes/relock_risk_001/annotations/frame_labels.jsonl")
frames = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]

def ranges(values):
    values = sorted(values)
    if not values:
        return []
    out = []
    start = prev = values[0]
    for value in values[1:]:
        if value == prev + 1:
            prev = value
        else:
            out.append((start, prev))
            start = prev = value
    out.append((start, prev))
    return out

def center(box):
    return ((box[0] + box[2]) * 0.5, (box[1] + box[3]) * 0.5)

lost = []
close = []
both_visible = []
for frame in frames:
    frame_id = int(frame["frame_id"])
    if not frame.get("target_visible"):
        lost.append(frame_id)
    people = [person for person in frame.get("persons", []) if person.get("in_view") and person.get("bbox_2d")]
    targets = [person for person in people if person.get("is_target")]
    distractors = [person for person in people if not person.get("is_target")]
    if targets and distractors:
        target_center = center(targets[0]["bbox_2d"])
        distractor_center = center(distractors[0]["bbox_2d"])
        distance = math.hypot(target_center[0] - distractor_center[0], target_center[1] - distractor_center[1])
        both_visible.append((frame_id, distance))
        if distance <= 120.0:
            close.append(frame_id)

print("lost_ranges", ranges(lost))
print("close_ranges<=120", ranges(close))
print("min_distance", min((distance for _, distance in both_visible), default=None))
print("first_reappearing", [frame["frame_id"] for frame in frames if frame.get("target_event_state") == "reappearing"][:10])
PY
```

Expected for an acceptable candidate:

```text
at least one close range with length >= 30
at least one lost range
at least one reappearing frame after the lost range
```

- [ ] **Step 2: Decide candidate fate**

Accept candidate 001 for calibration if:

```text
close range length >= 30
lost range length >= 5
target reappears after loss
```

Reject candidate 001 if:

```text
there is no target loss
there is no sustained close identity range
the target never reappears
People navigation fails before the event sequence
```

## Task 4: Calibrate Candidate 001

**Files:**
- Modify: `configs_l2c/task_m_relock_risk_001.yaml`
- Output: `datasets/task_m_relock_risk_001/episodes/relock_risk_001/metadata.json`

- [ ] **Step 1: Update event windows**

Edit `configs_l2c/task_m_relock_risk_001.yaml`:

```yaml
    intended_events:
      - type: identity_interference
        approx_frame_range: [IDENTITY_START, IDENTITY_END]
      - type: out_of_view
        approx_frame_range: [LOST_START, LOST_END]
```

Use actual measured ranges:

```text
IDENTITY_START/IDENTITY_END: a contiguous close range where every frame has target/confuser distance <= 120px
LOST_START/LOST_END: a contiguous target-invisible range
```

- [ ] **Step 2: Reconvert existing raw output**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py \
  --config configs_l2c/task_m_relock_risk_001.yaml \
  --convert-existing \
  --stop-on-failure
```

Expected:

```text
qa_pass: true
```

If QA fails only because the measured range was too broad, narrow the calibrated windows and rerun convert-existing. If QA fails because there is no real event evidence, reject the candidate.

## Task 5: Create Candidate 002 If Needed

**Files:**
- Create: `configs_l2c/task_m_relock_risk_002.yaml`

- [ ] **Step 1: Write candidate 002 only if 001 lacks real target loss**

Use a stronger out-of-view setup by increasing camera lag while keeping L2-C close-proximity geometry:

```yaml
scenario_set_id: task_m_relock_risk_002
output_root: /data/cgz/tracking_sdg/datasets/task_m_relock_risk_002
work_root: /data/cgz/tracking_sdg/tmp/task_m_relock_risk_002

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 480
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.8
  camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 120
  follow_lag_ramp_frames: 150
  stationary_lock_frames: 45
  stationary_movement_epsilon: 0.01
  max_forward_turn_degrees_per_frame: 1.5

episodes:
  - episode_id: relock_risk_002
    scenario_type: relock_risk
    route_template: two_person_cross
    target_character_name: Character
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.0, 0.0, 0.0]
      - [3.0, 2.5, 0.0]
      - [5.0, 2.5, 0.0]
    distractors:
      - character_name: Character_01
        waypoints:
          - [-0.25, 0.50, 0.0]
          - [2.75, 0.50, 0.0]
          - [2.75, 2.2, 0.0]
          - [4.8, 2.2, 0.0]
    intended_events:
      - type: identity_interference
        approx_frame_range: [40, 190]
      - type: out_of_view
        approx_frame_range: [190, 340]
```

- [ ] **Step 2: Run candidate 002 through Tasks 2-4**

Use the same dry-run, preflight, generation, evidence analysis, calibration, and convert-existing commands, replacing `001` with `002`.

## Task 6: Final QA And Metadata Spot Check

**Files:**
- Read: accepted episode directory.
- Modify: `2026-05-12-memory.md`

- [x] **Step 1: Run episode QA**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python scripts/qa_episode.py \
  --episode-dir datasets/task_m_relock_risk_00N/episodes/relock_risk_00N \
  --json
```

Expected:

```text
event_success_flag: true
intended_identity_interference_success: true
intended_lost_event_success: true
target_lost_frame_count > 0
target_reappeared_after_loss: true
failures: []
```

- [x] **Step 2: Spot-check frame semantics**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python - <<'PY'
import json
from pathlib import Path

episode = Path("datasets/task_m_relock_risk_00N/episodes/relock_risk_00N")
frames = [json.loads(line) for line in (episode / "annotations/frame_labels.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
for frame_id in [IDENTITY_START - 1, IDENTITY_START, IDENTITY_END, LOST_START, LOST_END, LOST_END + 1]:
    frame = frames[frame_id]
    roles = {
        person["person_id"]: {
            "identity_role": person.get("identity_role"),
            "occlusion_role": person.get("occlusion_role"),
        }
        for person in frame.get("persons", [])
    }
    evidence = frame.get("event_evidence", {})
    print(frame_id, {
        "target_visible": frame.get("target_visible"),
        "target_event_state": frame.get("target_event_state"),
        "target_bbox_policy": frame.get("target_bbox_policy"),
        "active_intended_events": frame.get("active_intended_events"),
        "roles": roles,
        "identity_confuser_count": evidence.get("identity_confuser_count"),
        "min_target_confuser_center_distance_px": evidence.get("min_target_confuser_center_distance_px"),
    })
PY
```

Replace:

```text
00N with the accepted candidate number
IDENTITY_START, IDENTITY_END, LOST_START, LOST_END with calibrated frame ids
```

Expected:

```text
identity frame: visible / required / identity roles present
lost frame: out_of_view / absent_expected / no visible target bbox
first frame after loss with target bbox: reappearing / required
```

- [x] **Step 3: Run full tests**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
107 passed
```

If tests count changes due to a focused TDD patch, record the new exact count.

## Task 7: Document Result

**Files:**
- Modify: `2026-05-12-memory.md`
- Modify: `docs/superpowers/plans/2026-05-14-task-m-relock-risk-plan.md`

- [x] **Step 1: Update memory**

Append a `Task M: Re-Lock Risk` section with:

```text
status
design/plan paths
candidate configs and rejection reasons
accepted dataset path
preview path
calibrated event windows
QA output summary
metadata spot checks
manual review status
next recommendation
```

- [x] **Step 2: Update this plan**

Mark completed steps and add a `Result` section with exact outputs:

```text
accepted config
accepted episode
identity_interference window
out_of_view window
first reappearing frame
QA command/result
test command/result
```

## Self-Review

Spec coverage:

```text
The plan covers one short two-person episode, existing taxonomy, calibrated identity and interruption windows, QA, spot checks, and memory update.
```

Placeholder scan:

```text
No TODO/TBD placeholders are present. Token placeholders like 00N and frame constants are explicitly replaced after calibration because they are measured outputs, not unspecified design.
```

Type consistency:

```text
Uses existing event names: identity_interference, out_of_view, reappearing.
Uses existing report fields: intended_identity_interference_success, intended_lost_event_success, target_reappeared_after_loss.
Uses existing config root configs_l2c because configs/ is currently not writable for new files.
```

## Execution Result

Outcome:

```text
status: engineering accepted, pending manual video review
accepted config: configs_l2c/task_m_relock_risk_003.yaml
accepted episode: datasets/task_m_relock_risk_003/episodes/relock_risk_003
preview: datasets/task_m_relock_risk_003/episodes/relock_risk_003/preview/overlay.mp4
scenario_type: relock_risk
```

Candidate decisions:

```text
001 rejected:
  target_visible_ratio: 1.0
  lost_ranges: []
  reason: intended out_of_view had no target-invisible frame

002 rejected:
  target_visible_ratio: 0.9916666666666667
  lost_ranges: [(208,208), (213,213), (223,224)]
  reason: target loss only flickered for 1-2 frames and broad identity window failed QA

003 accepted after calibration:
  close_ranges<=120: [(1,160)]
  lost_ranges: [(207,295)]
  first reappearing frame: 296
```

Calibrated windows:

```text
identity_interference approx_frame_range: [40,160]
out_of_view approx_frame_range: [207,295]
```

QA result:

```text
command:
  PYTHONPATH=/data/cgz/tracking_sdg python scripts/qa_episode.py --episode-dir datasets/task_m_relock_risk_003/episodes/relock_risk_003 --json

result:
  failures: []
  event_success_flag: true
  frame_count: 480
  target_visible_ratio: 0.8145833333333333
  target_lost_frame_count: 89
  target_reappeared_after_loss: true
  intended_identity_interference_success: true
  intended_lost_event_success: true
  intended_partial_occlusion_success: null
  partial_occlusion_area_ratio: null
  min_identity_confuser_distance_px: 29.129023327259016
```

Metadata spot checks:

```text
frame 40:
  visible / required
  active evidence: identity_interference
  roles: tracked_target + identity_confuser

frame 160:
  visible / required
  active evidence: identity_interference
  roles: tracked_target + identity_confuser
  min_target_confuser_center_distance_px: 118.010

frame 207:
  target_visible: false
  target_event_state: out_of_view
  target_bbox_policy: absent_expected

frame 295:
  target_visible: false
  target_event_state: out_of_view
  target_bbox_policy: absent_expected

frame 296:
  target_visible: true
  target_event_state: reappearing
  target_bbox_policy: required
```

Verification:

```text
convert-existing:
  PYTHONPATH=/data/cgz/tracking_sdg python scripts/run_scenario_set.py --config configs_l2c/task_m_relock_risk_003.yaml --convert-existing --stop-on-failure
  qa_pass: true

full tests:
  PYTHONPATH=/data/cgz/tracking_sdg python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
  107 passed in 0.73s
```

Deviation note:

```text
The original plan listed 001 and 002 as the expected candidates. 003 was added during execution because 001 had no real target loss and 002 only produced too-short loss flickers. 003 reused the previously accepted out-of-view route shape and added early parallel identity interference.
```
