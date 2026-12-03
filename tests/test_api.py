# -*- coding: utf-8 -*-
"""公开 API：rectify / rectify_file。"""
import os

import pytest

from _images import skewed_page
from kingrect import rectify, rectify_file
from kingrect.config import EXPORT_SCALE


def test_rectify_with_explicit_points():
    photo, quad = skewed_page()
    out, w, h = rectify(photo, points=quad, page="A4 纵向")
    assert out.ndim == 3 and out.shape[2] == 3
    assert out.shape[1] == w and out.shape[0] == h
    assert (w, h) == (int(1000 * EXPORT_SCALE), int(1414 * EXPORT_SCALE))


def test_rectify_auto_detects_edges():
    photo, _ = skewed_page()
    out, w, h = rectify(photo, page="A4 横向", color="scan")
    assert out.shape[1] == w
    assert w > h  # A4 横向


def test_rectify_accepts_three_points():
    photo, quad = skewed_page()
    out, _, _ = rectify(photo, points=quad[:3], page="正方形")
    assert out.ndim == 3


def test_rectify_rejects_featureless_image():
    import numpy as np

    with pytest.raises(ValueError):
        rectify(np.full((300, 300, 3), 128, np.uint8))


def test_rectify_file_writes_jpeg(tmp_path):
    photo, quad = skewed_page()
    src = os.path.join(str(tmp_path), "in.png")
    dst = os.path.join(str(tmp_path), "out.jpg")
    import cv2

    cv2.imwrite(src, photo)
    path = rectify_file(src, dst, points=quad, page="A4 纵向")
    assert path == dst and os.path.getsize(dst) > 1000


def test_rectify_accepts_path_input(tmp_path):
    photo, quad = skewed_page()
    src = os.path.join(str(tmp_path), "in.jpg")
    import cv2

    cv2.imwrite(src, photo)
    out, _, _ = rectify(src, points=quad)
    assert out.shape[2] == 3
