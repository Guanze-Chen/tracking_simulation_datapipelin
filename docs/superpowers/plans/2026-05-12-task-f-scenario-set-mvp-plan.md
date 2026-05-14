# Task F Scenario Set MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Generate a real Task F first-stage scenario set with 3 single-target episodes, 1 two-person distractor episode, per-episode QA, previews, and dataset-level summary files.

**Architecture:** Add a thin Workstation IRA scenario-set layer above the existing `WorkstationIraEpisodeRequest` pipeline. Keep the accepted `target-joint Pelvis` follow camera baseline, use deterministic People `GoTo` route templates, and run episodes sequentially because Isaac Sim startup/runtime is heavy and GPU-global.

**Tech Stack:** Python 3, PyYAML, existing Workstation Isaac Sim 4.5.0 route via `/data/cgz/isaacsim/python.sh`, existing `tracking_sdg.workstation_pipeline`, `tracking_sdg.qa`, and `tracking_sdg.preview`.

---

## Acceptance Criteria

Task F first stage is complete only when the repo can actually produce this dataset set on `lionrock-g1`:

- 3 single-target Workstation IRA episodes:
  - `straight_follow_001`
  - `l_turn_001`
  - `u_turn_001` or `occlusion_turn_probe_001`
- 1 two-person episode:
  - `two_person_cross_001`
- Each episode contains:
  - `rgb/*.png`
  - `labels/*.txt`
  - `annotations/frame_labels.jsonl`
  - `camera_params/*.json`
  - `metadata.json`
  - `preview/overlay.mp4`
- Dataset set contains:
  - `dataset_summary.json`
  - `dataset_summary.md`
- Metadata records:
  - `scenario_set_id`
  - `scenario_type`
  - `route_template`
  - `target_id`
  - `target_character_name`
  - `distractor_ids` when present
  - `intended_events`
  - `qa_summary`
- QA summary records:
  - per-episode pass/fail
  - `frame_count`
  - `target_visible_ratio`
  - `empty_frame_ratio`
  - `bbox_valid_ratio`
  - `preview_path`

---

## Scope Decisions

- Use Workstation IRA only. Do not revive the old IsaacLab generator path.
- Keep follow camera as `--follow-camera-mode target-joint --target-joint Pelvis`.
- Do not reintroduce rejected smoothing or waypoint-forward parameters.
- Keep scenario generation deterministic for this stage.
- Put intended event windows in metadata first. Do not require automatic occlusion-window detection yet.
- Run Isaac episodes sequentially. Do not parallelize.
- Clean old IsaacLab files after the new Workstation IRA scenario-set path is passing tests and a real 4-episode run.

---

## Proposed File Structure

Create:

- `tracking_sdg/scenario_spec.py`
  - Load and validate scenario-set YAML.
  - Dataclasses for render config, follow camera config, episode spec, distractor spec, intended event spec.

- `tracking_sdg/route_templates.py`
  - Deterministic route helpers that convert template names into `PeopleGoToCommand` objects.
  - Initial templates: `straight`, `l_turn`, `u_turn`, `two_person_cross`, optional `occlusion_turn_probe`.

- `tracking_sdg/scenario_runner.py`
  - Convert a scenario spec episode into `WorkstationIraEpisodeRequest`.
  - Run episodes sequentially.
  - Inject scenario metadata into `metadata.json`.
  - Run QA and write dataset summaries.

- `configs/task_f_mvp_001.yaml`
  - The first concrete scenario set config.

- `scripts/run_scenario_set.py`
  - CLI entrypoint for dry-run, run, QA, skip-existing.

- `tests/test_scenario_spec.py`
  - Validate parsing and defaulting.

- `tests/test_route_templates.py`
  - Validate generated People commands and multi-person command order.

- `tests/test_scenario_runner.py`
  - Validate dry-run request generation, metadata injection, and summary generation without launching Isaac.

Modify:

- `tracking_sdg/workstation_pipeline.py`
  - Add `character_num` to `WorkstationIraEpisodeRequest` and pass it into `WorkstationIraScenario`.
  - Add optional `metadata_overrides` or expose a helper to merge scenario metadata after conversion.

- `tracking_sdg/ira_output.py`
  - Improve target/distractor assignment so two-person runs do not rely on “first detection is target”.
  - Prefer explicit character name / prim-path matching when available, with current first-detection behavior as fallback.

