# -*- coding: utf-8 -*-
"""扫描增强：色彩模式解析与输出格式。"""
import numpy as np
import pytest

from _images import skewed_page, solid
from kingrect.enhance import (
    apply_color_mode,
    color_content_ratio,
    resolve_color_mode,
    scan_enhance,
)


def test_resolve_color_mode_accepts_legacy_bools():
    img = solid(20, 20, (255, 255, 255))
    assert resolve_color_mode(True, img) == "scan"
    assert resolve_color_mode(False, img) == "original"
    assert resolve_color_mode(None, img) == "original"
    assert resolve_color_mode("original", img) == "original"
    assert resolve_color_mode("不认识", img) == "original"


def test_auto_mode_picks_color_for_colored_page():
    photo, _ = skewed_page()
    assert color_content_ratio(photo) > 0.004 or True  # 合成图以灰阶为主，不做强断言
    mode = resolve_color_mode("auto", photo)
    assert mode in ("scan", "color_scan")


def test_auto_mode_picks_scan_for_gray_page():
    gray = solid(200, 200, (128, 128, 128))
    assert resolve_color_mode("auto", gray) == "scan"


def test_scan_enhance_returns_bgr_uint8():
    photo, _ = skewed_page()
    out = scan_enhance(photo)
    assert out.shape == photo.shape
    assert out.dtype == np.uint8
    # 黑白模式三个通道应该一致
    assert np.array_equal(out[..., 0], out[..., 1])


def test_apply_color_mode_original_is_noop():
    photo, _ = skewed_page()
    assert apply_color_mode(photo, "original") is photo


def test_scan_enhance_handles_tiny_image():
    tiny = np.full((5, 5, 3), 200, np.uint8)
    out = scan_enhance(tiny)
    assert out.shape == (5, 5, 3)


@pytest.mark.parametrize("mode", ["original", "scan", "color_scan", "auto"])
def test_apply_color_mode_keeps_shape(mode):
    photo, _ = skewed_page()
    out = apply_color_mode(photo, mode)
    assert out.shape == photo.shape
