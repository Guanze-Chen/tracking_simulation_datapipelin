# Simulation Tracking Dataset Design

Goal: collect synthetic tracking data with RGB images and 2D bounding boxes for a single person target.

The first version uses a kinematic chase setup instead of a learned locomotion policy. A block visual is the default camera carrier for speed, while a Go2 visual can be enabled when needed. The camera pose follows a rule-based chase controller. The target is a `class=person` cuboid proxy that moves along a smooth path.

The recommended data path uses Isaac Lab `Camera` for RGB and computes the 2D bbox analytically from the known person cuboid corners, camera eye/target, and camera intrinsics. This avoids depending on Replicator `BasicWriter` for bbox output.

Output format:

- `images/*.png`
- `labels/*.txt` in YOLO `class cx cy w h` format
- `metadata.json` with image size, frame count, classes, and per-frame label index

Implementation constraints:

- Run inside `cgz_desk`.
- Use `/data/cgz/miniconda3/envs/isaaclab`.
- Store project and generated data under `/data/cgz/tracking_sdg`.
- Do not require depth or pose export.
