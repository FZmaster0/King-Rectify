# -*- coding: utf-8 -*-
"""自动找边：边缘、亮区、纸面三路候选，挑面积与形状合理的四边形。"""


import cv2
import numpy as np

from .geometry import (_bilinear, _order_quad, _quad_score)


def _edge_support(quad, mag, n=110, r=2.0):
    """候选四边形的四条边与图像强梯度线的贴合程度。

    真实纸张边缘沿整条边都有梯度；若只是把两个不相干的点连起来，
    大部分采样会落在纯白纸上，梯度接近 0。返回四条边中位数的最小值。
    """
    p = np.asarray(quad, dtype=np.float32).reshape(4, 2)
    ts = np.linspace(0.05, 0.95, n)
    per_edge = []
    for i in range(4):
        a, b = p[i], p[(i + 1) % 4]
        d = b - a
        length = float(np.linalg.norm(d))
        if length < 8:
            return 0.0
        nx, ny = -d[1] / length, d[0] / length
        best = np.zeros(n, dtype=np.float32)
        for off in (-r, -r * 0.5, 0.0, r * 0.5, r):
            best = np.maximum(best, _bilinear(
                mag, a[0] + d[0] * ts + nx * off, a[1] + d[1] * ts + ny * off))
        per_edge.append(float(np.median(best)))
    return min(per_edge)


def _border_is_paper(bgr):
    """画面最外圈是否基本是纸张（用于判断图片本身是否已经是整页）。"""
    h, w = bgr.shape[:2]
    t = max(2, int(round(min(h, w) * 0.015)))
    ring = np.concatenate([bgr[:t].reshape(-1, 3), bgr[-t:].reshape(-1, 3),
                           bgr[:, :t].reshape(-1, 3), bgr[:, -t:].reshape(-1, 3)])
    hsv = cv2.cvtColor(ring.reshape(-1, 1, 3), cv2.COLOR_BGR2HSV).reshape(-1, 3)
    paper = (hsv[:, 2] > 170) & (hsv[:, 1] < 70)
    return float(paper.mean()) > 0.7


