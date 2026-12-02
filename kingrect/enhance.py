# -*- coding: utf-8 -*-
"""扫描增强：去阴影、纸面白平衡、对比度拉伸与色彩模式解析。"""


import cv2
import numpy as np

from .config import (COLOR_MODES, COLOR_RATIO_MIN, COLOR_SAT_MIN)


def _normalize_illumination(bgr):
    """估计纸面光照并做除法归一化，返回 float32 BGR。

    只提亮不压暗（增益下限 1），避免把原本正常的暗部继续压黑；
    增益上限 4，极端欠曝区域宁可留一点灰，也不放大噪点。
    """
    h, w = bgr.shape[:2]
    if h < 8 or w < 8:
        return bgr.astype(np.float32)
    f = max(1.0, max(h, w) / 900.0)
    sw, sh = max(1, int(w / f)), max(1, int(h / f))
    small = cv2.resize(bgr, (sw, sh), interpolation=cv2.INTER_AREA)
    gray = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)

    # 缩小后中值滤波估计纸面光照（速度快，且不受文字影响）
    k = max(3, min(31, (min(sw, sh) // 12) | 1))
    k = min(k, max(3, (min(sw, sh) // 2) * 2 - 1))
    bg = cv2.medianBlur(gray, k)
    bg = cv2.GaussianBlur(bg, (0, 0), max(1.0, min(sw, sh) / 60.0))
    bg = cv2.resize(bg, (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32)

    gain = np.clip(255.0 / np.maximum(bg, 8.0), 1.0, 4.0)
    return np.clip(bgr.astype(np.float32) * gain[:, :, None], 0, 255)


def _paper_white_balance(bgr_float):
    """按纸面颜色做白平衡，去掉灯光造成的偏黄 / 偏蓝。

    只统计足够亮的像素（纸面），取各通道 80 分位当作纸色；把最亮通道
    作为目标，其余通道按比例抬升。灰色纸面不受影响，彩色印章只是整体
    轻微校正色偏，不会被当成纸色抹掉。
    """
    h, w = bgr_float.shape[:2]
    if h < 8 or w < 8:
        return bgr_float
    f = max(1.0, max(h, w) / 640.0)
    sw, sh = max(1, int(w / f)), max(1, int(h / f))
    small = cv2.resize(bgr_float, (sw, sh), interpolation=cv2.INTER_AREA)
    flat = small.reshape(-1, 3)
    gray = flat.mean(axis=1)
    paper = flat[(gray > 150.0) & (gray < 254.0)]
    if paper.shape[0] < 200:
        return bgr_float
    base = np.percentile(paper, 80, axis=0)          # B, G, R
    target = float(base.max())
    if target < 1.0:
        return bgr_float
    gain = np.clip(target / np.maximum(base, 1.0), 0.72, 1.45)
    return np.clip(bgr_float * gain.reshape(1, 1, 3), 0, 255)


def _contrast_lut(gray_u8, black=16.0, white=234.0):
    """线性拉伸：纸面推到纯白，文字压黑。"""
    xs = np.arange(256, dtype=np.float32)
    lut = np.clip((xs - black) * (255.0 / max(1.0, white - black)), 0, 255)
    return cv2.LUT(gray_u8, lut.astype(np.uint8))


def _unsharp(bgr, amount=0.55, sigma=1.0):
    """轻量 USM 锐化，让文字边缘更实；不会产生明显白边。"""
    if bgr.size == 0:
        return bgr
    blur = cv2.GaussianBlur(bgr, (0, 0), sigma)
    return cv2.addWeighted(bgr, 1.0 + amount, blur, -amount, 0)


def scan_enhance(bgr):
    """黑白扫描：去阴影、纸面压白、文字压黑，保留印章等中间调。"""
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    h, w = gray.shape[:2]
    if h < 8 or w < 8:
        return cv2.cvtColor(gray, cv2.COLOR_GRAY2BGR)

    norm = _paper_white_balance(_normalize_illumination(bgr))
    norm_gray = cv2.cvtColor(np.clip(norm, 0, 255).astype(np.uint8),
                             cv2.COLOR_BGR2GRAY)
    # 用「原图亮度 × 增益」封顶，避免把印章等大面积深色内容一起提亮
    cap = np.clip(gray.astype(np.float32) * 1.75, 0, 255)
    out = np.minimum(norm_gray.astype(np.float32), cap).astype(np.uint8)
    out = _contrast_lut(out, 16.0, 232.0)
    out = _unsharp(out, 0.45, 1.0)
    return cv2.cvtColor(out, cv2.COLOR_GRAY2BGR)


def color_scan_enhance(bgr):
    """彩色扫描：去阴影 + 自动白平衡 + 纸面增白，保留印章 / 标注颜色。"""
    if bgr.shape[0] < 8 or bgr.shape[1] < 8:
        return bgr.copy()
    norm = _paper_white_balance(_normalize_illumination(bgr))
    out = np.clip(norm, 0, 255).astype(np.uint8)

    # 只在 L 通道拉伸明暗，避免直接压各通道造成偏色
    lab = cv2.cvtColor(out, cv2.COLOR_BGR2LAB)
    l, a, b = cv2.split(lab)
    l = _contrast_lut(l, 14.0, 238.0)
    # 轻微提升饱和度，让红色印章更接近原件
    a = np.clip((a.astype(np.float32) - 128.0) * 1.06 + 128.0, 0, 255).astype(np.uint8)
    b = np.clip((b.astype(np.float32) - 128.0) * 1.06 + 128.0, 0, 255).astype(np.uint8)
    out = cv2.cvtColor(cv2.merge([l, a, b]), cv2.COLOR_LAB2BGR)
    return _unsharp(out, 0.6, 1.0)


def color_content_ratio(bgr):
    """画面里「明显有颜色」的像素占比，用来判断智能模式该用彩色还是黑白。

    只看中间 84% 的区域：边角通常是桌面 / 背景，不应影响文档本身的判断。
    """
    h, w = bgr.shape[:2]
    if h < 8 or w < 8:
        return 0.0
    my, mx = int(h * 0.08), int(w * 0.08)
    if h - 2 * my >= 8 and w - 2 * mx >= 8:
        bgr = bgr[my:h - my, mx:w - mx]
        h, w = bgr.shape[:2]
    f = max(1.0, max(h, w) / 480.0)
    if f > 1.0:
        bgr = cv2.resize(bgr, (max(1, int(w / f)), max(1, int(h / f))),
                         interpolation=cv2.INTER_AREA)
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    sat, val = hsv[:, :, 1], hsv[:, :, 2]
    mask = (sat > COLOR_SAT_MIN) & (val > 35) & (val < 250)
    return float(mask.mean())


def resolve_color_mode(mode, bgr):
    """把界面上的色彩选项（兼容旧的 True/False）解析成实际增强方式。"""
    if mode is True:
        return "scan"
    if mode is False or mode is None:
        return "original"
    if mode not in COLOR_MODES:
        return "original"
    if mode == "auto":
        return "color_scan" if color_content_ratio(bgr) >= COLOR_RATIO_MIN else "scan"
    return mode


def apply_color_mode(bgr, mode):
    """按色彩模式处理校正结果；mode 可为 original/auto/color_scan/scan。"""
    mode = resolve_color_mode(mode, bgr)
    if mode == "color_scan":
        return color_scan_enhance(bgr)
    if mode == "scan":
        return scan_enhance(bgr)
    return bgr