- `tracking_sdg/qa.py`
  - No major rewrite. Reuse existing report fields.
  - Add small helper if needed to serialize the subset used by dataset summaries.

Later cleanup:

- Delete old IsaacLab-only scripts/modules/tests after Task F path is proven:
  - `scripts/run_episode_generator.py`
  - `scripts/run_batch_mvp.py`
  - `scripts/collect_tracking_dataset.py`
  - `scripts/collect_tracking_dataset_camera.py`
  - old kinematic-only modules such as `tracking_sdg/batch.py`, `tracking_sdg/events.py`, `tracking_sdg/generator.py`, and tests that only cover that route.
- Keep reusable utilities if still used by Workstation IRA path: `camera_profiles`, `preview`, `qa`, `yolo`, `official_people`, `workstation_*`, `ira_output`.

---

## Scenario Config Shape

Initial config should be explicit, not over-generalized:

```yaml
scenario_set_id: task_f_mvp_001
output_root: /data/cgz/tracking_sdg/datasets/task_f_mvp_001
work_root: /data/cgz/tracking_sdg/tmp/task_f_mvp_001

render:
  width: 640
  height: 360
  fps: 30
  simulation_length: 300
  seed: 123456

follow_camera:
  enabled: true
  mode: target-joint
  target_joint: Pelvis
  follow_distance: 1.6
  camera_height: 0.45
  look_at_height: 1.2

episodes:
  - episode_id: straight_follow_001
    scenario_type: single_target_follow
    route_template: straight
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [3, 0, 0]
    intended_events: []

  - episode_id: l_turn_001
    scenario_type: single_target_turn
    route_template: l_turn
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [3, 0, 0]
      - [3, 2, 0]
    intended_events:
      - type: turn
        approx_frame_range: [120, 210]

  - episode_id: u_turn_001
    scenario_type: single_target_turn
    route_template: u_turn
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [3, 0, 0]
      - [3, 1.2, 0]
      - [0.5, 1.2, 0]
    intended_events:
      - type: turn
        approx_frame_range: [110, 230]

  - episode_id: two_person_cross_001
    scenario_type: crossing_distractor
    route_template: two_person_cross
    target_character_name: Character_01
    target_waypoints:
      - [0, 0, 0]
      - [3.5, 0, 0]
    distractors:
      - character_name: Character_02
        waypoints:
          - [1.75, -1.1, 0]
          - [1.75, 1.1, 0]
    intended_events:
      - type: distractor_crossing
        approx_frame_range: [110, 190]
```

---

## Task 1: Add Scenario Spec Parser

**Files:**

- Create: `tracking_sdg/scenario_spec.py`
- Create: `tests/test_scenario_spec.py`
- Create: `configs/task_f_mvp_001.yaml`

- [ ] Step 1: Write tests for parsing `configs/task_f_mvp_001.yaml`.
- [ ] Step 2: Implement dataclasses and `load_scenario_set(path)`.
- [ ] Step 3: Validate required IDs, output/work roots, render config, follow camera config, and episode list.
- [ ] Step 4: Validate every episode has at least two target waypoints for moving routes.
- [ ] Step 5: Validate distractor character names are unique and do not equal target character name.
- [ ] Step 6: Run `python -m pytest tests/test_scenario_spec.py -q`.

Expected result: parser loads all 4 required episodes and exposes strongly typed values for runner code.

---

## Task 2: Add Route Template Helpers

**Files:**

- Create: `tracking_sdg/route_templates.py`
- Create: `tests/test_route_templates.py`

- [ ] Step 1: Write tests that `straight`, `l_turn`, `u_turn`, and `two_person_cross` emit `PeopleGoToCommand` objects.
- [ ] Step 2: Ensure target command is always first in the returned command list.
- [ ] Step 3: Ensure `two_person_cross` returns two commands and declares `character_num == 2`.
- [ ] Step 4: Keep route helpers deterministic and based on config waypoints; do not add randomization.
- [ ] Step 5: Run `python -m pytest tests/test_route_templates.py -q`.

Expected result: scenario episode specs can be converted into People command files without invoking Isaac.

---

## Task 3: Extend Workstation Pipeline For Multi-Person Episodes

**Files:**

