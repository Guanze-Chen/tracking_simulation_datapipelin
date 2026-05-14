# Tracking SDG Implementation Plan

Goal: build a minimal Isaac Sim 4.5 data collector that exports RGB and YOLO 2D boxes for a person target viewed from a rule-following robot camera.

1. Add pure Python helpers for target/follower motion and YOLO label conversion.
2. Test those helpers with `pytest`.
3. Add a Replicator-based collection script that creates a simple scene, moves the target and follower camera, and writes BasicWriter output.
4. Add a postprocess script that converts BasicWriter bbox files to `images/` and `labels/`.
5. Run a short headless collection and verify that at least one PNG and one non-empty YOLO label file are produced.

