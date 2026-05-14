# Task I Realistic Occlusion Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace the fake panel-based partial occlusion probe with a physically plausible short person-to-person partial occlusion episode.

**Architecture:** Keep Task H visual-occlusion plumbing, but do not use static injected panels as the main occlusion mechanism. Add QA semantics for `person_partial_occlusion`: target stays visible, target bbox area drops, and a visible non-target person overlaps the target bbox during the intended event window. Static wall/column occlusion is explicitly deferred because it needs navmesh/footprint validation so characters do not walk through obstacles.

**Tech Stack:** Python 3, pytest, PyYAML scenario specs, Isaac Sim 4.5 Workstation IRA, existing two-person People `GoTo` commands, existing annotation writer conversion.

---

## File Map

- Modify: `tracking_sdg/qa.py`
  - Treat `person_partial_occlusion` as a partial event.
  - Require visible non-target bbox overlap during the event window.
- Modify: `tests/test_qa.py`
  - Add passing and failing synthetic tests for person-driven partial occlusion.
- Create: `configs/task_i_person_partial_occlusion_short_001.yaml`
  - Two-person route: target moves forward while a distractor crosses near the target/camera line.
- Modify: `2026-05-12-memory.md`
  - Record design decision and run outcome.
- Modify: `docs/superpowers/plans/2026-05-13-task-i-realistic-occlusion-plan.md`
  - Record execution result.

## Task 1: Person Partial Occlusion QA

**Files:**

- Modify: `tests/test_qa.py`
- Modify: `tracking_sdg/qa.py`

- [ ] **Step 1: Write failing QA tests**

Add one passing fixture where target bbox area drops in `[4,6]` and a visible distractor overlaps the target bbox in that same window. Add one failing fixture where target area drops but no visible distractor overlaps the target.

- [ ] **Step 2: Verify RED**

Run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest \
  tests/test_qa.py::test_qa_passes_person_partial_occlusion_when_distractor_overlaps_target \
  tests/test_qa.py::test_qa_fails_person_partial_occlusion_without_distractor_overlap \
  -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
FAILED because person_partial_occlusion is not implemented
```

- [ ] **Step 3: Implement minimal QA logic**

Add bbox intersection helpers and extend partial event handling:

```text
partial_occlusion:
  require bbox area drop only

person_partial_occlusion:
  require bbox area drop
  require target visible in event window
  require at least one visible non-target bbox overlaps target bbox during the window
```

- [ ] **Step 4: Verify GREEN**

Run the same targeted tests and then:

```bash
python -m pytest tests/test_qa.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected:

```text
all QA tests pass
```

## Task 2: Two-Person Short Config

**Files:**

- Create: `configs/task_i_person_partial_occlusion_short_001.yaml`

- [ ] **Step 1: Create config**

Use no static occluders. Use one target and one distractor:

```yaml
scenario_set_id: task_i_person_partial_occlusion_short_001
output_root: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_001
work_root: /data/cgz/tracking_sdg/tmp/task_i_person_partial_occlusion_short_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 180
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.6
  camera_height: 0.45
  look_at_height: 1.2
  follow_frame_lag: 0

episodes:
  - episode_id: person_partial_occlusion_short_001
    scenario_type: person_partial_occlusion_short
    route_template: two_person_cross
    target_character_name: Character_01
    target_waypoints:
      - [0.0, 0.0, 0.0]
      - [3.0, 0.0, 0.0]
    distractors:
      - character_name: Character_02
        waypoints:
          - [1.5, -0.9, 0.0]
          - [1.5, 0.9, 0.0]
    intended_events:
      - type: person_partial_occlusion
        approx_frame_range: [60, 130]
```

