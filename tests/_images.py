# -*- coding: utf-8 -*-
"""合成测试图像：不依赖任何外部素材，保证 CI 上可重复。"""
import numpy as np


def skewed_page(width=700, height=900, corners=None):
    """深色桌面 + 透视变形的纸页（带横线文字与一枚红章）。

    返回 (photo, quad)：photo 是 BGR 图，quad 是纸页四角在原图中的真实位置
    （左上、右上、右下、左下）。
    """
    import cv2

    page = np.full((height, width, 3), 246, np.uint8)
    for y in range(60, height - 60, 42):
        cv2.line(page, (70, y), (width - 70, y), (35, 35, 35), 3)
    cv2.rectangle(page, (70, 60), (width - 70, height - 60), (90, 90, 90), 2)
    cv2.rectangle(page, (420, 700), (520, 760), (40, 40, 190), -1)

    quad = np.float32(corners if corners is not None
                      else [[95, 130], [600, 95], [640, 795], [70, 830]])
    dst = np.float32([[0, 0], [width - 1, 0], [width - 1, height - 1], [0, height - 1]])
    m = cv2.getPerspectiveTransform(dst, quad)

    photo = np.full((height, width, 3), 45, np.uint8)
    warped = cv2.warpPerspective(page, m, (width, height), borderValue=(0, 0, 0))
    mask = cv2.warpPerspective(np.full((height, width), 255, np.uint8), m, (width, height))
    photo[mask > 0] = warped[mask > 0]
    return photo, quad


def solid(width=120, height=90, color=(255, 255, 255)):
    """纯色图，用来测试边界填充与尺寸计算。"""
    img = np.zeros((height, width, 3), np.uint8)
    img[:, :] = color
    return img


def frame(width=100, height=100, inner=(10, 10, 90, 90), color=(0, 0, 255)):
    """白底上画一个色块，用来验证裁剪与重采样。"""
    img = np.full((height, width, 3), 255, np.uint8)
    x0, y0, x1, y1 = inner
    img[y0:y1, x0:x1] = color
    return img
