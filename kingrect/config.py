# -*- coding: utf-8 -*-
"""常量、纸张换算与模板路径：不依赖 GUI，可单独测试。"""

import os

import numpy as np


PREVIEW_MAX = 1600          # 左侧预览图最长边（像素），兼顾清晰度与拖动流畅度


HIT_RADIUS = 14             # 鼠标命中控制点的半径（屏幕像素）


EXPORT_SCALE = 2.0          # 导出分辨率 = 纸面逻辑尺寸 × 该倍数


PDF_DPI = 242.0             # 导出图写入 PDF 的等效分辨率（A4 长边 1414 × 2 / 11.69in）


IMAGE_FILE_TYPES = "*.jpg *.jpeg *.png *.bmp *.webp *.tif *.tiff"


BATCH_THUMB = 132           # 批量选图窗口里的缩略图最长边


BATCH_COLS = 4              # 缩略图每行个数


LOUPE_VIEW = 132            # 取点放大镜的显示边长（屏幕像素，再乘 DPI 缩放）


LOUPE_PICK = 44             # 放大镜取样的图像边长（预览图坐标）


NUDGE_COMMIT_MS = 700       # 方向键连续微调后，停顿多久合并成一步历史


PAGE_PRESETS = {
    "A4 纵向": (1000, 1414),
    "A4 纵向留白": (1000, 1414),
    "A4 横向留白": (1414, 1000),
    "A4 横向": (1414, 1000),
    "正方形": (1200, 1200),
}


PAGE_AUTO = "按原图比例"

# 界面标题、PDF 元数据与安装包共用的版本号
APP_VERSION = "1.2"


PAGE_LONG_SIDE = 1414.0


PAGE_TEMPLATE = "模板比例"

# 没导入图片时，左侧仍提供一块虚拟画布，方便先设好相对位点供批量套用
SRC_PLACEHOLDER_W, SRC_PLACEHOLDER_H = 1200, 1600


def document_extent(points):
    p = np.asarray(points, dtype=np.float64)
    if len(p) == 3:
        return np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[2] - p[0])
    sides = np.linalg.norm(np.roll(p, -1, axis=0) - p, axis=1)
    return (sides[0] + sides[2]) / 2, (sides[1] + sides[3]) / 2


def paper_targets(w, h, points, paper):
    width, height = w, h
    if paper.endswith("留白"):
        dw, dh = document_extent(points)
        factor = min(w / max(dw, 1), h / max(dh, 1))
        width, height = dw * factor, dh * factor
    x, y = (w - width) / 2, (h - height) / 2
    corners = [[x, y], [x + width, y], [x + width, y + height], [x, y + height]]
    return corners if len(points) == 4 else [corners[i] for i in (0, 1, 3)]


def page_size_for_dims(name, w, h):
    """按纸张选项和图像宽高算出纸面逻辑尺寸 (w, h)。

    name 为 PAGE_AUTO 时按原图比例推算；w / h 为 0 时退回 A4 纵向。
    """
    if name == PAGE_AUTO:
        if not w or not h:
            return PAGE_PRESETS["A4 纵向"]
        if w >= h:
            return (int(round(PAGE_LONG_SIDE)),
                    max(1, int(round(PAGE_LONG_SIDE * h / float(w)))))
        return (max(1, int(round(PAGE_LONG_SIDE * w / float(h)))),
                int(round(PAGE_LONG_SIDE)))
    return PAGE_PRESETS.get(name, PAGE_PRESETS["A4 纵向"])


BG_PRESETS = {
    "白": (255, 255, 255),
    "黑": (0, 0, 0),
    "浅灰": (224, 224, 224),
    "深灰": (64, 64, 64),
    "米黄": (247, 243, 232),
    "浅蓝": (234, 241, 249),
}


def template_store_path():
    """模板配置文件位置；测试或便携使用时可用 KING_TEMPLATE_FILE 覆盖。"""
    override = os.environ.get("KING_TEMPLATE_FILE")
    if override:
        return override
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    return os.path.join(base, "King校正", "template.json")


def bg_value_bgr(name):
    """把背景色名称或 #RRGGBB 转成 OpenCV 用的 BGR。"""
    if name in BG_PRESETS:
        r, g, b = BG_PRESETS[name]
        return (b, g, r)
    s = str(name or "").lstrip("#")
    if len(s) == 6:
        try:
            return (int(s[4:6], 16), int(s[2:4], 16), int(s[0:2], 16))
        except ValueError:
            pass
    return (255, 255, 255)


OCR_MIN_SCORE = 0.45        # 低于该置信度的识别结果不写入文字层


COLOR_MODES = {
    "original": "原色",
    "auto": "智能",
    "color_scan": "彩色",
    "scan": "黑白",
}


COLOR_SAT_MIN = 65


COLOR_RATIO_MIN = 0.004