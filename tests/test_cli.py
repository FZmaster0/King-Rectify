# -*- coding: utf-8 -*-
"""命令行模式：点位解析、图片与 PDF 输出、错误处理。"""
import os

import pytest

from _images import skewed_page
from kingrect.cli import main, parse_points


def _write_sample(tmp_path, name="page.jpg"):
    photo, quad = skewed_page()
    import cv2

    path = os.path.join(str(tmp_path), name)
    ok, buf = cv2.imencode(".jpg", photo, [cv2.IMWRITE_JPEG_QUALITY, 88])
    assert ok
    with open(path, "wb") as fh:
        fh.write(buf.tobytes())
    return path, quad


def test_parse_points_accepts_commas_and_spaces():
    pts = parse_points("10,20 300,15 310,400 5,390")
    assert len(pts) == 4
    assert pts[0] == [pytest.approx(10.0), pytest.approx(20.0)]


def test_parse_points_orders_quad_clockwise():
    pts = parse_points("310,400;10,20;300,15;5,390")
    assert pts == [[pytest.approx(10), pytest.approx(20)],
                   [pytest.approx(300), pytest.approx(15)],
                   [pytest.approx(310), pytest.approx(400)],
                   [pytest.approx(5), pytest.approx(390)]]


def test_parse_points_accepts_three_points():
    assert len(parse_points("0,0 100,0 0,100")) == 3


def test_parse_points_rejects_bad_input():
    with pytest.raises(ValueError):
        parse_points("10,20 30")
    with pytest.raises(ValueError):
        parse_points("1,2 3,4")
    with pytest.raises(ValueError):
        parse_points("a,b c,d e,f")


def test_cli_converts_single_image(tmp_path):
    src, _ = _write_sample(tmp_path)
    out = os.path.join(str(tmp_path), "out.jpg")
    assert main(["-i", src, "-o", out, "--page", "A4 纵向", "--quiet"]) == 0
    assert os.path.isfile(out)
    assert os.path.getsize(out) > 1000


def test_cli_auto_detects_and_writes_pdf(tmp_path):
    src, _ = _write_sample(tmp_path)
    out = os.path.join(str(tmp_path), "out.pdf")
    assert main(["-i", src, "-o", out, "--page", "A4 纵向",
                 "--no-text-layer", "--quiet"]) == 0
    with open(out, "rb") as fh:
        assert fh.read(5) == b"%PDF-"


def test_cli_batch_directory_output(tmp_path):
    src1, _ = _write_sample(tmp_path, "a.jpg")
    src2, _ = _write_sample(tmp_path, "b.jpg")
    out_dir = os.path.join(str(tmp_path), "out")
    assert main(["-i", src1, "-i", src2, "-o", out_dir,
                 "--page", "A4 纵向", "--quiet"]) == 0
    names = sorted(os.listdir(out_dir))
    assert names == ["a_校正.jpg", "b_校正.jpg"]


def test_cli_merges_multiple_images_into_one_pdf(tmp_path):
    src1, _ = _write_sample(tmp_path, "a.jpg")
    src2, _ = _write_sample(tmp_path, "b.jpg")
    out = os.path.join(str(tmp_path), "merged.pdf")
    assert main(["-i", src1, "-i", src2, "-o", out,
                 "--page", "A4 纵向", "--no-text-layer", "--quiet"]) == 0
    assert os.path.getsize(out) > 5000


def test_cli_reports_missing_input(tmp_path):
    out = os.path.join(str(tmp_path), "out.jpg")
    assert main(["-i", os.path.join(str(tmp_path), "nope.jpg"), "-o", out]) == 1


def test_cli_rejects_multiple_inputs_with_single_image_output(tmp_path):
    src1, _ = _write_sample(tmp_path, "a.jpg")
    src2, _ = _write_sample(tmp_path, "b.jpg")
    out = os.path.join(str(tmp_path), "one.jpg")
    assert main(["-i", src1, "-i", src2, "-o", out]) == 1


def test_cli_explicit_points_are_used(tmp_path):
    src, quad = _write_sample(tmp_path)
    out = os.path.join(str(tmp_path), "p.jpg")
    pts = " ".join("%.0f,%.0f" % (x, y) for x, y in quad)
    assert main(["-i", src, "-o", out, "--page", "A4 纵向",
                 "--points", pts, "--quiet"]) == 0
    assert os.path.isfile(out)
