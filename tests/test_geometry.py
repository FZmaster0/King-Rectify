# -*- coding: utf-8 -*-
"""几何核心：点序、单应、重采样与纸面合成。"""
import numpy as np
import pytest

from _images import frame, solid
from kingrect.config import EXPORT_SCALE
from kingrect.geometry import (
    build_transform,
    order_quad_points,
    polygon_area,
    quad_overlap_ratio,
    quad_self_intersects,
    render_document,
    warp_image,
)


def test_order_quad_points_starts_at_top_left():
    shuffled = [[310, 400], [10, 20], [300, 15], [5, 390]]
    out = order_quad_points(shuffled)
    assert out == [[pytest.approx(10), pytest.approx(20)],
                   [pytest.approx(300), pytest.approx(15)],
                   [pytest.approx(310), pytest.approx(400)],
                   [pytest.approx(5), pytest.approx(390)]]


def test_order_quad_points_keeps_non_quad_input():
    tri = [[0, 0], [10, 0], [0, 10]]
    assert order_quad_points(tri) == [[0.0, 0.0], [10.0, 0.0], [0.0, 10.0]]


def test_quad_self_intersects_detects_bowtie():
    bowtie = [[0, 0], [100, 100], [100, 0], [0, 100]]
    normal = [[0, 0], [100, 0], [100, 100], [0, 100]]
    assert quad_self_intersects(bowtie) is True
    assert quad_self_intersects(normal) is False
    assert quad_self_intersects(normal[:3]) is False


def test_polygon_area():
    assert polygon_area([[0, 0], [100, 0], [100, 50], [0, 50]]) == pytest.approx(5000.0)


def test_polygon_area_is_orientation_independent():
    cw = [[0, 0], [0, 50], [100, 50], [100, 0]]
    assert polygon_area(cw) == pytest.approx(5000.0)


def test_build_transform_3_and_4_points():
    src3 = np.float32([[0, 0], [100, 0], [0, 100]])
    dst3 = np.float32([[10, 20], [110, 20], [10, 120]])
    m3 = build_transform(src3, dst3, 3)
    assert m3.shape == (2, 3)

    src4 = np.float32([[0, 0], [100, 0], [100, 100], [0, 100]])
    m4 = build_transform(src4, src4, 4)
    assert m4.shape == (3, 3)
    assert m4[0, 0] == pytest.approx(1.0)


def test_warp_maps_source_quad_to_output():
    img = frame(inner=(20, 20, 80, 80), color=(0, 0, 255))
    src = [[20, 20], [80, 20], [80, 80], [20, 80]]
    dst = [[0, 0], [99, 0], [99, 99], [0, 99]]
    out = warp_image(img, src, dst, (100, 100), 4)
    assert out.shape == (100, 100, 3)
    assert tuple(out[50, 50]) == (0, 0, 255)
    # 目标四边形覆盖整个页面，边角也应该是被映射过来的内容
    assert tuple(out[8, 8]) == (0, 0, 255)


def test_warp_fills_uncovered_area():
    img = solid(50, 50, (10, 20, 30))
    src = [[0, 0], [49, 0], [49, 49], [0, 49]]
    dst = [[10, 10], [39, 10], [39, 39], [10, 39]]
    out = warp_image(img, src, dst, (100, 100), 4, fill=(0, 0, 255))
    assert tuple(out[0, 0]) == (0, 0, 255)
    assert tuple(out[25, 25]) == (10, 20, 30)


def test_affine_warp_keeps_corner_mapping():
    img = np.zeros((100, 100, 3), np.uint8)
    img[:, :50] = (0, 255, 0)
    img[:, 50:] = (0, 0, 255)
    src = [[0, 0], [99, 0], [0, 99]]
    dst = [[0, 0], [199, 0], [0, 199]]
    out = warp_image(img, src, dst, (200, 200), 3)
    assert tuple(out[40, 80]) == (0, 255, 0)
    assert tuple(out[40, 120]) == (0, 0, 255)


def test_render_document_scales_page_and_fills_background():
    img = solid(120, 90, (10, 20, 30))
    src = [[0, 0], [119, 0], [119, 89], [0, 89]]
    dst = [[10, 10], [89, 10], [89, 59], [10, 59]]
    out, ew, eh = render_document(img, img, src, dst, 4, 100, 70, "original", (0, 0, 255))
    assert (ew, eh) == (int(100 * EXPORT_SCALE), int(70 * EXPORT_SCALE))
    assert out.shape[:2] == (eh, ew)
    assert tuple(out[5, 5]) == (0, 0, 255)
    assert tuple(out[eh // 2, ew // 2]) == (10, 20, 30)


def test_quad_overlap_ratio_identity_and_disjoint():
    a = [[0, 0], [100, 0], [100, 100], [0, 100]]
    assert quad_overlap_ratio(a, a) == pytest.approx(1.0, abs=1e-3)
    far = [[400, 400], [500, 400], [500, 500], [400, 500]]
    assert quad_overlap_ratio(a, far) == pytest.approx(0.0, abs=1e-3)
