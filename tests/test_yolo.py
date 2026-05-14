from pathlib import Path

import numpy as np

from tracking_sdg.yolo import BoxXYXY, boxes_from_replicator_array, to_yolo_line, write_yolo_labels


def test_box_converts_to_yolo_center_width_height():
    line = to_yolo_line(0, BoxXYXY(160, 120, 480, 360), width=640, height=480)

    assert line == "0 0.500000 0.500000 0.500000 0.500000"


def test_structured_replicator_array_is_extracted():
    array = np.array(
        [(10, 20, 30, 60)],
        dtype=[("x_min", "f4"), ("y_min", "f4"), ("x_max", "f4"), ("y_max", "f4")],
    )

    assert boxes_from_replicator_array(array) == [BoxXYXY(10.0, 20.0, 30.0, 60.0)]


def test_write_yolo_labels_clips_invalid_edges(tmp_path: Path):
    count = write_yolo_labels(tmp_path / "000001.txt", [BoxXYXY(-10, 10, 110, 60)], width=100, height=100)

    assert count == 1
    assert (tmp_path / "000001.txt").read_text(encoding="utf-8") == "0 0.500000 0.350000 1.000000 0.500000\n"

