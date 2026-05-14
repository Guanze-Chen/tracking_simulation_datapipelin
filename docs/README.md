# Tracking SDG

Minimal synthetic tracking dataset collector for Isaac Sim / Isaac Lab.

Run inside `cgz_desk`:

```bash
cd /data/cgz/tracking_sdg
source /data/cgz/miniconda3/etc/profile.d/conda.sh
conda activate isaaclab
python -m pytest tests -q
python scripts/collect_tracking_dataset_camera.py --headless --enable_cameras --frames 20 --output-dir /data/cgz/tracking_sdg/output/smoke
```

The recommended collector uses Isaac Lab `Camera` for RGB and analytic cuboid projection for the person 2D bbox.
It writes RGB images and YOLO labels only:

```text
output/smoke/
  images/000000.png
  labels/000000.txt
  metadata.json
```

`scripts/collect_tracking_dataset.py` and `scripts/convert_basicwriter_to_yolo.py` are kept as a Replicator
`BasicWriter` fallback, but the direct Camera collector avoids the observed first-frame writer hang.