- [ ] **Step 2: Dry-run**

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_short_001.yaml --dry-run
```

Expected:

```text
one episode, two characters
```

## Task 3: Generate And Calibrate

**Files:**

- Modify if needed: `configs/task_i_person_partial_occlusion_short_001.yaml`
- Output: `datasets/task_i_person_partial_occlusion_short_001/dataset_summary.json`

- [ ] **Step 1: Check no Isaac job is active**

Run:

```bash
ps -eo pid,etime,cmd | grep -E "run_scenario_set|sdg_scheduler_profiled|isaacsim/kit/python" | grep -v grep || true
```

- [ ] **Step 2: Run short sequence**

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_short_001.yaml --run --stop-on-failure
```

- [ ] **Step 3: Inspect annotation evidence**

Measure:

```text
target visible frames
target bbox area inside/outside intended window
number of frames where target bbox overlaps a visible distractor bbox
preview path
```

- [ ] **Step 4: Calibrate without faking metadata**

If the real overlap window differs from the intended window, adjust `approx_frame_range` and run `--convert-existing`. If no real overlap exists, adjust person routes and rerun Isaac. Do not mark the episode as pass without real overlap evidence.

## Task 4: Documentation And Verification

**Files:**

- Modify: `2026-05-12-memory.md`
- Modify: `docs/superpowers/plans/2026-05-13-task-i-realistic-occlusion-plan.md`

- [ ] **Step 1: Full tests**

Run:

```bash
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

- [ ] **Step 2: Record result**

Append:

```text
dataset path
preview path
qa summary
overlap evidence
decision for next static wall/column occlusion phase
```

## Execution Result: 2026-05-13

### Result

Task I first valid slice is complete with `task_i_person_partial_occlusion_short_007`.

```text
dataset: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_007
episode: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_007/episodes/person_partial_occlusion_short_007
preview: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_007/episodes/person_partial_occlusion_short_007/preview/overlay.mp4
summary: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_007/dataset_summary.json
```

Final QA:

```text
qa_pass: true
frame_count: 180
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
```

### Attempts And Root Cause

Attempts `001`-`006` did not create a usable person-to-person occlusion. The core blocker was not bbox thresholds or event-window tuning: Agent SDG spawned characters at random navmesh positions, and People `GoTo` waypoints were interpreted as destinations from those random starts.

Evidence from `006`:

```text
Character Pelvis: roughly (-1.0, 1.96) -> (2.87, 0.02)
Character_01 Pelvis: roughly (-3.39, 23.37) -> (-6.74, 23.31)
distance: about 21-26m
```

The original root transform trace was misleading because IRA People root prims stayed static. Runtime animation graph joint transforms, especially `Pelvis`, are the reliable trace.

### Code Changes

Implemented deterministic command-start spawning:

- `scripts/sdg_scheduler_profiled.py`
  - Parses `--spawn-from-command-start --spawn-command-file`.
  - Reads the first waypoint from full route commands.
  - Applies the initial position to both the character root xform and AnimGraph character world transform.
- `tracking_sdg/workstation_ira.py`
  - Writes `people_route_command.txt` with the full route.
  - Writes `people_command.txt` with the first spawn waypoint removed for actual People movement.
- `tracking_sdg/workstation_pipeline.py`
  - Passes `people_route_command.txt` to spawn and follow-camera fallback.

This split fixed the `current position -> same waypoint` navmesh error seen in the first `007` run.

### Final Calibration

The first `007` rerun produced real overlap and target visibility, but the configured window `[20,70]` was too wide. The actual person occlusion occurred around frames `22-36`.

Measured final event evidence:

```text
event window: [22,36]
inside target bbox median area: 15275.0
outside target bbox median area: 20916.0
inside/outside area ratio: 0.7303
QA threshold: <= 0.75
visible non-target bbox overlap inside window: yes
max overlap ratio: 1.0 near frame 27
```

The config was calibrated to `[22,36]`, then `--convert-existing` passed without rerunning Isaac.

### Verification

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
76 passed in 0.53s

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_short_007.yaml --run --stop-on-failure
generated 180 frames; initial QA failed only because [20,70] was too wide.

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_short_007.yaml --convert-existing --stop-on-failure
qa_pass: true
```