- Modify: `tracking_sdg/workstation_pipeline.py`
- Modify: `tests/test_workstation_pipeline.py`
- Modify: `tests/test_workstation_ira.py` if config assertions need coverage for `character.num`.

- [ ] Step 1: Add failing test proving a request with two commands writes `character.num: 2` into config.
- [ ] Step 2: Add `character_num: int | None = None` to `WorkstationIraEpisodeRequest`.
- [ ] Step 3: In `run_workstation_ira_episode`, pass `character_num=request.character_num or len(request.commands)` into `WorkstationIraScenario`.
- [ ] Step 4: Keep default single-person behavior unchanged.
- [ ] Step 5: Run `python -m pytest tests/test_workstation_pipeline.py tests/test_workstation_ira.py -q`.

Expected result: multi-person command files and IRA config are generated correctly.

---

## Task 4: Make Target/Distractor Labeling Explicit Enough For Task F

**Files:**

- Modify: `tracking_sdg/ira_output.py`
- Modify: `tracking_sdg/workstation_pipeline.py` or `tracking_sdg/scenario_runner.py`
- Modify/Create tests under `tests/test_ira_output.py` and `tests/test_scenario_runner.py`

- [ ] Step 1: Add test fixture with two IRA detections whose prim paths include distinct character-like names.
- [ ] Step 2: Add optional conversion metadata mapping such as `target_character_name="Character_01"` and `distractor_character_names=["Character_02"]`.
- [ ] Step 3: Assign `role=target` when a detection prim path or label contains the target character name.
- [ ] Step 4: Assign `role=distractor` when a detection matches known distractor names.
- [ ] Step 5: Keep fallback behavior: if no explicit match is found, first detection remains target to avoid breaking existing data.
- [ ] Step 6: Run `python -m pytest tests/test_ira_output.py -q`.

Expected result: two-person summary is not corrupted by arbitrary detection ordering.

---

## Task 5: Add Scenario Runner And Summary Writer

**Files:**

- Create: `tracking_sdg/scenario_runner.py`
- Create: `scripts/run_scenario_set.py`
- Create: `tests/test_scenario_runner.py`

- [ ] Step 1: Write tests for dry-run request construction for all 4 episodes.
- [ ] Step 2: Implement `build_episode_request(scenario_set, episode_spec)`.
- [ ] Step 3: Implement sequential `run_scenario_set(..., run_isaac: bool, skip_existing: bool)`.
- [ ] Step 4: After each conversion, merge scenario metadata into `metadata.json`.
- [ ] Step 5: Run `evaluate_episode(episode_dir)` after each episode.
- [ ] Step 6: Write `dataset_summary.json` with required metrics and failure strings.
- [ ] Step 7: Write `dataset_summary.md` with one table row per episode.
- [ ] Step 8: Add CLI flags:
  - `--config configs/task_f_mvp_001.yaml`
  - `--run`
  - `--dry-run`
  - `--skip-existing`
  - `--no-preview`
  - `--stop-on-failure`
- [ ] Step 9: Run `python -m pytest tests/test_scenario_runner.py -q`.

Expected result: dry-run writes no Isaac output but shows the exact commands; run mode generates episodes and summaries.

---

## Task 6: Run Fast Local Test Suite

**Files:**

- No new files.

- [ ] Step 1: Run `source /data/cgz/miniconda3/etc/profile.d/conda.sh && conda activate isaaclab && python -m pytest tests/test_scenario_spec.py tests/test_route_templates.py tests/test_scenario_runner.py tests/test_workstation_pipeline.py tests/test_workstation_ira.py tests/test_ira_output.py tests/test_qa.py -q`.
- [ ] Step 2: Fix any unit-test regressions.
- [ ] Step 3: Run existing full non-Isaac suite if practical: `python -m pytest tests -q`.

Expected result: all relevant Python tests pass before launching Isaac.

---

## Task 7: Dry-Run Scenario Set

**Files:**

- Uses: `scripts/run_scenario_set.py`
- Uses: `configs/task_f_mvp_001.yaml`

- [ ] Step 1: Check no residual Isaac processes:

```bash
ps -eo pid,etime,cmd | grep -E "scripts/run_workstation_ira_episode.py|scripts/sdg_scheduler_profiled.py|isaacsim/kit/python/bin/python3" | grep -v grep || true
nvidia-smi --query-compute-apps=pid,process_name,used_memory --format=csv,noheader
```

