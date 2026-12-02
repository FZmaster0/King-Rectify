# -*- coding: utf-8 -*-
"""控制点整理、变换矩阵与像素重采样：纯 numpy / OpenCV，无 GUI 依赖。"""

import math

import cv2
import numpy as np

from .config import (EXPORT_SCALE)
from .enhance import (apply_color_mode)


def polygon_area(pts):
    """多边形面积（pt 为 N×2 的 float32 数组）。"""
    p = np.asarray(pts, dtype=np.float32).reshape(-1, 1, 2)
    return abs(float(cv2.contourArea(p)))


def _paint_uncovered(out, dst, n, fill):
    """把目标点范围之外（没有图像覆盖）的区域填成背景色。

    warp 会把目标点之外的原图内容也带进输出，所以必须按覆盖区盖回去。
    透射模式下覆盖区就是 4 个目标点围成的四边形；仿射模式下 3 个点确定的
    是一个平行四边形（第四个角 = 点2 + 点3 − 点1），不能按三角形填。
    """
    p = np.asarray(dst, dtype=np.float32)
    poly = np.stack([p[0], p[1], p[1] + p[2] - p[0], p[2]]) if n == 3 else p
    mask = np.zeros(out.shape[:2], dtype=np.uint8)
    cv2.fillPoly(mask, [np.int32(np.round(poly))], 255)
    out[mask == 0] = fill
    return out


def _segments_intersect(a, b, c, d):
    def cross(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])

    d1, d2 = cross(c, d, a), cross(c, d, b)
    d3, d4 = cross(a, b, c), cross(a, b, d)
    return d1 * d2 < 0 and d3 * d4 < 0


def quad_self_intersects(pts):
    """4 个点是否围成了「交叉」的形状（点序错了）。"""
    if len(pts) != 4:
        return False
    p = [(float(q[0]), float(q[1])) for q in pts]
    return (_segments_intersect(p[0], p[1], p[2], p[3]) or
            _segments_intersect(p[1], p[2], p[3], p[0]))


def order_quad_points(pts):
    """把 4 个点整理成 左上 → 右上 → 右下 → 左下 的顺时针顺序，返回 list。"""
    p = np.asarray(pts, dtype=np.float32).reshape(-1, 2)
    if len(p) != 4:
        return [[float(x), float(y)] for x, y in p]
    cx, cy = float(p[:, 0].mean()), float(p[:, 1].mean())
    order = sorted(range(len(p)), key=lambda i: math.atan2(p[i, 1] - cy, p[i, 0] - cx))
    p = p[order]
    k = int(np.argmin(p[:, 0] + p[:, 1]))
    p = np.roll(p, -k, axis=0)
    return [[float(x), float(y)] for x, y in p]


def _order_quad(pts):
    """整理成 左上 → 右上 → 右下 → 左下 的顺时针顺序（自动识别用，返回数组）。"""
    return np.asarray(order_quad_points(pts), dtype=np.float32)


def quad_overlap_ratio(a, b):
    """两个四边形的重合度（交并比）；任一不是凸四边形时返回 1.0（不做判断）。"""
    pa = np.asarray(order_quad_points(a), dtype=np.float32)
    pb = np.asarray(order_quad_points(b), dtype=np.float32)
    if len(pa) != 4 or len(pb) != 4:
        return 1.0
    if not cv2.isContourConvex(pa) or not cv2.isContourConvex(pb):
        return 1.0
    inter, _ = cv2.intersectConvexConvex(pa, pb)
    union = polygon_area(pa) + polygon_area(pb) - float(inter)
    if union <= 0:
        return 1.0
    return max(0.0, min(1.0, float(inter) / union))


def _quad_score(quad, iw, ih):
    """给候选四边形打分（面积占比），不合格返回 -1。"""
    p = np.asarray(quad, dtype=np.float32).reshape(4, 2)
    ratio = polygon_area(p) / float(iw * ih)
    if ratio < 0.08 or ratio > 0.985:
        return -1.0
    if not cv2.isContourConvex(p):
        return -1.0
    sides = [float(np.linalg.norm(p[i] - p[(i + 1) % 4])) for i in range(4)]
    if min(sides) < 0.12 * max(sides):
        return -1.0
    # 四条边几乎贴着画面时，说明没找到真正的文档边界
    if (p[:, 0].max() - p[:, 0].min() > 0.985 * iw and
            p[:, 1].max() - p[:, 1].min() > 0.985 * ih):
        return -1.0
    return ratio


def _bilinear(img, xs, ys):
    h, w = img.shape[:2]
    xs = np.clip(xs, 0.0, w - 1.001)
    ys = np.clip(ys, 0.0, h - 1.001)
    x0 = np.floor(xs).astype(np.int32)
    y0 = np.floor(ys).astype(np.int32)
    x1 = np.minimum(x0 + 1, w - 1)
    y1 = np.minimum(y0 + 1, h - 1)
    fx, fy = xs - x0, ys - y0
    return (img[y0, x0] * (1 - fx) * (1 - fy) + img[y0, x1] * fx * (1 - fy) +
            img[y1, x0] * (1 - fx) * fy + img[y1, x1] * fx * fy)


def build_transform(src, dst, n):
    """根据点数返回变换矩阵（3 点仿射 / 4 点透射）。"""
    s = np.asarray(src, dtype=np.float32)
    d = np.asarray(dst, dtype=np.float32)
    if n == 3:
        return cv2.getAffineTransform(s, d)
    return cv2.getPerspectiveTransform(s, d)


def warp_image(img, src, dst, size, n, interpolation=cv2.INTER_LINEAR,
               fill=(255, 255, 255)):
    """把 img 中 src 指定的区域映射到 dst 指定的位置，输出 size=(w, h)。

    fill 是输出图里没有被图像覆盖的区域的填充色（BGR）。
    """
    M = build_transform(src, dst, n)
    if n == 3:
        return cv2.warpAffine(
            img, M, size, flags=interpolation,
            borderMode=cv2.BORDER_CONSTANT, borderValue=fill)
    return cv2.warpPerspective(
        img, M, size, flags=interpolation,
        borderMode=cv2.BORDER_CONSTANT, borderValue=fill)


def render_document(img_small, img_full, src, dst, n, page_w, page_h, scan, fill):
    """按纸面逻辑尺寸生成原分辨率校正图，返回 (BGR, 输出宽, 输出高)。

    src 为预览图坐标，dst 为纸面逻辑坐标；scan 是色彩模式名，也兼容
    旧版的 True（黑白扫描）/ False（原色）。导出结果和批量处理共用这里，
    保证两条路径产出的图像完全一致。
    """
    ew = max(1, int(round(page_w * EXPORT_SCALE)))
    eh = max(1, int(round(page_h * EXPORT_SCALE)))
    fx = img_full.shape[1] / float(img_small.shape[1])
    fy = img_full.shape[0] / float(img_small.shape[0])
    s = np.asarray(src, dtype=np.float32) * np.asarray([fx, fy], np.float32)
    d = np.asarray(dst, dtype=np.float32) * EXPORT_SCALE
    out = warp_image(img_full, s, d, (ew, eh), n, interpolation=cv2.INTER_CUBIC)
    out = apply_color_mode(out, scan)
    out = _paint_uncovered(out, d, n, fill)
    return out, ew, eh