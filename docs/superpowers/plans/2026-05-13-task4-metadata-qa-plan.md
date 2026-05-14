# Task4 Metadata QA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add v2 event metadata and strict QA so tracking datasets explicitly distinguish visible, partial occlusion, full occlusion, out-of-view, lost, and reappearing states.

**Architecture:** Add `tracking_sdg/event_schema.py` as the single owner of schema constants, state selection, bbox policy, overlap evidence, and person occlusion roles. Update `ira_output.py` to emit v2 fields during conversion and update `qa.py` to enforce strict schema checks only for v2 metadata.

**Tech Stack:** Python 3.10, pytest, Workstation IRA post-processing, JSONL frame labels.

---

### Task 1: Add Event Schema Helpers

Status: complete.

**Files:**
- Create: `tracking_sdg/event_schema.py`
- Test: `tests/test_event_schema.py`

- [x] **Step 1: Write failing tests**

Create `tests/test_event_schema.py` with tests for partial-occlusion state, out-of-view state, and dynamic occluder role assignment.

- [x] **Step 2: Run tests**

Run:

```bash
python -m pytest tests/test_event_schema.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected: fail because `tracking_sdg.event_schema` does not exist.

- [x] **Step 3: Implement schema helpers**

Create `tracking_sdg/event_schema.py` with:

```python
ANNOTATION_SCHEMA_VERSION = "tracking_sdg.v2"
TARGET_EVENT_STATES = {"visible", "partial_occluded", "fully_occluded", "out_of_view", "lost", "reappearing"}
TARGET_BBOX_POLICIES = {"required", "optional", "absent_expected", "absent_unexpected"}
PERSON_OCCLUSION_ROLES = {"none", "occluded_target", "dynamic_occluder", "static_occluder"}
```

Include functions to classify partial events, lost events, compute bbox areas/intersections, compute frame evidence, select target state/policy, and assign `occlusion_role`.

- [x] **Step 4: Re-run tests**

Run the same pytest command and expect pass.

### Task 2: Emit V2 Metadata During IRA Conversion

Status: complete.

**Files:**
- Modify: `tracking_sdg/ira_output.py`
- Test: `tests/test_ira_output.py`

- [x] **Step 1: Write failing conversion tests**

Add tests asserting that converted frames include:

- `metadata.annotation_schema_version == "tracking_sdg.v2"`
- `target_bbox_policy`
- `event_evidence`
- `target_event_state == "partial_occluded"` during active partial windows
- target `occlusion_role == "occluded_target"`
- overlapping distractor `occlusion_role == "dynamic_occluder"`
- out-of-view target-loss frames use `target_bbox_policy == "absent_expected"`

- [x] **Step 2: Run tests**

Run:

```bash
python -m pytest tests/test_ira_output.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected: fail because v2 fields are not emitted.

- [x] **Step 3: Update converter**

Use `event_schema` helpers in `convert_ira_output_to_episode()` when building frame labels. Add `annotation_schema_version` and `event_taxonomy` to metadata.

- [x] **Step 4: Re-run tests**

Run the same pytest command and expect pass.

### Task 3: Enforce Strict V2 QA

Status: complete.

**Files:**
- Modify: `tracking_sdg/qa.py`
- Test: `tests/test_qa.py`

- [x] **Step 1: Write failing QA tests**

Add tests for:

- v2 partial occlusion fails if active-window frames are marked `visible`.
- v2 required bbox policy fails if target bbox is missing.
- v2 person partial occlusion passes when state, policy, evidence, and occlusion roles are consistent.

- [x] **Step 2: Run tests**

Run:

```bash
python -m pytest tests/test_qa.py -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected: fail because QA does not enforce v2 schema consistency.

- [x] **Step 3: Update QA**

Add v2-only schema checks. Extend partial/lost event checks to validate v2 event states and roles while preserving legacy behavior for metadata without schema version.

- [x] **Step 4: Re-run tests**

Run the same pytest command and expect pass.

### Task 4: Reconvert Long 002 And Verify

Status: complete.

**Files:**
- Existing config: `configs/task_i_person_partial_occlusion_long_002.yaml`
- Existing dataset: `datasets/task_i_person_partial_occlusion_long_002`
- Docs: `2026-05-12-memory.md`
- Docs: `docs/superpowers/plans/2026-05-13-task-i-realistic-occlusion-plan.md`

- [x] **Step 1: Run full tests**

Run:

```bash
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
```

Expected: all tests pass.

- [x] **Step 2: Reconvert existing long_002**

Run:

```bash
python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_002.yaml --convert-existing --stop-on-failure
```

Expected: `qa_pass: true`.

- [x] **Step 3: Inspect v2 output**

Check:

```bash
python - <<'PY'
import json
from pathlib import Path
ep = Path("datasets/task_i_person_partial_occlusion_long_002/episodes/person_partial_occlusion_long_002")
metadata = json.loads((ep / "metadata.json").read_text())
frame = json.loads((ep / "annotations/frame_labels.jsonl").read_text().splitlines()[150])
print(metadata["annotation_schema_version"])
print(frame["target_event_state"], frame["target_bbox_policy"], frame["event_evidence"])
PY
```

Expected: schema `tracking_sdg.v2`, event state `partial_occluded`, policy `required`.

- [x] **Step 4: Update docs**

Append Task4 result to memory and plan docs with schema version, QA pass, and validation evidence.

---

## Implementation Result

Implemented files:

```text
tracking_sdg/event_schema.py
tracking_sdg/ira_output.py
tracking_sdg/qa.py
tests/test_event_schema.py
tests/test_ira_output.py
tests/test_qa.py
```

Red/green evidence:

```text
tests/test_event_schema.py red:
ModuleNotFoundError: No module named 'tracking_sdg.event_schema'

tests/test_event_schema.py green:
3 passed in 0.01s

tests/test_ira_output.py red:
KeyError: 'target_bbox_policy'
KeyError: 'occlusion_role'

tests/test_ira_output.py green:
5 passed in 0.16s

tests/test_qa.py red:
v2 invalid partial-visible and required-bbox-missing fixtures incorrectly passed

tests/test_qa.py green:
16 passed in 0.07s
```

Final verification:

```text
python -m pytest tests -q -o cache_dir=/tmp/tracking_sdg_pytest_cache
87 passed in 0.56s

python scripts/run_scenario_set.py --config configs/task_i_person_partial_occlusion_long_002.yaml --convert-existing --stop-on-failure
qa_pass: true
frame_count: 360
target_visible_ratio: 1.0
empty_frame_ratio: 0.0
bbox_valid_ratio: 1.0
failures: []
```

Frame-level v2 evidence after reconverting `person_partial_occlusion_long_002`:

```text
metadata.annotation_schema_version: tracking_sdg.v2

frame 150:
  target_event_state: partial_occluded
  target_bbox_policy: required
  active_intended_events: ["person_partial_occlusion"]
  target role: occluded_target
  Character_01 role: dynamic_occluder
  max_non_target_overlap_ratio: 0.6756756756756757

frame 155:
  target_event_state: partial_occluded
  target_bbox_policy: required
  max_non_target_overlap_ratio: 1.0

frame 160:
  target_event_state: partial_occluded
  target_bbox_policy: required
  max_non_target_overlap_ratio: 1.0
```
