# -*- coding: utf-8 -*-
"""供其他 Python 程序调用的入口：不涉及界面，也不需要 OCR。"""
from .config import PAGE_AUTO, bg_value_bgr, page_size_for_dims, paper_targets
from .detection import detect_document_quad
from .geometry import order_quad_points, render_document
from .imageio import imread_unicode, imwrite_unicode

__all__ = ["rectify", "rectify_file"]


def rectify(image, points=None, page=PAGE_AUTO, color="original", background="白"):
    """把斜拍的页面校正成平整图像。

    image     BGR 的 numpy 数组，或图片路径
    points    原图上的 3/4 个点（[[x, y], ...]）；省略则自动找边
    page      纸张：``auto`` / ``A4 纵向`` / ``A4 横向`` / ``A4 纵向留白`` /
              ``A4 横向留白`` / ``正方形``
    color     ``original`` / ``auto`` / ``color_scan`` / ``scan``
    background 背景色，预设名或 ``#RRGGBB``

    返回 (BGR 图像, 宽, 高)。找不到文档边缘时抛 ``ValueError``。
    """
    if isinstance(image, str):
        img = imread_unicode(image)
        if img is None:
            raise ValueError("读不出图片：%s" % image)
    else:
        img = image

    pts = detect_document_quad(img) if points is None else points
    if pts is None:
        raise ValueError("没找到文档边缘，请用 points 指定四个角")
    pts = [[float(x), float(y)] for x, y in pts]
    if len(pts) == 4:
        pts = order_quad_points(pts)

    if not page or str(page).lower() in ("auto", "original"):
        page = PAGE_AUTO

    h, w = img.shape[:2]
    page_w, page_h = page_size_for_dims(page, w, h)
    dst = paper_targets(page_w, page_h, pts, page)
    out, out_w, out_h = render_document(img, img, pts, dst, len(pts),
                                        page_w, page_h, color,
                                        bg_value_bgr(background))
    return out, out_w, out_h


def rectify_file(src, dst, **kwargs):
    """校正一张图并写盘，格式由 dst 的扩展名决定。返回写出后的路径。"""
    out, _, _ = rectify(src, **kwargs)
    if not imwrite_unicode(dst, out):
        raise ValueError("写出图片失败：%s" % dst)
    return dst