def detect_document_quad(bgr):
    """在图中寻找最大的四边形（文档边缘），返回 4×2 的 float32 点或 None。

    三路候选：Canny 边缘、Otsu 亮区、低饱和度纸面区域，取面积最大且形状
    合理的四边形。识别不到时返回 None，由界面退回手工选点。
    """
    h, w = bgr.shape[:2]
    if h < 40 or w < 40:
        return None
    scale = min(1.0, 900.0 / float(max(h, w)))
    if scale < 1.0:
        small = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))),
                           interpolation=cv2.INTER_AREA)
    else:
        small = bgr
    ih, iw = small.shape[:2]
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (5, 5), 0)

    masks = []
    # 边缘：一组自适应阈值 + 一组低阈值（纸和桌面都很亮时只有阴影边缘可辨）
    v = float(np.median(gray))
    for lo, hi in ((int(max(40, 0.6 * v)), int(min(240, 1.4 * v))), (15, 45), (30, 90)):
        if lo >= hi:
            continue
        e = cv2.Canny(gray, lo, hi)
        masks.append(cv2.dilate(e, np.ones((3, 3), np.uint8), iterations=2))

    _, bright = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    masks.append(bright)

    hsv = cv2.cvtColor(small, cv2.COLOR_BGR2HSV)
    masks.append(cv2.inRange(hsv, (0, 0, 80), (180, 110, 255)))

    cands = []
    close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 5))
    close_k7 = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    open_k = np.ones((3, 3), np.uint8)
    for mask in masks:
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_k7)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_k)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_k)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        cnt = max(cnts, key=cv2.contourArea)
        peri = cv2.arcLength(cnt, True)
        if peri <= 0:
            continue
        for eps in (0.02, 0.03, 0.05):
            approx = cv2.approxPolyDP(cnt, eps * peri, True)
            if len(approx) == 4:
                cands.append(approx.reshape(4, 2).astype(np.float32))
                break

    gx = cv2.Sobel(gray, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(gray, cv2.CV_32F, 0, 1, ksize=3)
    mag = cv2.magnitude(gx, gy)

    best, best_score = None, 0.0
    for c in cands:
        sc = _quad_score(c, iw, ih)
        if sc <= best_score:
            continue
        # 边必须真的压在图像梯度线上，否则只是把画面里的两个点硬连起来
        if _edge_support(c, mag) < 15.0:
            continue
        best, best_score = c, sc

    if best is not None:
        # 找到的边本身几乎贴着画面四边，且外圈是纸：这多半是扫描件里印的
        # 内框（页码框/装订线），整幅图才是纸面，直接用画面四角
        p = np.asarray(best, dtype=np.float32)
        m = 0.04
        near_frame = (p[:, 0].min() < iw * m and p[:, 0].max() > iw * (1 - m) and
                      p[:, 1].min() < ih * m and p[:, 1].max() > ih * (1 - m))
        if near_frame and _border_is_paper(small):
            best = None

    if best is not None:
        quad = _order_quad(best)
    elif _border_is_paper(small):
        # 纸张铺满整个画面（已是扫描/裁切好的整页），四角就是画面四角
        quad = np.asarray([[0.0, 0.0], [iw - 1.0, 0.0],
                           [iw - 1.0, ih - 1.0], [0.0, ih - 1.0]], np.float32)
    else:
        return None
    if scale < 1.0:
        quad = quad / float(scale)
    return quad


def detect_page_on_white(bgr):
    """在纯白底输出图上找纸面四边形（学习模板用）。

    拍照原图的纸面有时和白底非常接近，普通找边会把整幅图当成纸。
    这里只在画面最外圈基本是纯白时启用，用「比白底稍暗」的区域
    取凸包再逼近成四边形，能抓住斜放、浅灰的纸面。
    """
    h, w = bgr.shape[:2]
    if h < 40 or w < 40:
        return None
    t = max(2, int(round(min(h, w) * 0.015)))
    ring = np.concatenate([bgr[:t].reshape(-1, 3), bgr[-t:].reshape(-1, 3),
                           bgr[:, :t].reshape(-1, 3), bgr[:, -t:].reshape(-1, 3)])
    ring_gray = cv2.cvtColor(ring.reshape(-1, 1, 3),
                             cv2.COLOR_BGR2GRAY).reshape(-1)
    if float((ring_gray > 250).mean()) < 0.8:
        return None

    scale = min(1.0, 900.0 / float(max(h, w)))
    if scale < 1.0:
        small = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))),
                           interpolation=cv2.INTER_AREA)
    else:
        small = bgr
    ih, iw = small.shape[:2]
    gray = cv2.GaussianBlur(cv2.cvtColor(small, cv2.COLOR_BGR2GRAY), (3, 3), 0)
    close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))

    best, best_area = None, 0.0
    for th in (250, 245, 240, 235, 230, 225, 220, 215, 210, 200):
        _, mask = cv2.threshold(gray, th, 255, cv2.THRESH_BINARY_INV)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_k)
        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
        if not cnts:
            continue
        cnt = max(cnts, key=cv2.contourArea)
        area = float(cv2.contourArea(cnt)) / float(iw * ih)
        if area < 0.08 or area > 0.90:
            continue
        hull = cv2.convexHull(cnt)
        peri = cv2.arcLength(hull, True)
        if peri <= 0:
            continue
        quad = None
        for eps in (0.02, 0.03, 0.04, 0.05, 0.06):
            approx = cv2.approxPolyDP(hull, eps * peri, True)
            if len(approx) == 4:
                quad = approx.reshape(4, 2).astype(np.float32)
                break
        if quad is None or not cv2.isContourConvex(quad):
            continue
        sides = [float(np.linalg.norm(quad[i] - quad[(i + 1) % 4]))
                 for i in range(4)]
        if min(sides) < 0.08 * max(sides):
            continue
        if area > best_area:
            best, best_area = quad, area

    if best is None:
        return None
    if scale < 1.0:
        best = best / float(scale)
    return _order_quad(best)


