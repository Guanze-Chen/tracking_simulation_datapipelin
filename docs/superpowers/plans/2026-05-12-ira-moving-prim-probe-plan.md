# IRA Moving Prim Probe Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Find whether IRA exposes a per-frame prim transform that follows the animated person.

**Architecture:** Add a standalone scheduler wrapper that loads the official Agent SDG scheduler, patches `DataGeneration.run_async`, samples Character-related prim world translations for a short run, and writes a ranked JSON report. The main dataset generation path remains unchanged.

**Tech Stack:** Isaac Sim Workstation 4.5.0, IRA `sdg_scheduler.py`, Python, USD/Omniverse runtime APIs.

---

### Task 1: Add Probe Wrapper

**Files:**
- Create: `scripts/probe_ira_moving_prims.py`

- [ ] **Step 1: Create a wrapper that patches `DataGeneration.run_async`**

The script should:
- Load `/data/cgz/isaacsim/tools/agent_sdg/sdg_scheduler.py`.
- Patch `DataGeneration.run_async`.
- Traverse the stage after recorder initialization.
- Select prims with paths containing `Character`, `Biped`, `Root`, `Pelvis`, `Hips`, `Skel`, `Body`, or type names `SkelRoot`, `Skeleton`, `Xform`.
- Sample world translation each frame.
- Step Replicator at `1 / 30`.
- Write JSON containing path, type, sample count, first/last xyz, xy displacement, z displacement, and max step.

- [ ] **Step 2: Run a 90-frame probe**

Use the same Workstation IRA config style as the current pipeline with `full_warehouse.usd` and one `Character_01 GoTo` route.

- [ ] **Step 3: Analyze output**

Rank candidates by XY displacement. If no normal prim moves, the next design target is skeleton/joint API or visual servoing.

### Task 2: Verification

**Files:**
- Output: `tmp/ira_moving_prim_probe_001/moving_prims.json`

- [ ] **Step 1: Confirm process cleanup**

Run `pgrep -af "probe_ira_moving_prims|sdg_scheduler"` after completion.

- [ ] **Step 2: Confirm probe result**

Print the top 20 candidates by XY displacement. A useful candidate should move more than 0.2 m over the probe.