### Next Phase

Do not return to fake panels for Task I. For static wall/column occlusion, first implement navmesh/footprint validation so characters cannot walk through physical obstacles. For the next person-occlusion iteration, make the overlap more natural by extending the event and reducing full-body coverage into side-by-side partial body overlap.

## Follow-up Result: Tail Camera Stabilization

User review of `007` accepted the person-to-person passing occlusion, but flagged the final tail segment: after the target stopped, the camera kept jittering.

Diagnosis:

```text
007 frames 150-179 target XY range: 0.002995m x 0.005591m
007 frames 150-179 target step max: 0.000347m
007 frames 150-179 camera XYZ range: 3.497189m x 2.385976m x 5.090081m
007 frames 150-179 camera step max: 2.186114m
```

Root cause: `target-joint` mode updated `joint_forward_xy` from tiny residual `Pelvis` animation deltas. When the person was effectively stationary, sub-centimeter noise changed the forward vector and caused camera orbit/jump.

Fix:

- Added `update_forward_from_motion(...)` to keep previous forward direction when joint movement is below `max(1e-6, stationary_movement_epsilon)`.
- Reused the helper in `scripts/sdg_scheduler_profiled.py` `target-joint` camera loop.
- Added regression tests for keeping forward during stationary jitter and updating forward during real movement.
- Created `configs/task_i_person_partial_occlusion_short_008.yaml` from `007` with `stationary_lock_frames: 30` and `stationary_movement_epsilon: 0.01`.

Result:

```text
dataset: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_008
episode: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_008/episodes/person_partial_occlusion_short_008
preview: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_008/episodes/person_partial_occlusion_short_008/preview/overlay.mp4
summary: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_short_008/dataset_summary.json
```

Final QA:

```text
qa_pass: true
frame_count: 180
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
```

Tail stability after fix:

```text
008 frames 150-179 target XY range: 0.002995m x 0.005591m
008 frames 150-179 camera XYZ range: 0.0m x 0.0m x 0.0m
008 frames 150-179 camera step max: 0.0m
```

Verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
78 passed in 0.53s

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_short_008.yaml --dry-run
expanded person_partial_occlusion_short_008 correctly.

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_short_008.yaml --run --stop-on-failure
qa_pass: true
```

## Long Sequence Result: 2026-05-13

Correction: the short `008` sequence is 180 frames at 30fps, so it is 6 seconds total. References to a 17s tail were incorrect; the measured stable tail was frames `150-179`, about seconds 5-6.

Long-sequence design:

- Preserve the physically plausible person-to-person passing occlusion.
- Avoid static fake panels or physical objects until navmesh/footprint validation exists.
- Extend the target route from 3m to 8m.
- Render 360 frames at 30fps, i.e. 12 seconds.
- Keep `target-joint` camera with the stationary forward deadband and 30-frame camera lock.

Result:

```text
config: /data/cgz/tracking_sdg/configs/task_i_person_partial_occlusion_long_001.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_001
episode: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_001/episodes/person_partial_occlusion_long_001
preview: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_001/episodes/person_partial_occlusion_long_001/preview/overlay.mp4
summary: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_001/dataset_summary.json
```

Final QA:

```text
qa_pass: true
frame_count: 360
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
```

The first generated run used an estimated event window `[95,130]`, which was too early. No Isaac rerun was needed. The real generated overlap was measured from `frame_labels.jsonl`, then the config was calibrated and `--convert-existing` was used.

Measured event evidence:

```text
final event window: [142,156]
visible non-target overlap frames inside window: 15
inside target bbox median area: 15006.0
outside target bbox median area: 21716.0
inside/outside median area ratio: 0.691
max target/distractor bbox overlap ratio: 1.0 at frames 147-148
```

Tail stability:

```text
frames 300-359 target XY range: 0.066203m x 0.019656m
frames 300-359 target step max: 0.001466m
frames 300-359 camera XYZ range: 0.0m x 0.0m x 0.0m
frames 300-359 camera step max: 0.0m
```

Verification:

```text
python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_001.yaml --dry-run
expanded person_partial_occlusion_long_001 correctly.

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_001.yaml --run --stop-on-failure
generated 360 frames; initial QA failed only because [95,130] was too early.

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_001.yaml --convert-existing --stop-on-failure
qa_pass: true
```

## Inertial Camera Follow-up: 2026-05-13

User review of `long_001` found an unnatural late/mid-tail camera turn: when the person changed direction, the camera immediately orbited as if it had to stay behind the target.

Diagnosis:

- The requested target route was straight: `(0,0) -> (8,0)`.
- Runtime People navigation/avoidance moved the target off the route to about `y=1.66m`.
- As the target returned toward the route, the pelvis displacement direction flipped.
- Existing `target-joint` camera used instantaneous pelvis displacement as forward direction, so the camera teleported/orbited to the opposite side.

Measured problem in `long_001`:

```text
max camera world step: 3.0968m at frame 165
max camera bearing step around target: 153.47 degrees at frame 165
second large bearing step: 32.13 degrees at frame 199
```

Fix:

- `update_forward_from_motion(...)` now accepts optional `max_turn_degrees`.
- Added config field `max_forward_turn_degrees_per_frame`.
- Default is `180.0`, preserving previous behavior.
- `long_002` sets `max_forward_turn_degrees_per_frame: 1.5`, allowing front/side views instead of forcing an immediate behind-target orbit.
- The field is passed through scenario parsing, episode request, IRA command construction, scheduler wrapper args, and the target-joint camera loop.

Result:

```text
config: /data/cgz/tracking_sdg/configs/task_i_person_partial_occlusion_long_002.yaml
dataset: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_002
episode: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_002/episodes/person_partial_occlusion_long_002
preview: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_002/episodes/person_partial_occlusion_long_002/preview/overlay.mp4
summary: /data/cgz/tracking_sdg/datasets/task_i_person_partial_occlusion_long_002/dataset_summary.json
```

Final QA:

```text
qa_pass: true
frame_count: 360
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
```

Measured improvement:

```text
long_001 max camera world step: 3.0968m
long_001 max camera bearing step: 153.47 degrees

long_002 max camera world step: 0.0605m
long_002 max camera bearing step: 1.98 degrees
```

Event calibration:

```text
real overlap frames: 144-165
final event window: [150,160]
visible overlap frames inside window: 11
inside/outside bbox area ratio: 0.7139
```

Verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
80 passed in 0.54s

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_002.yaml --dry-run
expanded person_partial_occlusion_long_002 correctly.

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_002.yaml --run --stop-on-failure
generated 360 frames; initial QA failed only because [142,156] was no longer the strongest area-drop window.

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_002.yaml --convert-existing --stop-on-failure
qa_pass: true
```

## Task4 Metadata / QA Upgrade For Long 002

`person_partial_occlusion_long_002` was re-converted with schema `tracking_sdg.v2` after Task4 metadata/QA implementation. Isaac was not relaunched; the existing raw IRA output was converted again.

Command:

```bash
python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_002.yaml --convert-existing --stop-on-failure
```

Result:

```text
qa_pass: true
frame_count: 360
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
metadata.annotation_schema_version: tracking_sdg.v2
```

V2 frame check:

```text
frame 150:
  target_event_state: partial_occluded
  target_bbox_policy: required
  active_intended_events: ["person_partial_occlusion"]
  target role: occluded_target
  Character_01 role: dynamic_occluder

frame 155:
  target_event_state: partial_occluded
  target_bbox_policy: required

frame 160:
  target_event_state: partial_occluded
  target_bbox_policy: required
```
