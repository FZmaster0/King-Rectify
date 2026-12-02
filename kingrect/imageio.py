# -*- coding: utf-8 -*-
"""支持中文路径的读写，以及文件名与体积上限处理。"""

import os
import re

import cv2
import numpy as np


def imread_unicode(path, flags=cv2.IMREAD_COLOR):
    """支持中文路径的读图；flags 可传 IMREAD_REDUCED_* 做快速降采样读取。"""
    try:
        data = np.fromfile(path, dtype=np.uint8)
    except OSError:
        return None
    if data.size == 0:
        return None
    return cv2.imdecode(data, flags)


def imwrite_unicode(path, img, quality=95):
    """支持中文路径的写图。"""
    ext = os.path.splitext(path)[1].lower()
    if not ext:
        ext = ".png"
        path += ext
    params = []
    if ext in (".jpg", ".jpeg"):
        params = [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
    ok, buf = cv2.imencode(ext, img, params)
    if not ok:
        return False
    buf.tofile(path)
    return True


def safe_filename(text, limit=24):
    """把一行识别文字变成安全的文件名主干；无可用内容时返回空串。"""
    text = re.sub(r"\s+", "", text or "")
    text = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "", text)
    text = text.strip(".。,，、;；:：-_ ")
    if not text:
        return ""
    if text.upper() in {"CON", "PRN", "AUX", "NUL"} or \
            re.fullmatch(r"COM[1-9]|LPT[1-9]", text.upper()):
        text = "_" + text
    return text[:limit]


def unique_path(folder, stem, ext, suffix=""):
    """在 folder 里生成不重名的路径：stem + suffix + ext。"""
    path = os.path.join(folder, "%s%s%s" % (stem, suffix, ext))
    k = 2
    while os.path.exists(path):
        path = os.path.join(folder, "%s%s_%d%s" % (stem, suffix, k, ext))
        k += 1
    return path


def jpeg_with_limit(image, limit):
    """Prefer full dimensions, then shrink until a useful JPEG fits."""
    while True:
        lo, hi, best = 45, 95, None
        while lo <= hi:
            quality = (lo + hi) // 2
            ok, data = cv2.imencode(".jpg", image, [cv2.IMWRITE_JPEG_QUALITY, quality])
            if not ok:
                raise ValueError("JPEG 编码失败")
            if data.nbytes <= limit:
                best = data
                lo = quality + 1
            else:
                hi = quality - 1
        if best is not None:
            return best.tobytes(), image.shape[1], image.shape[0]
        h, w = image.shape[:2]
        if max(w, h) == 1:
            raise ValueError("文件大小上限过低")
        image = cv2.resize(image, (max(1, int(w * .8)), max(1, int(h * .8))),
                           interpolation=cv2.INTER_AREA)