- [ ] Step 2: Run dry-run:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python scripts/run_scenario_set.py --config configs/task_f_mvp_001.yaml --dry-run
```

Expected result: 4 Workstation IRA commands are printed, each using `target-joint Pelvis`, with no rejected smoothing params.

---

## Task 8: Actual 4-Episode Run

**Files:**

- Output: `/data/cgz/tracking_sdg/datasets/task_f_mvp_001`
- Work dirs: `/data/cgz/tracking_sdg/tmp/task_f_mvp_001`

- [ ] Step 1: Launch the real run sequentially:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python scripts/run_scenario_set.py \
  --config configs/task_f_mvp_001.yaml \
  --run \
  --skip-existing \
  --stop-on-failure
```

- [ ] Step 2: For each episode, verify `metadata.json` exists.
- [ ] Step 3: For each episode, verify `preview/overlay.mp4` exists.
- [ ] Step 4: Verify `dataset_summary.json` and `dataset_summary.md` exist.
- [ ] Step 5: If a route fails because the character cannot navigate, adjust only that route's waypoints in `configs/task_f_mvp_001.yaml` and rerun with `--skip-existing`.

Expected result: all 4 episodes are generated and summarized.

---

## Task 9: QA And Visual Review

**Files:**

- Uses generated dataset files.

- [ ] Step 1: Run QA explicitly on all 4 episode dirs.
- [ ] Step 2: Confirm `dataset_summary.json` has `qa_pass: true` or clear failure reasons per episode.
- [ ] Step 3: Inspect overlay previews enough to confirm:
  - single-target straight has persistent target bbox,
  - L-turn is back-facing most of the route,
  - U-turn or occlusion probe remains usable,
  - two-person crossing includes visible target and distractor.
- [ ] Step 4: Record final result in `2026-05-12-memory.md`.

Expected result: the stage has concrete generated evidence, not only passing unit tests.

---

## Task 10: Cleanup Old IsaacLab Path After Success

**Files:**

Candidates for deletion after the Workstation IRA path is passing:

- `scripts/run_episode_generator.py`
- `scripts/run_batch_mvp.py`
- `scripts/collect_tracking_dataset.py`
- `scripts/collect_tracking_dataset_camera.py`
- `scripts/convert_basicwriter_to_yolo.py` if no longer used
- `tracking_sdg/batch.py`
- `tracking_sdg/events.py`
- `tracking_sdg/generator.py`
- `tracking_sdg/assets.py`, `characters.py`, `control.py`, `episode_writer.py`, `motion_noise.py`, `people_visuals.py`, `projection.py`, `schema.py` if they are only used by the old path
- matching old-path tests
- generated caches and stale logs after confirming they are not needed in git

- [ ] Step 1: Use `grep -R` to prove each candidate is not imported by the Workstation IRA path.
- [ ] Step 2: Delete old-path files in a separate cleanup commit.
- [ ] Step 3: Keep docs that explain why the old route was abandoned, or move them under an archive doc directory.
- [ ] Step 4: Add `.gitignore` for generated directories and caches before first commit:
  - `__pycache__/`
  - `.pytest_cache/`
  - `datasets/`
  - `tmp/`
  - `output/`
  - `*.log`
- [ ] Step 5: Run the relevant test suite again.

Expected result: repo becomes Workstation IRA centered without deleting useful evidence before Task F succeeds.

---

## Risk Register

- **Two-person spawn risk:** IRA may require `character.num: 2` plus matching command names; dry-run cannot prove runtime spawning. Mitigation: run `two_person_cross_001` as an explicit smoke target and inspect output.
- **Target identity risk:** IRA object detection ordering may not be stable. Mitigation: explicit target/distractor matching, fallback to old first-detection behavior only when matching fails.
- **Route/navmesh risk:** Some waypoints may fail in Simple Warehouse. Mitigation: start from known working waypoint ranges and adjust config, not code.
- **Isaac runtime risk:** Startup is slow and residual processes can waste GPU memory. Mitigation: preflight process/GPU check and sequential execution.
- **Camera jitter risk:** Accepted Pelvis baseline still jitters. Mitigation: record as known issue; do not block Task F.
- **Cleanup risk:** Deleting old IsaacLab code before the new path runs could remove reusable utilities or tests. Mitigation: cleanup only after Task F 4-episode evidence exists.