def detect_page_on_flat(bgr):
    """在纯色 / 近似纯色背景上找纸面四边形。

    有些模板输出是「斜纸面拍在黑底、蓝底上」，白底检测会被外圈不是白色
    直接挡掉。这里用画面外圈的中位色当背景色，取与背景差异明显的最大
    区域，白底、黑底、彩色底都能用。
    """
    h, w = bgr.shape[:2]
    if h < 40 or w < 40:
        return None
    t = max(2, int(round(min(h, w) * 0.02)))
    ring = np.concatenate([bgr[:t].reshape(-1, 3), bgr[-t:].reshape(-1, 3),
                           bgr[:, :t].reshape(-1, 3), bgr[:, -t:].reshape(-1, 3)])
    ring = ring.astype(np.int16)
    bg = np.median(ring, axis=0)
    # 外圈本身就很花，说明不是「纸放在纯色底上」，交给普通找边
    if float(np.median(np.abs(ring - bg).max(axis=1))) > 30:
        return None

    scale = min(1.0, 900.0 / float(max(h, w)))
    if scale < 1.0:
        small = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))),
                           interpolation=cv2.INTER_AREA)
    else:
        small = bgr
    ih, iw = small.shape[:2]
    diff = np.abs(small.astype(np.int16) - bg).max(axis=2)
    mask = (diff > 22).astype(np.uint8) * 255
    close_k = cv2.getStructuringElement(cv2.MORPH_RECT, (7, 7))
    open_k = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, close_k)
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, open_k)
    cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not cnts:
        return None
    cnt = max(cnts, key=cv2.contourArea)
    area = float(cv2.contourArea(cnt)) / float(iw * ih)
    if area < 0.05 or area > 0.95:
        return None
    hull = cv2.convexHull(cnt)
    peri = cv2.arcLength(hull, True)
    if peri <= 0:
        return None
    quad = None
    for eps in (0.01, 0.02, 0.03, 0.04, 0.05, 0.06):
        approx = cv2.approxPolyDP(hull, eps * peri, True)
        if len(approx) == 4:
            quad = approx.reshape(4, 2).astype(np.float32)
            break
    if quad is None or not cv2.isContourConvex(quad):
        # 手写页边缘可能被文字打断，退一步用最小外接旋转矩形
        box = cv2.boxPoints(cv2.minAreaRect(cnt)).astype(np.float32)
        quad = box
    sides = [float(np.linalg.norm(quad[i] - quad[(i + 1) % 4]))
             for i in range(4)]
    if min(sides) < 0.08 * max(sides):
        return None
    if scale < 1.0:
        quad = quad / float(scale)
    return _order_quad(quad)


def region_contrast(bgr, quad):
    """纸面内部与外部背景的颜色差，用来区分「纸放在底上」和「整幅就是纸」。"""
    h, w = bgr.shape[:2]
    if h < 40 or w < 40:
        return 0.0
    scale = min(1.0, 500.0 / float(max(h, w)))
    if scale < 1.0:
        small = cv2.resize(bgr, (max(1, int(w * scale)), max(1, int(h * scale))),
                           interpolation=cv2.INTER_AREA)
    else:
        small = bgr
    sh, sw = small.shape[:2]
    pts = np.asarray(quad, np.float32) * scale
    mask = np.zeros((sh, sw), np.uint8)
    cv2.fillPoly(mask, [np.int32(np.round(pts))], 255)
    inside = small[mask > 0]
    outside = small[mask == 0]
    if inside.size == 0 or outside.size == 0:
        return 0.0
    mi = np.median(inside.reshape(-1, 3), axis=0)
    mo = np.median(outside.reshape(-1, 3), axis=0)
    return float(np.abs(mi - mo).max())