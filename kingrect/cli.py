# -*- coding: utf-8 -*-
"""命令行模式：不启动界面，直接按点位批量校正、导出图片或 PDF。"""
import argparse
import os
import re
import sys
import tempfile

import cv2

from .config import (
    PAGE_AUTO,
    PAGE_PRESETS,
    bg_value_bgr,
    page_size_for_dims,
    paper_targets,
)
from .detection import detect_document_quad
from .geometry import order_quad_points, render_document
from .imageio import imread_unicode, imwrite_unicode, jpeg_with_limit, unique_path
from .ocr import write_searchable_pdf

IMAGE_EXTS = (".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff")


def parse_points(text):
    """把 "10,20 300,15 310,400 5,390" 解析成点列表，支持 3 或 4 个点。"""
    if not text:
        return None
    parts = [p for p in re.split(r"[;\s]+", text.strip()) if p]
    points = []
    for part in parts:
        xy = part.replace("，", ",").split(",")
        if len(xy) != 2:
            raise ValueError("点位格式应为 x,y：%r" % part)
        try:
            points.append([float(xy[0]), float(xy[1])])
        except ValueError:
            raise ValueError("点位不是数字：%r" % part)
    if len(points) not in (3, 4):
        raise ValueError("需要 3 个（仿射）或 4 个（透视）点，实际 %d 个" % len(points))
    if len(points) == 4:
        points = order_quad_points(points)
    return points


def _collect_inputs(raw):
    files = []
    for item in raw:
        if os.path.isdir(item):
            for name in sorted(os.listdir(item)):
                if name.lower().endswith(IMAGE_EXTS):
                    files.append(os.path.join(item, name))
        elif os.path.isfile(item):
            files.append(item)
        else:
            raise ValueError("找不到输入文件：%s" % item)
    if not files:
        raise ValueError("没有可处理的图片")
    return files


def _paper_name(name):
    if not name or name.lower() in ("auto", "original"):
        return PAGE_AUTO
    if name in PAGE_PRESETS or name == PAGE_AUTO:
        return name
    raise ValueError("未知纸张 %r，可选：%s" % (name, "、".join(list(PAGE_PRESETS) + [PAGE_AUTO])))


def build_parser():
    parser = argparse.ArgumentParser(
        prog="doc_rectify.py --cli",
        description="不打开界面，按点位把照片校正成平整页面，导出图片或 PDF。",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "示例：\n"
            "  doc_rectify.py --cli -i 合同.jpg -o 合同.pdf\n"
            "  doc_rectify.py --cli -i 扫描/ -o 输出/ --page \"A4 纵向\" --color scan\n"
            "  doc_rectify.py --cli -i a.jpg -i b.jpg -o 合并.pdf "
            "--points \"95,130 600,95 640,795 70,830\"\n"
        ),
    )
    parser.add_argument("-i", "--input", action="append", required=True, metavar="PATH",
                        help="图片文件或目录，可重复；目录会收下所有图片")
    parser.add_argument("-o", "--output", required=True, metavar="PATH",
                        help="输出：.jpg/.png 单图、.pdf 文档，或已存在的目录")
    parser.add_argument("-p", "--points", metavar='"x1,y1 x2,y2 ..."',
                        help="原图上的 3/4 个点；省略则逐张自动找边")
    parser.add_argument("--page", default="auto",
                        help="纸张：auto（按原图比例）或 A4 纵向 / A4 横向 / A4 纵向留白 / A4 横向留白 / 正方形")
    parser.add_argument("--color", default="original",
                        choices=("original", "auto", "color_scan", "scan"),
                        help="色彩模式，默认 original")
    parser.add_argument("--bg", default="白", help="背景色，预设名或 #RRGGBB")
    parser.add_argument("--max-kb", type=int, default=0,
                        help="JPEG 体积上限（KB），仅对图片输出有效")
    parser.add_argument("--no-text-layer", dest="text_layer", action="store_false",
                        help="生成 PDF 时不写 OCR 文字层")
    parser.add_argument("--quiet", action="store_true", help="只输出错误")
    return parser


def _render(path, src_points, args):
    img = imread_unicode(path)
    if img is None:
        raise ValueError("读不出图片：%s" % path)
    h, w = img.shape[:2]
    points = src_points or detect_document_quad(img)
    if points is None:
        raise ValueError("没找到文档边缘，请用 --points 指定：%s" % path)
    n = len(points)
    page_name = _paper_name(args.page)
    page_w, page_h = page_size_for_dims(page_name, w, h)
    dst = paper_targets(page_w, page_h, points, page_name)
    out, _, _ = render_document(img, img, points, dst, n, page_w, page_h,
                                args.color, bg_value_bgr(args.bg))
    return out


def _write_image(img, out_path, max_kb):
    if max_kb and out_path.lower().endswith((".jpg", ".jpeg")):
        data, _, _ = jpeg_with_limit(img, max_kb * 1024)
        with open(out_path, "wb") as fh:
            fh.write(data)
        return
    if not imwrite_unicode(out_path, img):
        raise ValueError("写出图片失败：%s" % out_path)


def run(args):
    inputs = _collect_inputs(args.input)
    src_points = parse_points(args.points)
    out = args.output
    lower = out.lower()
    pdf_out = lower.endswith(".pdf") and not os.path.isdir(out)
    image_out = lower.endswith(IMAGE_EXTS) and not os.path.isdir(out)
    out_is_dir = not (pdf_out or image_out)
    if out_is_dir:
        os.makedirs(out, exist_ok=True)

    if not out_is_dir and not pdf_out and len(inputs) > 1:
        raise ValueError("多张输入请把 --output 指定为目录，或输出为 .pdf")

    rendered = []
    temp_dir = None
    try:
        for path in inputs:
            img = _render(path, src_points, args)
            stem = os.path.splitext(os.path.basename(path))[0]
            if pdf_out:
                if temp_dir is None:
                    temp_dir = tempfile.mkdtemp(prefix="kingrect_")
                tmp = os.path.join(temp_dir, "%04d.png" % len(rendered))
                if not imwrite_unicode(tmp, img):
                    raise ValueError("写临时页失败：%s" % path)
                rendered.append((tmp, stem))
            else:
                if out_is_dir:
                    target = unique_path(out, stem, ".jpg", suffix="_校正")
                else:
                    target = out
                _write_image(img, target, args.max_kb)
                if not args.quiet:
                    print("%s -> %s" % (path, target))

        if pdf_out:
            pages = [p for p, _ in rendered]
            text_layer = args.text_layer
            try:
                write_searchable_pdf(pages, out, text_layer=text_layer)
            except RuntimeError as exc:
                if not text_layer or "OCR" not in str(exc):
                    raise
                if not args.quiet:
                    print("提示：OCR 组件不可用，改为无文字层 PDF（%s）" % exc, file=sys.stderr)
                write_searchable_pdf(pages, out, text_layer=False)
            if not args.quiet:
                print("已写入 %s（%d 页）" % (out, len(pages)))
    finally:
        if temp_dir:
            for name in os.listdir(temp_dir):
                try:
                    os.unlink(os.path.join(temp_dir, name))
                except OSError:
                    pass
            try:
                os.rmdir(temp_dir)
            except OSError:
                pass
    return 0


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ValueError, OSError, cv2.error) as exc:
        print("出错：%s" % exc, file=sys.stderr)
        return 1
