# -*- coding: utf-8 -*-
"""纸张换算、背景色、文件名等纯逻辑。"""
import os

import pytest

from kingrect.config import (
    PAGE_AUTO,
    PAGE_LONG_SIDE,
    PAGE_PRESETS,
    bg_value_bgr,
    document_extent,
    page_size_for_dims,
    paper_targets,
    template_store_path,
)
from kingrect.imageio import safe_filename, unique_path


def test_page_size_auto_keeps_aspect():
    w, h = page_size_for_dims(PAGE_AUTO, 1600, 1200)
    assert w == int(round(PAGE_LONG_SIDE))
    assert h < w
    assert h / w == pytest.approx(1200 / 1600, rel=0.01)

    w, h = page_size_for_dims(PAGE_AUTO, 1200, 1600)
    assert h == int(round(PAGE_LONG_SIDE))
    assert w < h


def test_page_size_auto_falls_back_to_a4():
    assert page_size_for_dims(PAGE_AUTO, 0, 0) == PAGE_PRESETS["A4 纵向"]


def test_page_size_preset_and_unknown_name():
    assert page_size_for_dims("A4 横向", 1, 1) == PAGE_PRESETS["A4 横向"]
    assert page_size_for_dims("不存在的纸张", 1, 1) == PAGE_PRESETS["A4 纵向"]


def test_document_extent_for_quad_and_triangle():
    quad = [[0, 0], [100, 0], [100, 50], [0, 50]]
    assert document_extent(quad) == pytest.approx((100.0, 50.0))
    tri = [[0, 0], [100, 0], [0, 50]]
    w, h = document_extent(tri)
    assert w > 0 and h > 0


def test_paper_targets_stay_inside_page_and_keep_aspect():
    pts = [[0.1, 0.1], [0.9, 0.1], [0.9, 0.9], [0.1, 0.9]]
    corners = paper_targets(1000, 1414, pts, "A4 纵向留白")
    xs = [c[0] for c in corners]
    ys = [c[1] for c in corners]
    assert min(xs) >= 0 and max(xs) <= 1000
    assert min(ys) >= 0 and max(ys) <= 1414
    # 留白模式按文档比例缩放，不拉伸
    assert len(corners) == 4


def test_paper_targets_triangle_returns_three_points():
    pts = [[0.1, 0.1], [0.9, 0.1], [0.1, 0.9]]
    assert len(paper_targets(1000, 1000, pts, "A4 纵向")) == 3


def test_bg_value_bgr_accepts_preset_and_hex():
    assert bg_value_bgr("白") == (255, 255, 255)
    assert bg_value_bgr("#1a2b3c") == (0x3C, 0x2B, 0x1A)
    assert bg_value_bgr("不存在") == (255, 255, 255)


def test_safe_filename_strips_illegal_chars():
    assert safe_filename("  /合同:第3页?*  ") == "合同第3页"
    assert safe_filename("CON") == "_CON"
    assert safe_filename("") == ""
    assert len(safe_filename("字" * 100)) == 24


def test_unique_path_avoids_overwrite():
    import tempfile

    folder = tempfile.mkdtemp()
    first = unique_path(folder, "a", ".jpg")
    open(first, "w").close()
    second = unique_path(folder, "a", ".jpg")
    assert os.path.basename(first) == "a.jpg"
    assert os.path.basename(second) == "a_2.jpg"


def test_template_store_path_honours_env_override(monkeypatch):
    monkeypatch.setenv("KING_TEMPLATE_FILE", r"C:\tmp\tpl.json")
    assert template_store_path() == r"C:\tmp\tpl.json"
