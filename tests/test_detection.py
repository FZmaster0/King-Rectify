# -*- coding: utf-8 -*-
"""自动找边：合成一张斜拍照片，检查能否还原出四个角点。"""
import numpy as np
import pytest

from _images import skewed_page
from kingrect.detection import (
    detect_document_quad,
    detect_page_on_flat,
    region_contrast,
)
from kingrect.geometry import order_quad_points, polygon_area


def _corner_error(found, truth):
    d = np.asarray(found, np.float32) - np.asarray(truth, np.float32)
    return float(np.linalg.norm(d, axis=1).max())


def test_detect_finds_skewed_page():
    photo, truth = skewed_page()
    quad = detect_document_quad(photo)
    assert quad is not None, "合成图上应该能找到纸页"
    assert quad.shape == (4, 2)

    diag = float(np.hypot(*photo.shape[:2]))
    assert _corner_error(order_quad_points(quad), truth) < 0.08 * diag

    expected = polygon_area(truth)
    got = polygon_area(quad)
    assert abs(got - expected) / expected < 0.12


def test_detect_returns_none_on_featureless_image():
    assert detect_document_quad(np.full((400, 400, 3), 128, np.uint8)) is None
    assert detect_document_quad(np.zeros((30, 30, 3), np.uint8)) is None


def test_detect_page_on_flat_finds_page_on_colored_background():
    img = np.full((500, 420, 3), (120, 40, 40), np.uint8)
    quad = np.int32([[80, 70], [330, 40], [360, 430], [60, 450]])
    import cv2

    cv2.fillPoly(img, [quad], (245, 245, 245))
    found = detect_page_on_flat(img)
    assert found is not None
    assert found.shape == (4, 2)
    assert polygon_area(found) == pytest.approx(polygon_area(quad), rel=0.15)


def test_region_contrast_high_inside_page():
    photo, truth = skewed_page()
    assert region_contrast(photo, truth) > 40
