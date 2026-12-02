# -*- coding: utf-8 -*-
"""
King校正工具（交互式）

功能
----
1. 左侧显示原图，右侧显示校正后的纸面预览；
2. 仿射模式选 3 个源点，透射（透视）模式选 4 个源点；点「自动识别」可先自动找边；
3. 在右侧纸面上点选对应的 3 / 4 个目标点，两点数匹配后实时生成结果；
4. 所有控制点都可以用鼠标拖动，拖动过程中实时重算；
5. 色彩可选「原色」「智能」「彩色」「黑白」：智能按画面里有没有彩色内容自动选择；
   彩色会去阴影、自动白平衡并保留印章 / 标注颜色，黑白会去阴影、纸面增白、文字压黑；
6. 输出图中没有被校正内容覆盖的区域可填背景色（预设白/黑/浅灰/深灰/米黄/浅蓝，也可用调色盘任选）；
7. 纸张可选「按原图比例」，非 A4 比例的页面不会被拉伸；
8. 支持批量处理：一次选多张图，选完后可预览已选照片与数量、继续添加或移除，
   统一套用当前模式 / 色彩 / 纸张 / 背景；原图位点可按比例沿用当前点位（也可每张
   自动识别），输出点位沿用右侧目标点；输出内容可选仅图片、仅 PDF、图片 + PDF；
   PDF 默认带 OCR 文字层，可搜索、可复制文字，也可按识别内容重命名图片；
9. 支持撤回 / 重做：加点、删点、拖点、自动识别、清空、切换模式 / 纸张 / 色彩 / 背景
   都可以逐步撤回，也可以重做；
10. 没导入图片时左侧显示虚拟画布，可以先点选相对位点，批量导出时按比例套用到每张照片；
11. 更换原图不清空位点（源点按比例搬到新图，目标点随纸面尺寸换算）；
    「清空全部」才会把原图和所有位点一起清掉，且仍可撤回；
12. 原图取点带放大镜（跟随光标显示 3 倍细节），选中点后可用方向键 1 像素微调、
    Shift+方向键 10 像素；4 个点点序交叉时会自动整理成绕一圈的顺序；
13. 拖动控制点时用半分辨率快速预览，松手后自动重算全质量结果；
14. 打开批量窗口时会抽查前几张照片，预检当前位点与文档范围的吻合度，差距明显时给出提醒；
15. 支持从现成的「原图 + 输出」自动生成模板（自动识别两边的文档边缘、推算位点、
    输出比例、色彩和背景），之后打开任意原图会自动套用模板，直接得到同款效果；
16. 关闭窗口时若当前输出图还没保存（或保存后又改动过），会弹出「保存并退出 /
    不保存 / 取消」三选一；已经保存且没改动则直接退出，不重复打扰；
17. 扫描增强会先估计纸面光照去掉阴影，再按纸色做白平衡（矫正偏黄 / 偏蓝），
    最后做轻量锐化；彩色模式下印章、红头、荧光标注的颜色都会保留；
18. 支持从剪贴板直接粘贴截图（Ctrl+V），也可以粘贴资源管理器里复制的图片文件；
19. 打开图片 / 导出 / 批量处理会记住上一次使用的文件夹，不用每次重新找。

操作
----
左键：空白处添加点 / 点上按下拖动；点在图片或纸面外的黑色区域会自动贴到最近的边界
右键：删除单个点
方向键：微调选中的点（Shift 加速 10 倍）
Ctrl+O：打开图片    Ctrl+V：粘贴截图    Ctrl+D：自动识别    Ctrl+S：导出结果
Ctrl+Z：撤回        Ctrl+Y / Ctrl+Shift+Z：重做

运行：python doc_rectify.py
依赖：opencv-python  numpy  pillow  tkinterdnd2  rapidocr-onnxruntime  reportlab
"""

import json
import math
import os
import re
import shutil
import sys
import tempfile
import time
import tkinter as tk
from tkinter import colorchooser, filedialog, messagebox, ttk

from tkinterdnd2 import COPY, DND_FILES, REFUSE_DROP, TkinterDnD

import cv2
import numpy as np
from PIL import Image, ImageTk

# ---------------------------------------------------------------- 常量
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

# 「按原图比例」：纸面长边固定为 A4 长边，短边按原图宽高比推算，不做任何拉伸
PAGE_AUTO = "按原图比例"
PAGE_LONG_SIDE = 1414.0
# 「模板比例」：纸面尺寸取自用户导入的模板输出图，套用模板时自动选中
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

# 输出背景色（RGB）：校正结果里没有被图像覆盖的区域用它填充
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

CLR_CANVAS_BG = "#283832"
CLR_PAGE = "#f4f5f7"
CLR_BORDER = "#4d6057"
CLR_SRC = "#ff5c5c"
CLR_DST = "#3aa0ff"
CLR_ACTIVE = "#ffd166"
CLR_LINE = "#ff9f43"
CLR_TEXT_DIM = "#8b93a1"

FONT_UI = ("Microsoft YaHei UI", 10)
FONT_SM = ("Microsoft YaHei UI", 9)
FONT_BD = ("Microsoft YaHei UI", 10, "bold")


# ---------------------------------------------------------------- 图像工具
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


# ---------------------------------------------------------------- OCR / 可搜索 PDF
_OCR_ENGINE = None
OCR_MIN_SCORE = 0.45        # 低于该置信度的识别结果不写入文字层


def _ocr_engine():
    """懒加载 RapidOCR：只有真正用到文字层时才加载模型，不拖慢启动。"""
    global _OCR_ENGINE
    if _OCR_ENGINE is None:
        try:
            from rapidocr_onnxruntime import RapidOCR
        except Exception as exc:  # noqa: BLE001
            raise RuntimeError("OCR 组件不可用：%s" % exc) from exc
        _OCR_ENGINE = RapidOCR()
    return _OCR_ENGINE


def ocr_text_blocks(img_or_path, min_score=OCR_MIN_SCORE):
    """识别图片文字，返回 [(text, x0, y0, x1, y1, score)]，坐标为图片像素。"""
    result, _ = _ocr_engine()(img_or_path)
    blocks = []
    for item in result or []:
        if len(item) < 3:
            continue
        box, text, score = item[0], item[1], item[2]
        text = str(text).strip()
        try:
            score = float(score)
        except (TypeError, ValueError):
            score = 0.0
        if not text or score < min_score:
            continue
        try:
            xs = [float(p[0]) for p in box]
            ys = [float(p[1]) for p in box]
        except (TypeError, ValueError, IndexError):
            continue
        x0, x1 = min(xs), max(xs)
        y0, y1 = min(ys), max(ys)
        if x1 - x0 < 2 or y1 - y0 < 2:
            continue
        blocks.append((text, x0, y0, x1, y1, score))
    return blocks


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


def write_searchable_pdf(images, pdf_path, text_layer=True, collect_text=False,
                         progress=None, dpi=PDF_DPI):
    from reportlab.pdfgen.canvas import Canvas
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont

    font = "STSong-Light"
    if text_layer:
        pdfmetrics.registerFont(UnicodeCIDFont(font))
    blocks_by_page = []
    written = 0
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(pdf_path)), suffix=".pdf")
    os.close(fd)
    try:
        pdf = Canvas(tmp, pageCompression=1)
        pdf.setCreator("King 校正 1.1")
        for i, path in enumerate(images):
            if progress:
                progress(i, len(images), path)
            with Image.open(path) as im:
                w, h = im.size
            scale = 72 / dpi
            pdf.setPageSize((w * scale, h * scale))
            pdf.drawImage(path, 0, 0, w * scale, h * scale)
            blocks = ocr_text_blocks(path) if text_layer or collect_text else []
            blocks_by_page.append(blocks)
            if text_layer:
                for text, x0, y0, x1, y1, score in blocks:
                    size = max(1, (y1 - y0) * scale * .88)
                    line = pdf.beginText(x0 * scale, (h - y1 + .13 * (y1 - y0)) * scale)
                    line.setFont(font, size)
                    line.setTextRenderMode(3)
                    advance = pdfmetrics.stringWidth(text, font, size)
                    if advance > 0:
                        line.setHorizScale(100 * (x1 - x0) * scale / advance)
                    line.textOut(text)
                    pdf.drawText(line)
                    written += 1
            pdf.showPage()
        pdf.save()
        os.replace(tmp, pdf_path)
        if progress:
            progress(len(images), len(images), "")
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)
    return blocks_by_page, written


COLOR_MODES = {
    "original": "原色",
    "auto": "智能",
    "color_scan": "彩色",
    "scan": "黑白",
}
# 判断「有没有需要保留的颜色」时用的阈值：饱和度、像素占比
COLOR_SAT_MIN = 65
COLOR_RATIO_MIN = 0.004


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


# ---------------------------------------------------------------- 自动找边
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
    旧版的 True（黑白扫描）/ False（原色）。导出结果和批量导出共用这里，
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


# ---------------------------------------------------------------- 主界面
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


class DocRectifyApp:
    def __init__(self, root):
        self.root = root

        # 图像数据
        self.img_full = None        # 原始分辨率彩色图
        self.img_small = None       # 预览用小图
        self.img_path = None        # 当前图片路径（用于标题栏）
        self.src = []               # 源点（预览图坐标系）
        self.dst = []               # 目标点（纸面逻辑坐标系）
        # 上一次打开 / 导出的目录，文件对话框默认从这里开始
        self.last_dir = self._default_dir()

        # 撤回 / 重做：每次完成一次改动就记一个状态快照
        self._history = []
        self._hist_index = -1
        self._history_limit = 80
        self._restoring = False
        # 退出时判断当前输出是否已经保存过；None 表示还没保存
        self._saved_signature = None

        # 交互 / 缓存
        self.drag = None            # ("src"|"dst", index)
        self.sel = None             # 选中的点 ("src"|"dst", index)，供方向键微调
        self._nudge_job = None      # 方向键微调的合并提交计时器
        self._nudge_pending = False
        self._hover = None          # 左侧光标位置，用于放大镜
        self.loupe_photo = None
        self.left_photo = None
        self.right_photo = None
        self._left_cache_shape = None
        self._draft_preview = None
        self._draft_key = None
        self._right_photo_size = None
        self._drag_frame = None
        self._loupe_frame = None
        self._drag_changed = False
        self._resize_job = None
        self._flash_job = None
        self.render_msg = ""
        self.right_bgr = None       # 当前预览结果（BGR）

        # 模板：从「原图 + 输出」学到的一组位点 / 纸张 / 色彩 / 背景
        self.template = self._load_template()
        self.template_active = self.template is not None

        # 界面变量
        self.mode_var = tk.StringVar(value="perspective")
        self.color_var = tk.StringVar(value="original")
        self.page_var = tk.StringVar(value=PAGE_AUTO)
        self.bg_var = tk.StringVar(value="白")
        self.batch_output_var = tk.StringVar(value="both")   # both / image / pdf
        self.batch_src_var = tk.BooleanVar(value=True)       # 批量时沿用当前原图位点
        self.batch_ocr_var = tk.BooleanVar(value=True)       # PDF 写 OCR 文字层
        self.batch_name_var = tk.BooleanVar(value=False)     # 按识别内容重命名图片
        self.status_var = tk.StringVar(value="")
        self.page_w, self.page_h = page_size_for_dims(self.page_var.get(), 0, 0)

        # 让控制点标记的物理大小不随系统缩放而变小
        try:
            tk_scale = float(root.tk.call("tk", "scaling")) / (96.0 / 72.0)
        except Exception:  # noqa: BLE001
            tk_scale = 1.0
        self.ui_scale = min(max(tk_scale, 1.0), 3.0)

        self._setup_window()
        self._build_toolbar()
        self._sync_page_values()
        self._update_template_ui()
        self._sync_swatch()
        if self.template_active and self.template:
            # 模板是持久化的：启动时就按模板的纸张 / 色彩 / 背景显示
            self._apply_template_settings()
        self._build_main()
        self._build_statusbar()
        self._bind_events()
        self._reset_history()

        self.root.minsize(min(int(520 * self.ui_scale), self.root.winfo_screenwidth()),
                          min(int(460 * self.ui_scale), self.root.winfo_screenheight()))

        self.root.after_idle(self._initial_draw)

    # ------------------------------------------------------------ 界面搭建
    @staticmethod
    def _default_dir():
        home = os.path.expanduser("~")
        for name in ("Pictures", "Desktop"):
            path = os.path.join(home, name)
            if os.path.isdir(path):
                return path
        return home

    def _setup_window(self):
        self.root.title("King校正 · 仿射 / 透射")
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        try:
            dpi_scale = max(1.0, self.root.winfo_fpixels("1i") / 96.0)
        except tk.TclError:
            dpi_scale = 1.0
        w = min(int(1480 * dpi_scale), int(sw * 0.9))
        h = min(int(920 * dpi_scale), int(sh * 0.88))
        self.root.geometry("%dx%d+%d+%d" % (w, h, max(0, (sw - w) // 2), max(0, (sh - h) // 2 - 30)))
        self.root.minsize(int(960 * dpi_scale), int(620 * dpi_scale))

        style = ttk.Style(self.root)
        style.theme_use("clam")
        surface = "#f4f6f5"
        ink = "#203630"
        accent = "#176951"
        self.root.configure(background=surface)
        style.configure(".", background=surface, foreground=ink, font=FONT_UI)
        for name, fill, hover, pressed, foreground in (
            ("Tool", "#ffffff", "#e5eee9", "#d4e3da", ink),
            ("Export", accent, "#207b5e", "#104c39", "white"),
            ("Quiet", surface, "#e1e9e4", "#d2dfd6", "#495e53"),
        ):
            button = name + ".TButton"
            style.configure(button, background=fill, foreground=foreground, relief="flat",
                            lightcolor=fill, darkcolor=fill, bordercolor="#c0cec6" if name == "Tool" else fill,
                            padding=(11, 6), width=0, font=FONT_BD if name == "Export" else FONT_UI)
            style.map(button, background=[("pressed", pressed), ("active", hover)],
                      foreground=[("disabled", "#87958d")])
        style.configure("TMenubutton", relief="flat", background=surface, padding=(8, 6))
        style.configure("Hint.TLabel", font=FONT_SM, foreground="#556b61")
        style.configure("Warn.TLabel", font=FONT_SM, foreground="#99521b")
        style.configure("Count.TLabel", font=FONT_SM, foreground="#1a614a",
                        background="#dfede5", padding=(6, 2))
        style.configure("TRadiobutton", indicatorcolor="white")
        style.map("TRadiobutton", indicatorcolor=[("selected", accent)])
        style.configure("TCombobox", padding=3, arrowsize=12)
        style.map("TCombobox", fieldbackground=[("readonly", "white")])

    def _build_toolbar(self):
        wrap = ttk.Frame(self.root)
        wrap.pack(side="top", fill="x")

        mast = tk.Frame(wrap, bg="#19372f")
        mast.pack(fill="x")
        tk.Label(mast, text="King 校正 1.1", font=(FONT_UI[0], 16, "bold"),
                 bg="#19372f", fg="#ffffff").pack(side="left", padx=(14, 12), pady=6)
        tk.Label(mast, text="文档校正工作台", font=FONT_SM, bg="#19372f",
                 fg="#c2d8cc").pack(side="left")

        self.loupe_enabled = tk.BooleanVar(value=True)
        self.clean_preview = tk.BooleanVar(value=False)
        view_tools = tk.Frame(mast, bg="#19372f")
        view_tools.pack(side="right", padx=12)
        for label, setting, callback in (
            ("取点放大镜", self.loupe_enabled, self._draw_loupe),
            ("净图预览", self.clean_preview, self.draw_right),
        ):
            switch = tk.Checkbutton(view_tools, text=label, variable=setting,
                                    command=callback, font=FONT_UI, cursor="hand2",
                                    bg="#19372f", fg="#f0f6f2", selectcolor="#24654e",
                                    activebackground="#234b40", activeforeground="white",
                                    disabledforeground="#a4b7af", highlightthickness=0,
                                    bd=0, padx=5, pady=3)
            switch.pack(side="left", padx=3)
        self.clean_switch = switch

        # 第一行：文件与导出动作。右侧按钮先占位，窗口变窄时优先保证可见
        tools_area = ttk.Frame(wrap)
        tools_area.pack(fill="x")
        tools_area.columnconfigure(0, weight=1)
        editing = ttk.Frame(tools_area)
        editing.grid(row=0, column=0, sticky="ew")
        bar = ttk.Frame(editing, padding=(12, 9, 12, 2))
        bar.pack(side="top", fill="x")

        actions = ttk.Frame(bar)
        imports = ttk.Frame(bar)
        ttk.Button(actions, style="Export.TButton", text="导出结果", command=self.export).pack(side="right")
        ttk.Button(actions, style="Tool.TButton", text="批量导出", command=self.batch_export).pack(side="right", padx=6)
        ttk.Button(actions, style="Quiet.TButton", text="清空全部", command=self.clear_points).pack(side="right")
        ttk.Button(actions, style="Tool.TButton", text="自动目标点", command=self.auto_targets).pack(side="right", padx=(0, 6))

        ttk.Button(imports, style="Tool.TButton", text="打开图片", command=self.open_image).pack(side="left")
        paste_btn = ttk.Button(imports, style="Tool.TButton", text="粘贴", command=self.paste_image)
        paste_btn.pack(side="left", padx=(6, 0))
        paste_btn.bind("<Enter>", lambda e: self.status_var.set(
            "从剪贴板粘贴截图（Ctrl+V），适合截图后直接校正"))
        paste_btn.bind("<Leave>", lambda e: self._restore_status())
        ttk.Button(imports, style="Tool.TButton", text="自动识别", command=self.auto_detect).pack(side="left", padx=(6, 0))

        self.tpl_btn = ttk.Menubutton(imports, text="模板")
        self.tpl_menu = tk.Menu(self.tpl_btn, tearoff=False)
        self.tpl_menu.add_command(label="从原图 + 输出生成模板…",
                                  command=self.import_template)
        self.tpl_menu.add_command(label="套用到当前原图",
                                  command=self.apply_template)
        self.tpl_menu.add_command(label="停用模板",
                                  command=self.disable_template)
        self.tpl_menu.add_separator()
        self.tpl_menu.add_command(label="删除已保存模板",
                                  command=self.delete_template)
        self.tpl_btn["menu"] = self.tpl_menu
        self.tpl_btn.pack(side="left", padx=(6, 0))

        # 第二行：模式 / 色彩 / 纸张 / 背景，避免小屏幕下按钮被挤出窗口
        opt = ttk.Frame(editing, padding=(12, 2, 12, 7))
        opt.pack(side="top", fill="x")

        options = opt
        modes = opt = ttk.Frame(options)
        ttk.Label(opt, text="模式").pack(side="left")
        ttk.Radiobutton(opt, text="仿射 3点", value="affine", variable=self.mode_var,
                        command=self.on_mode_change).pack(side="left", padx=(4, 0))
        ttk.Radiobutton(opt, text="透射 4点", value="perspective", variable=self.mode_var,
                        command=self.on_mode_change).pack(side="left", padx=(2, 0))
        ttk.Separator(opt, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        ttk.Label(opt, text="色彩").pack(side="left")
        color_hints = {
            "original": "原色：保留照片原始色彩，不做增强",
            "auto": "智能：画面有印章 / 标注等彩色内容时用彩色增强，否则用黑白增强",
            "color_scan": "彩色：去阴影 + 自动白平衡 + 纸面增白，保留印章和标注颜色",
            "scan": "黑白：去阴影 + 纸面增白 + 文字压黑，适合纯文字文档",
        }
        for value, text in (("original", "原色"), ("auto", "智能"),
                            ("color_scan", "彩色"), ("scan", "黑白")):
            rb = ttk.Radiobutton(opt, text=text, value=value,
                                 variable=self.color_var,
                                 command=self.on_color_change)
            rb.pack(side="left", padx=(4 if value == "original" else 2, 0))
            rb.bind("<Enter>", lambda e, t=color_hints[value]: self.status_var.set(t))
            rb.bind("<Leave>", lambda e: self._restore_status())
        ttk.Separator(opt, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        paper = opt = ttk.Frame(options)
        ttk.Label(opt, text="纸张").pack(side="left")
        self.page_box = ttk.Combobox(opt, textvariable=self.page_var,
                                     values=list(PAGE_PRESETS) + [PAGE_AUTO],
                                     state="readonly", width=11, font=FONT_UI)
        self.page_box.pack(side="left", padx=(4, 0))
        self.page_box.bind("<<ComboboxSelected>>", lambda e: self.on_page_change())
        ttk.Separator(opt, orient="vertical").pack(side="left", fill="y", padx=8, pady=2)

        ttk.Label(opt, text="背景").pack(side="left")
        self.bg_box = ttk.Combobox(opt, textvariable=self.bg_var,
                                   values=list(BG_PRESETS), state="readonly",
                                   width=7, font=FONT_UI)
        self.bg_box.pack(side="left", padx=(4, 0))
        self.bg_box.bind("<<ComboboxSelected>>", lambda e: self.on_bg_change())
        self.bg_swatch = tk.Button(opt, text="调色", command=self.pick_bg_color,
                                   font=FONT_SM, bg="#ffffff", fg="#333333",
                                   relief="ridge", bd=1, padx=7, pady=1,
                                   activebackground="#e5e7eb", cursor="hand2")
        self.bg_swatch.pack(side="left", padx=(4, 0))

        # Keep groups anchored at the left so changing width does not slide
        # every button across the window. Only crossing a breakpoint changes rows.
        for panel, first, second in ((bar, imports, actions), (options, modes, paper)):
            first.grid(row=0, column=0, sticky="w")
            second.grid(row=0, column=1, sticky="w", padx=(12, 0))
            def reflow(event, left=first, right=second):
                threshold = left.winfo_reqwidth() + right.winfo_reqwidth() + 36
                current = int(right.grid_info()["row"])
                narrow = event.width < threshold + (8 if current else 0)
                if int(narrow) != current:
                    right.grid_configure(row=int(narrow), column=int(not narrow),
                                         padx=(0 if narrow else 12, 0), pady=(3 if narrow else 0, 0))
            panel.bind("<Configure>", reflow)
        delivery = ttk.Frame(tools_area, padding=(10, 4, 14, 4))
        delivery.grid(row=0, column=1, sticky="e")
        ttk.Label(delivery, text="文档交付", font=FONT_BD).pack(side="left", padx=(0, 8))
        self.ocr_btn = ttk.Button(delivery, text="提取文字", style="Tool.TButton",
                                  command=lambda: self._deliver("ocr"), state="disabled")
        self.ocr_btn.pack(side="left")
        self.compress_btn = ttk.Button(delivery, text="限大小导出", style="Tool.TButton",
                                      command=lambda: self._deliver("jpeg"), state="disabled")
        self.compress_btn.pack(side="left", padx=(6, 0))

        def position_delivery(event):
            required = max(imports.winfo_reqwidth() + actions.winfo_reqwidth(),
                           modes.winfo_reqwidth() + paper.winfo_reqwidth()) + 40
            below = event.width < required + delivery.winfo_reqwidth()
            if int(delivery.grid_info()["row"]) != int(below):
                delivery.grid_configure(row=int(below), column=int(not below),
                                        sticky="w" if below else "e")
        tools_area.bind("<Configure>", position_delivery)
        self.toolbar = wrap

    def _build_main(self):
        main = ttk.Frame(self.root, padding=(10, 0, 10, 0))
        main.pack(side="top", fill="both", expand=True)
        main.columnconfigure(0, weight=1, uniform="pane")
        main.columnconfigure(1, weight=1, uniform="pane")
        main.rowconfigure(1, weight=1)

        left_header = ttk.Frame(main)
        head_l = ttk.Frame(left_header)
        head_l.pack(fill="x")
        left_header.grid(row=0, column=0, sticky="ew", padx=(0, 5), pady=(6, 6))
        self.redo_btn = ttk.Button(head_l, style="Quiet.TButton", text="重做", command=self.redo, width=5)
        self.redo_btn.pack(side="right")
        self.redo_btn.bind("<Enter>", lambda e: self._history_hint("redo"))
        self.redo_btn.bind("<Leave>", lambda e: self._restore_status())
        self.undo_btn = ttk.Button(head_l, style="Quiet.TButton", text="撤回", command=self.undo, width=5)
        self.undo_btn.pack(side="right", padx=(0, 4))
        self.undo_btn.bind("<Enter>", lambda e: self._history_hint("undo"))
        self.undo_btn.bind("<Leave>", lambda e: self._restore_status())
        ttk.Label(head_l, text="原图", font=FONT_BD).pack(side="left")
        self.left_count = ttk.Label(head_l, text="0/3", style="Count.TLabel")
        self.left_count.pack(side="left", padx=(8, 0))
        ttk.Label(left_header, text="左键加点 · 拖动移动 · 右键删除 · 方向键微调",
                  style="Hint.TLabel").pack(anchor="w", pady=(2, 0))

        head_r = ttk.Frame(main)
        head_r.grid(row=0, column=1, sticky="ew", padx=(5, 0), pady=(6, 6))
        ttk.Label(head_r, text="校正预览", font=FONT_BD).pack(side="left")
        self.right_count = ttk.Label(head_r, text="0/3", style="Count.TLabel")
        self.right_count.pack(side="left", padx=(8, 0))
        self.preview_hint = ttk.Label(head_r, style="Hint.TLabel")
        self.preview_hint.pack(side="left", padx=(12, 0))

        self.cv_left = tk.Canvas(main, bg=CLR_CANVAS_BG, highlightthickness=1,
                                 highlightbackground=CLR_BORDER, cursor="crosshair")
        self.cv_left.grid(row=1, column=0, sticky="nsew", padx=(0, 5))
        self.cv_right = tk.Canvas(main, bg=CLR_CANVAS_BG, highlightthickness=1,
                                  highlightbackground=CLR_BORDER, cursor="crosshair")
        self.cv_right.grid(row=1, column=1, sticky="nsew", padx=(5, 0))

    def _build_statusbar(self):
        bar = ttk.Frame(self.root, padding=(12, 7, 12, 9))
        bar.pack(side="bottom", fill="x")
        ttk.Label(bar, textvariable=self.status_var, font=FONT_SM,
                  foreground="#4b5563").pack(side="left")
        ttk.Label(bar, text="Ctrl+O 打开｜Ctrl+V 粘贴｜Ctrl+S 导出｜Ctrl+Z 撤回｜Ctrl+Y 重做｜方向键微调",
                  font=FONT_SM, foreground="#9aa1ad").pack(side="right")

    def _bind_events(self):
        self.cv_left.bind("<Button-1>", lambda e: self.on_press(e, "src", 1))
        self.cv_left.bind("<Button-3>", lambda e: self.on_press(e, "src", 3))
        self.cv_left.bind("<B1-Motion>", lambda e: self.on_drag(e, "src"))
        self.cv_left.drop_target_register(DND_FILES)
        self.cv_left.dnd_bind("<<Drop>>", self._drop_image)
        self.cv_left.bind("<ButtonRelease-1>", self.on_release)
        self.cv_left.bind("<Configure>", self._on_canvas_configure)
        self.cv_left.bind("<Motion>", self._on_left_motion)
        self.cv_left.bind("<Leave>", self._on_left_leave)

        self.cv_right.bind("<Button-1>", lambda e: self.on_press(e, "dst", 1))
        self.cv_right.bind("<Button-3>", lambda e: self.on_press(e, "dst", 3))
        self.cv_right.bind("<B1-Motion>", lambda e: self.on_drag(e, "dst"))
        self.cv_right.bind("<ButtonRelease-1>", self.on_release)
        self.cv_right.bind("<Configure>", self._on_canvas_configure)

        self.root.bind("<Control-o>", lambda e: self.open_image())
        self.root.bind("<Control-O>", lambda e: self.open_image())
        self.root.bind("<Control-v>", lambda e: self.paste_image())
        self.root.bind("<Control-V>", lambda e: self.paste_image())
        self.root.bind("<Control-s>", lambda e: self.export())
        self.root.bind("<Control-S>", lambda e: self.export())
        self.root.bind("<Control-d>", lambda e: self.auto_detect())
        self.root.bind("<Control-D>", lambda e: self.auto_detect())
        self.root.bind("<Control-z>", lambda e: self.undo())
        self.root.bind("<Control-y>", lambda e: self.redo())
        self.root.bind("<Control-Y>", lambda e: self.redo())
        self.root.bind("<Control-Shift-z>", lambda e: self.redo())
        self.root.bind("<Control-Shift-Z>", lambda e: self.redo())
        # 点窗口右上角关闭 / Alt+F4 时先检查输出有没有保存
        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

        # 方向键微调选中的点；Shift 加速 10 倍
        for key, dx, dy in (("Left", -1, 0), ("Right", 1, 0),
                            ("Up", 0, -1), ("Down", 0, 1)):
            self.root.bind("<%s>" % key,
                           lambda e, dx=dx, dy=dy: self.nudge(e, dx, dy))
            self.root.bind("<Shift-%s>" % key,
                           lambda e, dx=dx, dy=dy: self.nudge(e, dx, dy))

    # ------------------------------------------------------------ 几何换算
    @property
    def n_points(self):
        return 3 if self.mode_var.get() == "affine" else 4

    def mode_name(self):
        return "仿射（3 点）" if self.n_points == 3 else "透射（4 点）"

    def page_size(self, name=None):
        """当前纸张选项对应的纸面逻辑尺寸；「按原图比例」依赖当前图片/点位。"""
        name = name or self.page_var.get()
        if name == PAGE_TEMPLATE and self.template:
            return int(self.template["page_w"]), int(self.template["page_h"])
        if name == PAGE_AUTO and self.img_small is not None:
            # 源点齐了就以文档本身的范围为准，避免把桌面留白也算进页面比例
            if len(self.src) == self.n_points:
                w, h = document_extent(self.src)
                if w >= 8 and h >= 8:
                    return page_size_for_dims(name, w, h)
            h, w = self.img_small.shape[:2]
            return page_size_for_dims(name, w, h)
        return page_size_for_dims(name, 0, 0)

    def _refresh_auto_page(self):
        """「按原图比例」下重新贴合文档比例，并把已有目标点按比例搬迁。"""
        if self.page_var.get() != PAGE_AUTO:
            return
        w, h = self.page_size()
        if (w, h) == (self.page_w, self.page_h):
            return
        if self.dst:
            rw, rh = float(w) / self.page_w, float(h) / self.page_h
            self.dst = [[x * rw, y * rh] for x, y in self.dst]
        self.page_w, self.page_h = w, h

    def _left_dims(self):
        """左侧画布的逻辑尺寸：有图用图，没图用虚拟画布。"""
        if self.img_small is None:
            return SRC_PLACEHOLDER_W, SRC_PLACEHOLDER_H
        return self.img_small.shape[1], self.img_small.shape[0]

    def _left_geom(self):
        """返回 (缩放, 左上角x, 左上角y, 显示宽, 显示高)；预览图坐标 -> 画布坐标。"""
        c = self.cv_left
        cw, ch = c.winfo_width(), c.winfo_height()
        if cw < 40 or ch < 40:
            return None
        iw, ih = self._left_dims()
        margin = 14
        s = min((cw - 2 * margin) / float(iw), (ch - 2 * margin) / float(ih))
        s = max(s, 1e-4)
        dw, dh = max(1, int(round(iw * s))), max(1, int(round(ih * s)))
        return s, (cw - dw) // 2, (ch - dh) // 2, dw, dh

    def _page_geom(self):
        """返回 (缩放, 左上角x, 左上角y, 显示宽, 显示高)；纸面逻辑坐标 -> 画布坐标。"""
        c = self.cv_right
        cw, ch = c.winfo_width(), c.winfo_height()
        if cw < 40 or ch < 40:
            return None
        margin = 18
        s = min((cw - 2 * margin) / float(self.page_w), (ch - 2 * margin) / float(self.page_h))
        s = max(s, 1e-4)
        pw, ph = max(1, int(round(self.page_w * s))), max(1, int(round(self.page_h * s)))
        return s, (cw - pw) // 2, (ch - ph) // 2, pw, ph

    def _hit_index(self, points, cx, cy, s, ox, oy):
        best, best_d = None, HIT_RADIUS * self.ui_scale
        for i, (x, y) in enumerate(points):
            d = math.hypot(ox + x * s - cx, oy + y * s - cy)
            if d <= best_d:
                best, best_d = i, d
        return best

    # ------------------------------------------------------------ 绘制
    def _draw_point(self, c, x, y, index, color, active=False, selected=False):
        r = (11 if active else 9) * self.ui_scale
        if selected and not active:
            # 选中的点加一圈虚线光环，方便判断方向键会移动哪一个
            c.create_oval(x - r - 5, y - r - 5, x + r + 5, y + r + 5,
                          outline=CLR_ACTIVE, width=2, dash=(3, 2))
        c.create_oval(x - r, y - r, x + r, y + r,
                      fill=CLR_ACTIVE if active else color,
                      outline="#ffffff", width=2)
        c.create_text(x, y, text=str(index + 1), fill="#1b1f27",
                      font=("Segoe UI", 8, "bold"))

    def draw_left(self):
        c = self.cv_left
        c.delete("all")
        g = self._left_geom()
        if g is None:
            return
        s, ox, oy, dw, dh = g

        if self.img_small is None:
            # 没导入图片时给一块虚拟画布，允许先设相对位点
            c.create_rectangle(ox, oy, ox + dw, oy + dh, fill="#f6f7f9",
                               outline=CLR_BORDER, dash=(6, 4))
            for k in (1, 2):
                c.create_line(ox + dw * k / 3.0, oy, ox + dw * k / 3.0, oy + dh,
                              fill="#e2e6ec")
                c.create_line(ox, oy + dh * k / 3.0, ox + dw, oy + dh * k / 3.0,
                              fill="#e2e6ec")
            if not self.src:
                cx, cy = ox + dw / 2, oy + dh / 2
                c.create_text(cx, cy, text="将图片拖到这里",
                              fill="#365646", font=FONT_UI, width=max(1, dw - 16),
                              justify="center", tags="empty_hint")
        else:
            if self._left_cache_shape != (dw, dh):
                interp = cv2.INTER_AREA if dw <= self.img_small.shape[1] else cv2.INTER_LINEAR
                shown = cv2.resize(self.img_small, (dw, dh), interpolation=interp)
                self.left_photo = ImageTk.PhotoImage(
                    Image.fromarray(cv2.cvtColor(shown, cv2.COLOR_BGR2RGB)))
                self._left_cache_shape = (dw, dh)

            c.create_image(ox, oy, image=self.left_photo, anchor="nw")
            c.create_rectangle(ox, oy, ox + dw, oy + dh, outline=CLR_BORDER)

        pts = [(ox + p[0] * s, oy + p[1] * s) for p in self.src]
        if len(pts) >= 2:
            flat = [v for p in pts for v in p]
            if len(pts) == self.n_points:
                c.create_polygon(flat, outline=CLR_LINE, fill="", dash=(4, 3))
            else:
                c.create_line(flat, fill=CLR_LINE, dash=(4, 3))

        for i, (x, y) in enumerate(pts):
            active = bool(self.drag and self.drag[0] == "src" and self.drag[1] == i)
            selected = bool(self.sel and self.sel[0] == "src" and self.sel[1] == i)
            self._draw_point(c, x, y, i, CLR_SRC, active, selected)
        self._draw_loupe()

    def _on_left_motion(self, event):
        self._hover = (event.x, event.y)
        if self.loupe_enabled.get() and self._loupe_frame is None:
            self._loupe_frame = self.root.after(16, self._draw_hover_frame)

    def _draw_hover_frame(self):
        self._loupe_frame = None
        self._draw_loupe()

    def _on_left_leave(self, event):
        self._hover = None
        self.loupe_photo = None
        self.cv_left.delete("loupe")

    def _draw_loupe(self):
        """光标附近的 3 倍放大镜，取内角时不用靠猜。"""
        c = self.cv_left
        c.delete("loupe")
        if not self.loupe_enabled.get() or self.img_small is None or self._hover is None:
            return
        g = self._left_geom()
        if g is None:
            return
        s, ox, oy, dw, dh = g
        ih, iw = self.img_small.shape[:2]
        if iw < LOUPE_PICK // 2 or ih < LOUPE_PICK // 2:
            return
        cx, cy = self._hover
        ix = min(max((cx - ox) / s, 0.0), float(iw - 1))
        iy = min(max((cy - oy) / s, 0.0), float(ih - 1))

        view = int(round(LOUPE_VIEW * self.ui_scale))
        span_w = min(LOUPE_PICK, iw)
        span_h = min(LOUPE_PICK, ih)
        x0 = int(round(ix - span_w / 2.0))
        y0 = int(round(iy - span_h / 2.0))
        x0 = min(max(x0, 0), iw - span_w)
        y0 = min(max(y0, 0), ih - span_h)
        x1, y1 = x0 + span_w, y0 + span_h
        crop = self.img_small[y0:y1, x0:x1]
        if crop.size == 0:
            return
        zoomed = cv2.resize(crop, (view, view), interpolation=cv2.INTER_NEAREST)
        self.loupe_photo = ImageTk.PhotoImage(
            Image.fromarray(cv2.cvtColor(zoomed, cv2.COLOR_BGR2RGB)))

        cw, ch = c.winfo_width(), c.winfo_height()
        off_x = int(24 * self.ui_scale)
        off_y = int(18 * self.ui_scale)
        xd, yd = cx + off_x, cy + off_y
        if xd + view + 4 > cw:
            xd = cx - off_x - view
        if yd + view + 4 > ch:
            yd = cy - off_y - view
        xd = max(2, min(xd, max(2, cw - view - 2)))
        yd = max(2, min(yd, max(2, ch - view - 2)))

        c.create_rectangle(xd - 3, yd - 3, xd + view + 3, yd + view + 3,
                           fill="#0f1115", outline="#e8ebf2", width=2, tags="loupe")
        c.create_image(xd, yd, image=self.loupe_photo, anchor="nw", tags="loupe")
        # 十字线对准光标下的那个像素；贴边时取样被夹紧，十字线也随之偏移
        mx = xd + (ix - x0) / float(x1 - x0) * view
        my = yd + (iy - y0) / float(y1 - y0) * view
        c.create_line(xd, my, xd + view, my, fill=CLR_ACTIVE, tags="loupe")
        c.create_line(mx, yd, mx, yd + view, fill=CLR_ACTIVE, tags="loupe")
        r = 5 * self.ui_scale
        c.create_oval(mx - r, my - r, mx + r, my + r,
                      outline="#ffffff", width=2, tags="loupe")

    def draw_right(self):
        c = self.cv_right
        c.delete("all")
        g = self._page_geom()
        if g is None:
            return
        s, px, py, pw, ph = g

        # 纸张阴影
        c.create_rectangle(px + 5, py + 7, px + pw + 5, py + ph + 7,
                           fill="#15171c", outline="")

        has_result = self.right_photo is not None and self._right_photo_size == (pw, ph)
        if has_result:
            c.create_image(px, py, image=self.right_photo, anchor="nw")
        else:
            page_fill = CLR_PAGE if self.bg_rgb() == (255, 255, 255) else self.bg_hex()
            c.create_rectangle(px, py, px + pw, py + ph, fill=page_fill, outline="")
            if self.img_small is not None and not self.render_msg:
                ih, iw = self.img_small.shape[:2]
                scale = min(pw / iw, ph / ih)
                size = (max(1, round(iw * scale)), max(1, round(ih * scale)))
                key = (id(self.img_small), size)
                if self._draft_key != key:
                    image = cv2.resize(self.img_small, size, interpolation=cv2.INTER_LINEAR)
                    self._draft_preview = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(image, cv2.COLOR_BGR2RGB)))
                    self._draft_key = key
                c.create_image(px + pw / 2, py + ph / 2, image=self._draft_preview)
            else:
                msg = self.render_msg or self._page_hint()
                c.create_text(px + pw / 2, py + ph / 2, text=msg, fill="#74818a",
                              font=FONT_UI, justify="center", width=max(1, pw - 20))

        c.create_rectangle(px, py, px + pw, py + ph, outline="#565e6d")

        if has_result and self.clean_preview.get():
            return

        pts = [(px + p[0] * s, py + p[1] * s) for p in self.dst]
        if len(pts) >= 2:
            flat = [v for p in pts for v in p]
            if len(pts) == self.n_points:
                c.create_polygon(flat, outline=CLR_LINE, fill="", dash=(4, 3))
            else:
                c.create_line(flat, fill=CLR_LINE, dash=(4, 3))

        for i, (x, y) in enumerate(pts):
            active = bool(self.drag and self.drag[0] == "dst" and self.drag[1] == i)
            selected = bool(self.sel and self.sel[0] == "dst" and self.sel[1] == i)
            self._draw_point(c, x, y, i, CLR_DST, active, selected)

    def _page_hint(self):
        if self.img_small is None:
            return "导入原图后，校正结果会显示在这里"
        n = self.n_points
        if len(self.src) < n:
            return "请先在左侧选择 %d 个源点\n或点上方「自动识别」" % n
        if len(self.dst) < n:
            return "在纸面上点击 %d 个目标点\n或点上方「自动目标点」" % n
        return ""

    def redraw(self):
        self.draw_left()
        self.draw_right()

    # ------------------------------------------------------------ 渲染
    def render(self, fast=False):
        """生成右侧预览；fast=True 时用半分辨率算，拖动过程中更跟手。"""
        self.render_msg = ""
        self.right_photo = None
        self._right_photo_size = None
        self.right_bgr = None

        g = self._page_geom()
        if self.img_small is not None and g is not None \
                and len(self.src) == self.n_points and len(self.dst) == self.n_points:
            s, px, py, pw, ph = g
            src = np.asarray(self.src, dtype=np.float32)
            dst = np.asarray([[x * s, y * s] for x, y in self.dst], dtype=np.float32)
            if polygon_area(src) < 30 or polygon_area(dst) < 30:
                self.render_msg = "点位过于集中或共线，无法生成结果"
            elif quad_self_intersects(self.src):
                self.render_msg = ("左侧 4 个点的顺序交叉了\n"
                                   "请按 1→2→3→4 绕一圈：左上 → 右上 → 右下 → 左下")
            elif quad_self_intersects(self.dst):
                self.render_msg = ("右侧 4 个目标点的顺序交叉了\n"
                                   "请按 1→2→3→4 绕一圈：左上 → 右上 → 右下 → 左下")
            else:
                fill = self.bg_bgr()
                try:
                    if fast:
                        # 拖动时半分辨率：warp 和扫描增强都便宜 4 倍，松手后再出全质量
                        rw = max(1, int(round(pw * 0.5)))
                        rh = max(1, int(round(ph * 0.5)))
                        dst_s = dst * 0.5
                        out = warp_image(self.img_small, src, dst_s, (rw, rh),
                                         self.n_points)
                        out = apply_color_mode(out, self.color_var.get())
                        out = _paint_uncovered(out, dst_s, self.n_points, fill)
                        out = cv2.resize(out, (pw, ph), interpolation=cv2.INTER_LINEAR)
                    else:
                        # 先按白边 warp：扫描增强需要干净的白底，避免深色背景影响纸面提亮
                        out = warp_image(self.img_small, src, dst, (pw, ph), self.n_points)
                        out = apply_color_mode(out, self.color_var.get())
                        # warp 会把目标点之外的画面内容也带进来，统一盖回背景色
                        out = _paint_uncovered(out, dst, self.n_points, fill)
                except cv2.error:
                    out = None
                    self.render_msg = "点位无效，无法生成结果"
                if out is not None:
                    self.right_bgr = out
                    self.right_photo = ImageTk.PhotoImage(
                        Image.fromarray(cv2.cvtColor(out, cv2.COLOR_BGR2RGB)))
                    self._right_photo_size = (pw, ph)
        if self.right_bgr is not None:
            hint = "校正结果 · %d × %d 像素" % (round(self.page_w * EXPORT_SCALE), round(self.page_h * EXPORT_SCALE))
            self._draft_key = self._draft_preview = None
        elif self.img_small is None:
            hint = "等待导入图片"
            self._draft_key = self._draft_preview = None
        elif self.render_msg:
            hint = "请检查控制点"
        elif len(self.src) < self.n_points:
            hint = "原图参考 · 请在左侧选点"
        else:
            hint = "原图参考 · 请补齐右侧目标点"
        self.preview_hint.configure(text=hint)
        if self.right_bgr is None:
            self.clean_preview.set(False)
        self.ocr_btn.configure(state="normal" if self.img_full is not None else "disabled")
        self.compress_btn.configure(state="normal" if self.right_bgr is not None else "disabled")
        self.clean_switch.configure(state="normal" if self.right_bgr is not None else "disabled")
        self.draw_right()
        self.update_status()

    def after_change(self):
        self.draw_left()
        self.render()

    # ------------------------------------------------------------ 撤回 / 重做
    def _capture_state(self):
        """把当前可编辑状态拍成快照；图片数组按引用保存，不复制像素。"""
        return {
            "img_full": self.img_full,
            "img_small": self.img_small,
            "img_path": self.img_path,
            "src": [[float(x), float(y)] for x, y in self.src],
            "dst": [[float(x), float(y)] for x, y in self.dst],
            "page_w": float(self.page_w),
            "page_h": float(self.page_h),
            "mode": self.mode_var.get(),
            "color": self.color_var.get(),
            "page": self.page_var.get(),
            "bg": self.bg_var.get(),
        }

    @staticmethod
    def _states_equal(a, b):
        for key in ("src", "dst", "mode", "color", "page", "bg", "img_path"):
            if a[key] != b[key]:
                return False
        return abs(a["page_w"] - b["page_w"]) < 1e-6 and \
            abs(a["page_h"] - b["page_h"]) < 1e-6

    def _reset_history(self):
        """打开新图 / 程序启动时，把当前状态作为历史起点。"""
        self._history = [self._capture_state()]
        self._hist_index = 0
        self._update_history_buttons()

    def _commit_history(self):
        """一次改动完成后调用；与上一个状态相同则不记录。"""
        if self._nudge_job is not None:
            try:
                self.root.after_cancel(self._nudge_job)
            except tk.TclError:
                pass
            self._nudge_job = None
        self._nudge_pending = False
        if self._restoring:
            return
        st = self._capture_state()
        if 0 <= self._hist_index < len(self._history):
            if self._states_equal(self._history[self._hist_index], st):
                return
        self._history = self._history[:self._hist_index + 1]
        self._history.append(st)
        if len(self._history) > self._history_limit:
            self._history = self._history[-self._history_limit:]
        self._hist_index = len(self._history) - 1
        self._update_history_buttons()

    def _restore_state(self, st):
        self._restoring = True
        try:
            self.img_full = st["img_full"]
            self.img_small = st["img_small"]
            self.img_path = st["img_path"]
            self.src = [[float(x), float(y)] for x, y in st["src"]]
            self.dst = [[float(x), float(y)] for x, y in st["dst"]]
            self.drag = None
            self.sel = None
            self._hover = None
            self._left_cache_shape = None
            self.page_w, self.page_h = float(st["page_w"]), float(st["page_h"])
            self.mode_var.set(st["mode"])
            self.color_var.set(st["color"])
            self.page_var.set(st["page"])
            self.bg_var.set(st["bg"])
            values = list(self.bg_box.cget("values"))
            if st["bg"] not in values:
                values.append(st["bg"])
                self.bg_box.configure(values=values)
            self.template_active = bool(self.template and st["page"] == PAGE_TEMPLATE)
            self._update_template_ui()
            self._sync_swatch()
            if self.img_path:
                self.root.title("King校正 · %s" % os.path.basename(self.img_path))
            else:
                self.root.title("King校正 · 仿射 / 透射")
        finally:
            self._restoring = False
        self.after_change()

    def can_undo(self):
        return self._hist_index > 0

    def can_redo(self):
        return self._hist_index < len(self._history) - 1

    def _update_history_buttons(self):
        """按钮始终可点击；没有可撤回/重做的操作时点击会给提示。

        之前这里把按钮设成 disabled，用户看到灰色按钮会以为程序坏了；
        而且 disabled 状态下点击没有任何反馈，更难判断问题在哪。
        """
        for btn in (getattr(self, "undo_btn", None),
                    getattr(self, "redo_btn", None)):
            if btn is None:
                continue
            try:
                btn.state(["!disabled"])
            except tk.TclError:
                pass

    def _history_hint(self, which):
        """鼠标移到撤回/重做上时，先把当前能不能用说清楚。"""
        if which == "undo":
            text = "撤回：可撤回上一步操作" if self.can_undo() \
                else "撤回：暂无可撤回的操作"
        else:
            text = "重做：可恢复刚才撤回的操作" if self.can_redo() \
                else "重做：暂无可重做的操作，请先点「撤回」"
        self.status_var.set(text)

    def _flush_nudge(self):
        """把还没落库的方向键微调合并进历史，避免它晚到后清空重做栈。"""
        if self._nudge_job is not None:
            try:
                self.root.after_cancel(self._nudge_job)
            except tk.TclError:
                pass
            self._nudge_job = None
        if self._nudge_pending:
            self._nudge_pending = False
            self._commit_history()

    def undo(self):
        self._flush_nudge()
        if not self.can_undo():
            self.flash("没有可撤回的操作", 2000)
            self.toast("没有可撤回的操作")
            return
        self._hist_index -= 1
        self._restore_state(self._history[self._hist_index])
        self._update_history_buttons()
        self.flash("已撤回", 1300)
        self.toast("已撤回")

    def redo(self):
        self._flush_nudge()
        if not self.can_redo():
            self.flash("没有可重做的操作，请先点「撤回」", 2200)
            self.toast("没有可重做的操作\n请先点「撤回」", 1800)
            return
        self._hist_index += 1
        self._restore_state(self._history[self._hist_index])
        self._update_history_buttons()
        self.flash("已重做", 1300)
        self.toast("已重做")

    # ------------------------------------------------------------ 鼠标交互
    def on_press(self, event, which, button):
        if which == "dst" and self.clean_preview.get():
            self.flash("关闭右上角的「净图预览」即可调整目标点")
            return
        if which == "src":
            g = self._left_geom()
            if g is None:
                return
            pts = self.src
            max_w, max_h = self._left_dims()
        else:
            g = self._page_geom()
            if g is None:
                return
            pts = self.dst
            max_w, max_h = self.page_w, self.page_h

        s, ox, oy, dw, dh = g
        idx = self._hit_index(pts, event.x, event.y, s, ox, oy)
        if idx is not None:
            if button == 3:
                pts.pop(idx)
                if which == "src" and idx < len(self.dst):
                    self.dst.pop(idx)
                self.drag = None
                self.sel = None
                if which == "src":
                    self._refresh_auto_page()
                self.after_change()
                self._commit_history()
            else:
                self._drag_changed = False
                self.drag = (which, idx)
                self.sel = (which, idx)
                canvas = self.cv_left if which == "src" else self.cv_right
                try:
                    canvas.focus_set()
                except tk.TclError:
                    pass
                self.redraw()
            return

        if button == 3:
            return
        if len(pts) >= self.n_points:
            self.flash("%s只需 %d 个点，可拖动微调或右键删除"
                       % (self.mode_name(), self.n_points))
            return

        x, y = (event.x - ox) / s, (event.y - oy) / s
        # 落在图片 / 纸面外的黑色边距时，自动吸附到最近的边界，四角更容易选中
        x = min(max(x, 0.0), float(max_w))
        y = min(max(y, 0.0), float(max_h))
        pts.append([x, y])
        self.drag = None
        self.sel = (which, len(pts) - 1)
        if which == "src":
            self._refresh_auto_page()
        fixed = self._fix_point_order()
        if fixed:
            self.sel = self._index_near(which, x, y)
        if which == "src" and self.img_small is not None and len(self.src) == self.n_points and not self.dst:
            self.auto_targets()
            return
        self.after_change()
        self._commit_history()
        if fixed:
            # 放在 after_change 之后，否则会被 update_status 的常规提示覆盖
            self.flash("点位顺序交叉，已自动整理为 1→2→3→4", 2600)

    def on_drag(self, event, which):
        if not self.drag or self.drag[0] != which:
            return
        i = self.drag[1]
        if which == "src":
            g = self._left_geom()
            if g is None:
                return
            s, ox, oy, dw, dh = g
            iw, ih = self._left_dims()
            x = min(max((event.x - ox) / s, 0.0), float(iw))
            y = min(max((event.y - oy) / s, 0.0), float(ih))
            self.src[i] = [x, y]
            self._hover = (event.x, event.y)
        else:
            g = self._page_geom()
            if g is None:
                return
            s, px, py, pw, ph = g
            x = min(max((event.x - px) / s, 0.0), float(self.page_w))
            y = min(max((event.y - py) / s, 0.0), float(self.page_h))
            self.dst[i] = [x, y]
        self._drag_changed = True
        if self._drag_frame is None:
            self._drag_frame = self.root.after(16, self._draw_drag_frame)

    def _draw_drag_frame(self):
        self._drag_frame = None
        if self.drag:
            if self.drag[0] == "src":
                self.draw_left()
            else:
                self.draw_right()

    def on_release(self, event):
        if self.drag:
            if self._drag_frame is not None:
                self.root.after_cancel(self._drag_frame)
                self._drag_frame = None
            self.drag = None
            if not self._drag_changed:
                self.redraw()
                return
            fixed = self._fix_point_order()
            if fixed:
                self.sel = None
            self.after_change()
            self._commit_history()
            if fixed:
                self.flash("点位顺序交叉，已自动整理为 1→2→3→4", 2600)

    def _fix_point_order(self):
        """4 个点点序交叉时按绕质心的顺序摆正；返回是否改动过。"""
        if self.n_points != 4:
            return False
        changed = False
        if len(self.src) == 4 and quad_self_intersects(self.src):
            self.src = order_quad_points(self.src)
            changed = True
        if len(self.dst) == 4 and quad_self_intersects(self.dst):
            self.dst = order_quad_points(self.dst)
            changed = True
        return changed

    def _index_near(self, which, x, y):
        pts = self.src if which == "src" else self.dst
        best, best_d = None, None
        for i, (px, py) in enumerate(pts):
            d = (px - x) ** 2 + (py - y) ** 2
            if best_d is None or d < best_d:
                best, best_d = i, d
        return None if best is None else (which, best)

    def nudge(self, event, dx, dy):
        """方向键微调选中的点：1 像素，Shift 时 10 像素。"""
        try:
            focused = self.root.focus_get()
        except Exception:  # noqa: BLE001
            focused = None
        if isinstance(focused, ttk.Combobox):
            return None
        if not self.sel:
            return None
        which, i = self.sel
        if which == "dst" and self.clean_preview.get():
            return "break"
        pts = self.src if which == "src" else self.dst
        if i >= len(pts):
            self.sel = None
            return None
        step = 10.0 if (int(getattr(event, "state", 0)) & 0x0001) else 1.0
        if which == "src":
            max_w, max_h = self._left_dims()
        else:
            max_w, max_h = float(self.page_w), float(self.page_h)
        x = min(max(pts[i][0] + dx * step, 0.0), float(max_w))
        y = min(max(pts[i][1] + dy * step, 0.0), float(max_h))
        if x == pts[i][0] and y == pts[i][1]:
            return "break"
        pts[i] = [x, y]
        self.after_change()
        self._schedule_nudge_commit()
        return "break"

    def _schedule_nudge_commit(self):
        # 连按方向键时合并成一步历史，避免 80 步上限被 1 像素的移动占满
        self._nudge_pending = True
        if self._nudge_job is not None:
            try:
                self.root.after_cancel(self._nudge_job)
            except tk.TclError:
                pass
        self._nudge_job = self.root.after(NUDGE_COMMIT_MS, self._commit_nudge)

    def _commit_nudge(self):
        self._nudge_job = None
        if self._nudge_pending:
            self._nudge_pending = False
            self._commit_history()

    # ------------------------------------------------------------ 工具栏动作
    def open_image(self):
        path = filedialog.askopenfilename(
            title="选择文档照片", initialdir=self.last_dir,
            filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp"),
                       ("所有文件", "*.*")])
        if path:
            self.last_dir = os.path.dirname(path)
            self.open_path(path)

    def _drop_image(self, event):
        paths = self.root.tk.splitlist(event.data)
        if len(paths) != 1:
            self.flash("每次请拖入一张图片", 3000)
            return REFUSE_DROP
        path = os.path.normpath(paths[0])
        if not os.path.isfile(path):
            self.flash("请拖入图片文件", 3000)
            return REFUSE_DROP
        self.root.after_idle(self.open_path, path)
        return COPY

    def open_path(self, path):
        img = imread_unicode(path)
        if img is None:
            messagebox.showerror("打开失败", "无法读取该图片文件：\n%s" % path)
            return
        self._install_image(img, path)

    def paste_image(self):
        """从剪贴板粘贴截图 / 复制的图片文件（Ctrl+V）。"""
        try:
            from PIL import ImageGrab
            data = ImageGrab.grabclipboard()
        except Exception as exc:  # noqa: BLE001
            self.flash("读取剪贴板失败：%s" % exc, 3600)
            return
        if isinstance(data, Image.Image):
            rgb = np.asarray(data.convert("RGB"))
            if rgb.size == 0:
                self.flash("剪贴板里的图片是空的", 3200)
                return
            self._install_image(cv2.cvtColor(rgb, cv2.COLOR_RGB2BGR), None)
            h, w = self.img_full.shape[:2]
            self.flash("已从剪贴板粘贴图片（%d × %d）" % (w, h), 3200)
            return
        if isinstance(data, (list, tuple)):
            exts = tuple(IMAGE_FILE_TYPES.replace("*", "").split())
            for item in data:
                if isinstance(item, str) and os.path.isfile(item) \
                        and item.lower().endswith(exts):
                    self.open_path(item)
                    return
        self.flash("剪贴板里没有图片，先截图或复制图片，再按 Ctrl+V", 3800)

    def _install_image(self, img, path):
        """装载一张 BGR 图；换图不清空位点，源点按比例搬到新图。"""
        old_w, old_h = self._left_dims()
        old_page = (self.page_w, self.page_h)
        self._draft_key = None
        self.img_full = img
        self.img_path = path
        h, w = img.shape[:2]
        scale = min(1.0, PREVIEW_MAX / float(max(w, h)))
        if scale < 1.0:
            self.img_small = cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))),
                                        interpolation=cv2.INTER_AREA)
        else:
            self.img_small = img.copy()

        self.drag = None
        self.sel = None
        self._hover = None
        self._left_cache_shape = None
        nw, nh = self.img_small.shape[1], self.img_small.shape[0]
        if self.template_active and self.template:
            # 模板模式：新原图直接套模板位点 / 纸张 / 色彩 / 背景
            self._apply_template_settings()
            self._apply_template_points()
        else:
            if self.src:
                self.src = [[x / old_w * nw, y / old_h * nh] for x, y in self.src]
            # 「按原图比例」需要跟着新图重新算纸面尺寸
            if self.page_var.get() == PAGE_AUTO:
                self.page_w, self.page_h = self.page_size()
            if self.dst and (self.page_w, self.page_h) != old_page:
                rx = float(self.page_w) / old_page[0]
                ry = float(self.page_h) / old_page[1]
                self.dst = [[x * rx, y * ry] for x, y in self.dst]
        title = os.path.basename(path) if path else "剪贴板图片"
        self.root.title("King校正 · %s" % title)
        self.after_change()
        # 新图的结果还没保存过
        self._saved_signature = None
        # 换图后从新图重新开始记录，避免撤回跨到上一张照片
        self._reset_history()

    # ------------------------------------------------------------ 模板
    def _sync_page_values(self):
        """纸张下拉框：有模板时多一个「模板比例」。"""
        if not hasattr(self, "page_box"):
            return
        values = list(PAGE_PRESETS) + [PAGE_AUTO]
        if self.template:
            values.append(PAGE_TEMPLATE)
        self.page_box.configure(values=values)

    def _update_template_ui(self):
        if not hasattr(self, "tpl_btn"):
            return
        active = bool(self.template and self.template_active)
        try:
            self.tpl_btn.configure(text="模板 ●" if active else "模板")
            # 「套用到当前原图」始终可点：手动调过位点后可以一键恢复模板
            self.tpl_menu.entryconfigure(
                1, state="normal" if self.template else "disabled")
            self.tpl_menu.entryconfigure(
                2, state="normal" if active else "disabled")
            self.tpl_menu.entryconfigure(
                4, state="normal" if self.template else "disabled")
        except tk.TclError:
            pass

    def import_template(self):
        """导入现成的「原图 + 输出」，自动推算位点并保存为模板。"""
        src_path = filedialog.askopenfilename(
            title="选择模板原图（校正前）",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp"),
                       ("所有文件", "*.*")])
        if not src_path:
            return
        out_path = filedialog.askopenfilename(
            title="选择模板输出（校正后）",
            filetypes=[("图片", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.webp"),
                       ("所有文件", "*.*")])
        if not out_path:
            return
        self._learn_template(src_path, out_path)

    def _learn_template(self, src_path, out_path):
        src_img = imread_unicode(src_path)
        out_img = imread_unicode(out_path)
        if src_img is None or out_img is None:
            messagebox.showerror("模板生成失败", "无法读取所选图片，请换一张再试。")
            return
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            tpl, src_auto, out_auto = self._build_template(src_img, out_img)
        except Exception as exc:  # noqa: BLE001
            messagebox.showerror("模板生成失败", str(exc))
            return
        finally:
            self.root.configure(cursor="")

        tpl["source_name"] = os.path.basename(src_path)
        tpl["output_name"] = os.path.basename(out_path)
        tpl["created"] = time.strftime("%Y-%m-%d %H:%M:%S")
        self.template = tpl
        self.template_active = True
        save_err = ""
        try:
            self._save_template(tpl)
        except Exception as exc:  # noqa: BLE001
            save_err = str(exc)
        self._sync_page_values()
        self._update_template_ui()

        # 立刻套用一次：工具栏直接显示模板的纸张 / 色彩 / 背景，
        # 已经打开图片时连位点一起铺上，方便直接看效果
        self._apply_template_settings()
        if self.img_small is not None:
            self._apply_template_points()
        self.after_change()
        self._commit_history()

        notes = []
        if not src_auto:
            notes.append("原图未识别到明显文档边缘，已按整幅图计算源点位。")
        if not out_auto:
            notes.append("输出图未识别到明显纸面边缘，已按整幅图计算输出布局。")
        if save_err:
            notes.append("模板已生成，但写入配置失败：%s" % save_err)
        note = ("\n" + "\n".join(notes)) if notes else ""
        color_label = COLOR_MODES.get(tpl["color"], "原色")
        self.flash("模板已生成：4 点 · %d×%d · %s"
                   % (tpl["page_w"], tpl["page_h"], color_label), 4200)
        messagebox.showinfo(
            "模板已生成",
            "模板已保存，之后打开原图会自动套用。\n\n"
            "点数：4 点透射\n输出尺寸：%d × %d\n色彩：%s\n背景：%s\n\n"
            "提示：之后导入的原图尽量保持与模板原图相同的取景（角度、距离、位置），"
            "位点会更准。%s"
            % (tpl["page_w"], tpl["page_h"], color_label,
               tpl["bg"], note))

    def _template_quad(self, img):
        """给模板找边：普通找边优先，整幅图时再试白底纸面识别。"""
        quad = detect_document_quad(img)
        h, w = img.shape[:2]
        full = quad is not None and (
            float(quad[:, 0].min()) <= 0.02 * w and
            float(quad[:, 0].max()) >= 0.98 * w and
            float(quad[:, 1].min()) <= 0.02 * h and
            float(quad[:, 1].max()) >= 0.98 * h)
        if quad is None or full:
            alt = detect_page_on_white(img)
            if alt is not None and region_contrast(img, alt) < 18.0:
                # 找到的是纸面里的文字块，不是纸的边：整幅图本来就是纸
                alt = None
            if alt is None:
                alt = detect_page_on_flat(img)
                if alt is not None and region_contrast(img, alt) < 18.0:
                    alt = None
            if alt is not None:
                return _order_quad(alt), True
        if quad is not None:
            return _order_quad(quad), True
        return self._full_quad(img), False

    def _build_template(self, src_img, out_img):
        """从原图 / 输出图推算模板，返回 (模板字典, 原图是否自动找到边, 输出是否自动找到边)。"""
        quad, src_auto = self._template_quad(src_img)
        sh, sw = src_img.shape[:2]
        src_frac = [[min(max(float(x) / max(1, sw - 1), 0.0), 1.0),
                     min(max(float(y) / max(1, sh - 1), 0.0), 1.0)]
                    for x, y in quad]

        oquad, out_auto = self._template_quad(out_img)
        oh, ow = out_img.shape[:2]
        dst_frac = [[min(max(float(x) / max(1, ow - 1), 0.0), 1.0),
                     min(max(float(y) / max(1, oh - 1), 0.0), 1.0)]
                    for x, y in oquad]

        if polygon_area(src_frac) < 1e-5:
            raise ValueError("原图中的有效范围太小，无法生成模板。")
        if polygon_area(dst_frac) < 1e-5:
            raise ValueError("输出图中的有效范围太小，无法生成模板。")

        # 纸面整体倾斜时，光靠几何顺序分不清哪条边是“上”，
        # 四种起点各渲一版，选和模板输出最接近的那一种。
        dst_frac = self._choose_dst_rotation(src_img, src_frac, dst_frac, out_img)

        # 输出图可能是「斜纸面 + 黑底/白底/彩色底」混在一起，单靠找纸边
        # 往往对不准。若原图和输出图能匹配上足够多的特征点，直接用单应
        # 变换把原图四点投到输出图上，这种方法对旋转、页边距、透视都准。
        matched = self._match_template_homography(src_img, src_frac, out_img)
        if matched is not None:
            try:
                score_new = self._template_layout_score(
                    src_img, src_frac, matched, out_img)
                score_old = self._template_layout_score(
                    src_img, src_frac, dst_frac, out_img)
            except Exception:  # noqa: BLE001
                score_new = score_old = None
            if score_old is None or (score_new is not None and score_new < score_old):
                dst_frac = matched
                out_auto = True

        page_w, page_h = page_size_for_dims(PAGE_AUTO, ow, oh)
        color = self._guess_template_color(src_img, src_frac, dst_frac, out_img)
        bg = self._guess_template_bg(out_img, dst_frac)
        tpl = {
            "version": 1,
            "points": 4,
            "src": src_frac,
            "dst": dst_frac,
            "page_w": int(page_w),
            "page_h": int(page_h),
            "color": color,
            "bg": bg,
        }
        return tpl, src_auto, out_auto

    @staticmethod
    def _full_quad(img):
        h, w = img.shape[:2]
        return np.asarray([[0.0, 0.0], [w - 1.0, 0.0],
                           [w - 1.0, h - 1.0], [0.0, h - 1.0]], np.float32)

    @staticmethod
    def _resize_for_match(img, max_side=1400):
        h, w = img.shape[:2]
        scale = min(1.0, max_side / float(max(h, w)))
        if scale >= 1.0:
            return img, 1.0
        return cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))),
                          interpolation=cv2.INTER_AREA), scale

    def _match_template_homography(self, src_img, src_frac, out_img):
        """用特征点求「原图 → 输出图」的单应变换，返回输出图上的四点。

        模板输出经常是旋转、缩放、带页边距的，甚至背景一半黑一半白，
        单靠找纸边很难准。这里用 SIFT/ORB 找同名点，RANSAC 求单应，
        再把原图的四个源点投到输出图上。匹配不可靠时返回 None。
        """
        try:
            s1, ss = self._resize_for_match(src_img)
            s2, so = self._resize_for_match(out_img)
            g1 = cv2.cvtColor(s1, cv2.COLOR_BGR2GRAY)
            g2 = cv2.cvtColor(s2, cv2.COLOR_BGR2GRAY)
            if hasattr(cv2, "SIFT_create"):
                det = cv2.SIFT_create(nfeatures=12000, contrastThreshold=0.004,
                                      edgeThreshold=12)
                norm = cv2.NORM_L2
            else:
                det = cv2.ORB_create(nfeatures=12000)
                norm = cv2.NORM_HAMMING
            k1, d1 = det.detectAndCompute(g1, None)
            k2, d2 = det.detectAndCompute(g2, None)
            if d1 is None or d2 is None or len(k1) < 12 or len(k2) < 12:
                return None
            matches = cv2.BFMatcher(norm).knnMatch(d1, d2, k=2)
            good = [m for m, n in matches if m.distance < 0.75 * n.distance]
            if len(good) < 12:
                return None
            p1 = np.float32([k1[m.queryIdx].pt for m in good]).reshape(-1, 1, 2)
            p2 = np.float32([k2[m.trainIdx].pt for m in good]).reshape(-1, 1, 2)
            method = getattr(cv2, "USAC_MAGSAC", cv2.RANSAC)
            H, mask = cv2.findHomography(p1, p2, method, 4.0,
                                         maxIters=5000, confidence=0.999)
            if H is None or mask is None:
                return None
            mask = mask.ravel() > 0
            inliers = int(mask.sum())
            if inliers < 20 or inliers < 0.12 * len(good):
                return None
            q1 = p1[mask].reshape(-1, 2)
            q2 = p2[mask].reshape(-1, 2)
            sp1 = q1.max(axis=0) - q1.min(axis=0)
            sp2 = q2.max(axis=0) - q2.min(axis=0)
            if sp1[0] < 0.25 * g1.shape[1] or sp1[1] < 0.25 * g1.shape[0]:
                return None
            if sp2[0] < 0.20 * g2.shape[1] or sp2[1] < 0.20 * g2.shape[0]:
                return None
            proj = cv2.perspectiveTransform(
                q1.reshape(-1, 1, 2), H).reshape(-1, 2)
            if float(np.median(np.linalg.norm(proj - q2, axis=1))) > 3.0:
                return None

            ks = np.array([[ss, 0, 0], [0, ss, 0], [0, 0, 1]], np.float64)
            ko = np.array([[so, 0, 0], [0, so, 0], [0, 0, 1]], np.float64)
            Hf = np.linalg.inv(ko) @ H @ ks
            sh, sw = src_img.shape[:2]
            oh, ow = out_img.shape[:2]
            src_px = np.asarray([[x * (sw - 1), y * (sh - 1)]
                                 for x, y in src_frac], np.float32)
            dst = cv2.perspectiveTransform(
                src_px.reshape(-1, 1, 2), Hf).reshape(-1, 2)
            dst[:, 0] = np.clip(dst[:, 0], 0.0, ow - 1.0)
            dst[:, 1] = np.clip(dst[:, 1], 0.0, oh - 1.0)
            if not cv2.isContourConvex(dst.astype(np.float32)):
                return None
            area = polygon_area(dst) / float(ow * oh)
            if area < 0.03 or area > 1.10:
                return None
            sides = [float(np.linalg.norm(dst[i] - dst[(i + 1) % 4]))
                     for i in range(4)]
            if min(sides) < 0.05 * max(sides):
                return None
            return [[float(x) / max(1, ow - 1), float(y) / max(1, oh - 1)]
                    for x, y in dst]
        except (cv2.error, ValueError, np.linalg.LinAlgError):
            return None

    def _template_layout_score(self, src_img, src_frac, dst_frac, out_img):
        """把原图按给定位点渲到输出尺寸，和模板输出图比灰度差。"""
        oh, ow = out_img.shape[:2]
        scale = min(1.0, 720.0 / float(max(ow, oh)))
        tw = max(1, int(round(ow * scale)))
        th = max(1, int(round(oh * scale)))
        target = cv2.resize(out_img, (tw, th), interpolation=cv2.INTER_AREA) \
            if scale < 1.0 else out_img
        sh, sw = src_img.shape[:2]
        src = np.asarray([[x * max(1, sw - 1), y * max(1, sh - 1)]
                          for x, y in src_frac], np.float32)
        dst = np.asarray([[x * max(1, tw - 1), y * max(1, th - 1)]
                          for x, y in dst_frac], np.float32)
        base = warp_image(src_img, src, dst, (tw, th), 4,
                          interpolation=cv2.INTER_AREA)
        gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY).astype(np.int16)
        gray_t = cv2.cvtColor(target, cv2.COLOR_BGR2GRAY).astype(np.int16)
        return float(np.abs(gray - gray_t).mean())

    def _choose_dst_rotation(self, src_img, src_frac, dst_frac, out_img):
        """确定输出纸面的朝向。

        用户拍的模板输出常常整张纸是斜的，`_order_quad` 只能按屏幕位置
        从“最上面”那个角开始排，无法知道它其实是纸的左上角还是右上角。
        把四个点循环错开各渲染一次，和输出图最接近的那个顺序就是对的。
        """
        if len(dst_frac) != 4:
            return dst_frac
        oh, ow = out_img.shape[:2]
        scale = min(1.0, 720.0 / float(max(ow, oh)))
        tw = max(1, int(round(ow * scale)))
        th = max(1, int(round(oh * scale)))
        target = cv2.resize(out_img, (tw, th), interpolation=cv2.INTER_AREA) \
            if scale < 1.0 else out_img
        gray_t = cv2.cvtColor(target, cv2.COLOR_BGR2GRAY).astype(np.int16)
        sh, sw = src_img.shape[:2]
        src = np.asarray([[x * max(1, sw - 1), y * max(1, sh - 1)]
                          for x, y in src_frac], np.float32)
        best = [list(p) for p in dst_frac]
        best_score = None
        for k in range(4):
            cand = [list(p) for p in dst_frac[k:]] + \
                   [list(p) for p in dst_frac[:k]]
            dst = np.asarray([[x * max(1, tw - 1), y * max(1, th - 1)]
                              for x, y in cand], np.float32)
            try:
                base = warp_image(src_img, src, dst, (tw, th), 4,
                                  interpolation=cv2.INTER_AREA)
            except cv2.error:
                continue
            gray = cv2.cvtColor(base, cv2.COLOR_BGR2GRAY).astype(np.int16)
            score = float(np.abs(gray - gray_t).mean())
            if best_score is None or score < best_score - 1e-6:
                best, best_score = cand, score
        return best

    def _guess_template_color(self, src_img, src_frac, dst_frac, out_img):
        """把原图按模板位点渲成原色 / 扫描两版，取更接近模板输出的一版。"""
        oh, ow = out_img.shape[:2]
        scale = min(1.0, 720.0 / float(max(ow, oh)))
        tw = max(1, int(round(ow * scale)))
        th = max(1, int(round(oh * scale)))
        target = cv2.resize(out_img, (tw, th), interpolation=cv2.INTER_AREA) \
            if scale < 1.0 else out_img
        sh, sw = src_img.shape[:2]
        src = np.asarray([[x * max(1, sw - 1), y * max(1, sh - 1)]
                          for x, y in src_frac], np.float32)
        dst = np.asarray([[x * max(1, tw - 1), y * max(1, th - 1)]
                          for x, y in dst_frac], np.float32)
        try:
            base = warp_image(src_img, src, dst, (tw, th), 4,
                              interpolation=cv2.INTER_AREA)
        except cv2.error:
            return "original"

        def score(img):
            gray_a = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY).astype(np.int16)
            gray_b = cv2.cvtColor(target, cv2.COLOR_BGR2GRAY).astype(np.int16)
            gray_diff = float(np.abs(gray_a - gray_b).mean())
            color_diff = float(np.abs(img.astype(np.int16) -
                                     target.astype(np.int16)).mean())
            return gray_diff + 0.5 * color_diff

        candidates = [("original", base)]
        # 模板输出本身是灰度的，就不用再拿彩色扫描去比，避免把扫描件判成彩色
        if color_content_ratio(target) >= COLOR_RATIO_MIN:
            candidates.append(("color_scan", color_scan_enhance(base)))
        candidates.append(("scan", scan_enhance(base)))
        return min(candidates, key=lambda item: score(item[1]))[0]

    def _guess_template_bg(self, out_img, dst_frac):
        """取输出图里内容范围之外的颜色作为背景色。"""
        oh, ow = out_img.shape[:2]
        pts = np.asarray([[x * max(1, ow - 1), y * max(1, oh - 1)]
                          for x, y in dst_frac], np.float32)
        mask = np.zeros((oh, ow), np.uint8)
        cv2.fillPoly(mask, [np.int32(np.round(pts))], 255)
        outside = out_img[mask == 0]
        if outside.shape[0] < max(64, int(oh * ow * 0.004)):
            # 输出几乎被内容占满时，退而取四边 2% 的像素
            band = max(1, min(oh, ow) // 50)
            outside = np.concatenate([
                out_img[:band].reshape(-1, 3), out_img[-band:].reshape(-1, 3),
                out_img[:, :band].reshape(-1, 3), out_img[:, -band:].reshape(-1, 3),
            ], axis=0)
        if outside.size == 0:
            return "白"
        b, g, r = [float(v) for v in np.median(outside.reshape(-1, 3), axis=0)]
        rgb = (int(round(r)), int(round(g)), int(round(b)))
        best_name, best_d = "白", None
        for name, preset in BG_PRESETS.items():
            d = max(abs(rgb[i] - preset[i]) for i in range(3))
            if best_d is None or d < best_d:
                best_name, best_d = name, d
        if best_d is not None and best_d <= 10:
            return best_name
        return "#%02X%02X%02X" % rgb

    def _apply_template_settings(self):
        """把模板的纸张 / 色彩 / 背景套到当前界面。"""
        tpl = self.template
        if not tpl:
            return
        self.mode_var.set("perspective" if int(tpl.get("points", 4)) == 4 else "affine")
        color = tpl.get("color", "original")
        self.color_var.set(color if color in COLOR_MODES else "original")
        bg = tpl.get("bg") or "白"
        values = list(self.bg_box.cget("values"))
        if bg not in values:
            values.append(bg)
            self.bg_box.configure(values=values)
        self.bg_var.set(bg)
        self._sync_swatch()
        self.page_var.set(PAGE_TEMPLATE)
        self.page_w = int(tpl.get("page_w", 1000))
        self.page_h = int(tpl.get("page_h", 1414))

    def _apply_template_points(self):
        """把模板的归一化位点铺到当前原图 / 纸面上。"""
        tpl = self.template
        if not tpl or self.img_small is None:
            return
        if len(tpl.get("src", [])) != self.n_points or len(tpl.get("dst", [])) != self.n_points:
            return
        w, h = self._left_dims()
        self.src = [[min(max(float(fx), 0.0), 1.0) * w,
                     min(max(float(fy), 0.0), 1.0) * h]
                    for fx, fy in tpl["src"]]
        self.dst = [[min(max(float(fx), 0.0), 1.0) * self.page_w,
                     min(max(float(fy), 0.0), 1.0) * self.page_h]
                    for fx, fy in tpl["dst"]]
        self.drag = None
        self.sel = None

    def apply_template(self):
        if not self.template:
            self.flash("还没有保存的模板")
            return
        self.template_active = True
        self._sync_page_values()
        self._apply_template_settings()
        self._apply_template_points()
        self.after_change()
        self._commit_history()
        self._update_template_ui()
        if self.img_small is None:
            self.flash("模板已启用，打开原图后会自动套用", 3200)
        else:
            self.flash("已把模板套用到当前原图；之后打开原图也会自动套用", 3200)

    def disable_template(self):
        if not self.template_active:
            return
        self.template_active = False
        if self.page_var.get() == PAGE_TEMPLATE:
            old_w, old_h = self.page_w, self.page_h
            self.page_var.set(PAGE_AUTO)
            w, h = self.page_size()
            if self.dst and old_w > 0 and old_h > 0:
                self.dst = [[x * w / float(old_w), y * h / float(old_h)]
                            for x, y in self.dst]
            self.page_w, self.page_h = w, h
        self.after_change()
        self._commit_history()
        self._update_template_ui()
        self.flash("已停用模板", 2000)

    def delete_template(self):
        if not self.template:
            self.flash("还没有保存的模板")
            return
        if not messagebox.askyesno(
                "删除模板",
                "确定删除已保存的模板吗？\n删除后需要重新用「原图 + 输出」生成。",
                parent=self.root):
            return
        try:
            path = template_store_path()
            if os.path.exists(path):
                os.remove(path)
        except OSError as exc:
            messagebox.showerror("删除失败", str(exc))
            return
        self.template = None
        self.template_active = False
        if self.page_var.get() == PAGE_TEMPLATE:
            old_w, old_h = self.page_w, self.page_h
            self.page_var.set(PAGE_AUTO)
            w, h = self.page_size()
            if self.dst and old_w > 0 and old_h > 0:
                self.dst = [[x * w / float(old_w), y * h / float(old_h)]
                            for x, y in self.dst]
            self.page_w, self.page_h = w, h
        self._sync_page_values()
        self._update_template_ui()
        self.after_change()
        self._commit_history()
        self.flash("已删除模板", 2000)

    def _load_template(self):
        try:
            with open(template_store_path(), "r", encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError):
            return None
        if not isinstance(data, dict):
            return None
        try:
            points = int(data.get("points", 4))
            src = [[float(p[0]), float(p[1])] for p in data["src"]]
            dst = [[float(p[0]), float(p[1])] for p in data["dst"]]
            page_w = int(data.get("page_w", 0))
            page_h = int(data.get("page_h", 0))
        except (KeyError, TypeError, ValueError, IndexError):
            return None
        if points not in (3, 4) or len(src) != points or len(dst) != points \
                or page_w <= 0 or page_h <= 0:
            return None
        data["points"] = points
        data["src"] = src
        data["dst"] = dst
        data["page_w"] = page_w
        data["page_h"] = page_h
        if data.get("color") not in COLOR_MODES:
            data["color"] = "original"
        data["bg"] = data.get("bg") or "白"
        return data

    def _save_template(self, tpl):
        path = template_store_path()
        folder = os.path.dirname(path)
        if folder:
            os.makedirs(folder, exist_ok=True)
        temp = path + ".tmp"
        with open(temp, "w", encoding="utf-8") as f:
            json.dump(tpl, f, ensure_ascii=False, indent=2)
        os.replace(temp, path)

    def on_mode_change(self):
        if self.template_active and self.template \
                and self.n_points != int(self.template.get("points", 4)):
            self.template_active = False
            if self.page_var.get() == PAGE_TEMPLATE:
                self.page_var.set(PAGE_AUTO)
            self._update_template_ui()
        n = self.n_points
        while len(self.src) > n:
            self.src.pop()
        while len(self.dst) > n:
            self.dst.pop()
        self.drag = None
        self._refresh_auto_page()
        self.after_change()
        self._commit_history()

    def on_color_change(self):
        self.render()
        self._commit_history()

    def bg_rgb(self):
        name = self.bg_var.get()
        if name in BG_PRESETS:
            return BG_PRESETS[name]
        s = name.lstrip("#")
        if len(s) == 6:
            try:
                return tuple(int(s[i:i + 2], 16) for i in (0, 2, 4))
            except ValueError:
                pass
        return (255, 255, 255)

    def bg_bgr(self):
        r, g, b = self.bg_rgb()
        return (b, g, r)

    def bg_hex(self):
        r, g, b = self.bg_rgb()
        return "#%02x%02x%02x" % (r, g, b)

    def _sync_swatch(self):
        rgb = self.bg_rgb()
        self.bg_swatch.configure(bg="#%02x%02x%02x" % rgb,
                                 fg="#ffffff" if sum(rgb) < 360 else "#333333")

    def pick_bg_color(self):
        rgb, _ = colorchooser.askcolor(color=self.bg_hex(),
                                       title="选择输出背景色")
        if rgb is None:
            return
        rgb = tuple(int(round(v)) for v in rgb)
        label = "#%02X%02X%02X" % rgb
        values = list(self.bg_box.cget("values"))
        if label not in values:
            values.append(label)
            self.bg_box.configure(values=values)
        self.bg_var.set(label)
        self._sync_swatch()
        self.render()
        self._commit_history()

    def on_bg_change(self):
        self._sync_swatch()
        self.render()
        self._commit_history()

    def on_page_change(self):
        if self.page_var.get() == PAGE_TEMPLATE:
            if self.template:
                self.template_active = True
            else:
                self.page_var.set(PAGE_AUTO)
        elif self.template_active:
            # 手动换纸张 = 退出模板模式，避免模板位点和纸面比例对不上
            self.template_active = False
        w, h = self.page_size()
        if (len(self.src) == len(self.dst) == self.n_points and not self.template_active
                and any(np.allclose(self.dst, paper_targets(self.page_w, self.page_h, self.src, policy))
                        for policy in ("铺满", "留白"))):
            self.dst = paper_targets(w, h, self.src, self.page_var.get())
        elif self.dst:
            rw, rh = float(w) / self.page_w, float(h) / self.page_h
            self.dst = [[x * rw, y * rh] for x, y in self.dst]
        self.page_w, self.page_h = w, h
        self._update_template_ui()
        self.after_change()
        self._commit_history()

    def auto_detect(self):
        """自动识别文档边缘，填好源点并直接把目标点放到纸面四角。"""
        if self.img_small is None:
            self.flash("请先打开图片")
            return
        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            quad = detect_document_quad(self.img_small)
        finally:
            self.root.configure(cursor="")
        if quad is None:
            self.flash("没找到完整的文档边缘，请手动点选四角", 3200)
            return
        pts = [[float(x), float(y)] for x, y in quad]
        ih, iw = self.img_small.shape[:2]
        whole = all(x <= iw * 0.02 or x >= iw * 0.98 for x, _ in pts) and \
            all(y <= ih * 0.02 or y >= ih * 0.98 for _, y in pts)
        self.src = [pts[0], pts[1], pts[3]] if self.n_points == 3 else pts
        self.drag = None
        self._refresh_auto_page()
        self.auto_targets()
        if whole:
            self.flash("图片本身已是整页，已按整幅图校正，可拖动微调", 4200)
        elif self.n_points == 3:
            self.flash("已自动识别文档边缘（仿射取三个角），拖动控制点可微调", 3600)
        else:
            self.flash("已自动识别文档边缘，拖动控制点可微调", 3600)
        self._commit_history()

    def auto_targets(self):
        if len(self.src) < self.n_points:
            self.flash("请先在左侧选择 %d 个源点（当前 %d 个）"
                       % (self.n_points, len(self.src)))
            return
        w, h = float(self.page_w), float(self.page_h)
        self.dst = paper_targets(w, h, self.src, self.page_var.get())
        self.after_change()
        self._commit_history()

    def clear_points(self):
        """清空全部：原图、源点、目标点一起清掉（可撤回）。"""
        self.img_full = None
        self.img_small = None
        self.img_path = None
        self.src.clear()
        self.dst.clear()
        self.drag = None
        self.sel = None
        self._hover = None
        self.loupe_photo = None
        self._left_cache_shape = None
        self._saved_signature = None
        self._refresh_auto_page()
        self.root.title("King校正 · 仿射 / 透射")
        self.after_change()
        self._commit_history()

    # ------------------------------------------------------------ 退出与保存
    def _output_signature(self):
        """当前输出结果的状态指纹，用来判断导出后有没有再改动过。"""
        if self.right_bgr is None or self.img_small is None:
            return None

        def pts(items):
            return tuple((round(float(x), 2), round(float(y), 2))
                         for x, y in items)

        return (
            os.path.normcase(os.path.abspath(self.img_path or "")),
            pts(self.src), pts(self.dst),
            round(float(self.page_w), 2), round(float(self.page_h), 2),
            self.color_var.get(),
            tuple(int(v) for v in self.bg_bgr()),
        )

    def _mark_saved(self):
        self._saved_signature = self._output_signature()

    def _ask_save_on_close(self):
        """退出前的三选一：保存并退出 / 不保存 / 取消。"""
        win = tk.Toplevel(self.root)
        win.title("退出前保存")
        win.transient(self.root)
        win.resizable(False, False)

        frame = ttk.Frame(win, padding=(22, 18, 22, 16))
        frame.pack(fill="both", expand=True)
        ttk.Label(frame, text="当前校正结果还没有保存",
                  font=FONT_BD).pack(anchor="w")
        ttk.Label(frame, text="退出前是否保存为图片或可搜索 PDF？",
                  style="Hint.TLabel").pack(anchor="w", pady=(5, 16))

        btns = ttk.Frame(frame)
        btns.pack(fill="x")
        choice = {"value": "cancel"}

        def choose(value):
            choice["value"] = value
            win.destroy()

        save_btn = ttk.Button(btns, text="保存并退出",
                              command=lambda: choose("save"))
        save_btn.pack(side="right")
        ttk.Button(btns, text="不保存",
                   command=lambda: choose("discard")).pack(side="right", padx=(0, 8))
        ttk.Button(btns, text="取消",
                   command=lambda: choose("cancel")).pack(side="right", padx=(0, 8))

        win.protocol("WM_DELETE_WINDOW", lambda: choose("cancel"))
        win.bind("<Return>", lambda e: choose("save"))
        win.bind("<Escape>", lambda e: choose("cancel"))

        win.update_idletasks()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 3
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        try:
            win.grab_set()
            save_btn.focus_set()
        except tk.TclError:
            pass
        self.root.wait_window(win)
        return choice["value"]

    def on_close(self):
        """关闭窗口：输出图存在且没保存过时，先问要不要保存。"""
        if self.right_bgr is not None:
            sig = self._output_signature()
            if sig is not None and sig != self._saved_signature:
                choice = self._ask_save_on_close()
                if choice == "cancel":
                    return
                if choice == "save" and not self.export(silent=True):
                    # 保存对话框被取消 / 写入失败，都不退出，避免丢结果
                    return
        try:
            self.root.destroy()
        except tk.TclError:
            pass

    # ------------------------------------------------------------ 导出
    def _default_image_name(self):
        stem = os.path.splitext(os.path.basename(self.img_path))[0] if self.img_path else "剪贴板图片"
        return os.path.basename(unique_path(self.last_dir, stem, ".jpg", "_校正"))

    def export(self, silent=False):
        """导出当前结果；silent=True 用于退出前保存，不弹成功提示。"""
        if self.img_small is None or self.img_full is None:
            self.flash("请先打开图片")
            return False
        n = self.n_points
        if len(self.src) != n or len(self.dst) != n:
            self.flash("源点和目标点各需要 %d 个，当前源点 %d 个、目标点 %d 个"
                       % (n, len(self.src), len(self.dst)))
            return False
        if polygon_area(self.src) < 30 or polygon_area(self.dst) < 30:
            messagebox.showwarning("无法导出", "所选点位过于集中或共线，无法生成结果。")
            return False
        if quad_self_intersects(self.src) or quad_self_intersects(self.dst):
            messagebox.showwarning(
                "无法导出",
                "4 个点的顺序交叉了。\n请按 1→2→3→4 绕一圈：左上 → 右上 → 右下 → 左下。")
            return False

        path = filedialog.asksaveasfilename(
            title="保存校正结果", defaultextension=".jpg",
            initialdir=self.last_dir, initialfile=self._default_image_name(),
            filetypes=[("JPEG 图片", "*.jpg"), ("PNG 图片", "*.png"),
                       ("可搜索 PDF", "*.pdf")])
        if not path:
            return False

        self.root.configure(cursor="watch")
        self.root.update_idletasks()
        try:
            if path.lower().endswith(".pdf"):
                ew, eh, text_lines = self.export_to_pdf(path)
                detail = "\n文字层：%d 行（可搜索 / 可复制）" % text_lines
            else:
                ew, eh = self.export_to(path)
                detail = ""
        except Exception as exc:  # noqa: BLE001
            self.root.configure(cursor="")
            messagebox.showerror("导出失败", "写入文件失败：\n%s\n\n%s" % (path, exc))
            return False
        self.root.configure(cursor="")
        self.last_dir = os.path.dirname(path)

        self.flash("已导出：%s（%d × %d）" % (os.path.basename(path), ew, eh))
        if not silent:
            messagebox.showinfo("导出成功",
                                "校正结果已保存到：\n%s\n\n尺寸：%d × %d%s"
                                % (path, ew, eh, detail))
        return True

    def _deliver(self, kind):
        from concurrent.futures import ThreadPoolExecutor
        from tkinter import simpledialog
        corrected = self.right_bgr is not None
        if self.img_full is None or (kind == "jpeg" and not corrected):
            return
        name = os.path.splitext(os.path.basename(self.img_path or "文档"))[0]
        limit = None
        if kind == "jpeg":
            limit = simpledialog.askinteger("限大小导出", "JPEG 文件上限（KB）",
                                            initialvalue=500, minvalue=1, maxvalue=102400,
                                            parent=self.root)
            if limit is None:
                return
            path = filedialog.asksaveasfilename(parent=self.root, initialdir=self.last_dir,
                        initialfile=self._default_image_name(), defaultextension=".jpg",
                        filetypes=[("JPEG 图片", "*.jpg")])
            if not path:
                return
        full = self.img_full
        args = (self.img_small, full, list(map(list, self.src)), list(map(list, self.dst)),
                self.n_points, self.page_w, self.page_h, self.color_var.get(), self.bg_bgr())

        def process():
            image = render_document(*args)[0] if corrected else full
            if kind == "jpeg":
                return jpeg_with_limit(image, limit * 1024)
            return "\n".join(block[0] for block in ocr_text_blocks(image))

        win = tk.Toplevel(self.root)
        win.title("提取文字" if kind == "ocr" else "限大小导出")
        win.transient(self.root)
        win.grab_set()
        status = ttk.Label(win, padding=16, text="正在识别文字…" if kind == "ocr" else "正在压缩图片…")
        status.pack(fill="x")
        executor = ThreadPoolExecutor(max_workers=1)
        job = executor.submit(process)
        executor.shutdown(wait=False)
        win.protocol("WM_DELETE_WINDOW", lambda: self.root.bell() if not job.done() else win.destroy())

        def finish():
            if not win.winfo_exists():
                return
            if not job.done():
                win.after(80, finish)
                return
            try:
                result = job.result()
                if kind == "jpeg":
                    data, width, height = result
                    folder = os.path.dirname(path)
                    with tempfile.NamedTemporaryFile(dir=folder, delete=False) as file:
                        temp_path = file.name
                    try:
                        with open(temp_path, "wb") as file:
                            file.write(data)
                        os.replace(temp_path, path)
                    finally:
                        if os.path.exists(temp_path):
                            os.unlink(temp_path)
                    self.last_dir = folder
                    self._mark_saved()
                    self.flash(f"已导出 {width} × {height}，{len(data) / 1024:.1f} KB", 4200)
                    win.destroy()
                    return
            except Exception as exc:
                win.destroy()
                messagebox.showerror("处理失败", str(exc), parent=self.root)
                return
            status.configure(text=("校正图" if corrected else "原图") +
                             (" · 可直接校对识别文字" if result else " · 未识别到文字"))
            from tkinter.scrolledtext import ScrolledText
            editor = ScrolledText(win, width=54, height=16, wrap="word", font=FONT_UI)
            editor.pack(fill="both", expand=True, padx=12)
            editor.insert("1.0", result)
            buttons = ttk.Frame(win, padding=10)
            buttons.pack(fill="x")
            def copy_text():
                self.root.clipboard_clear()
                self.root.clipboard_append(editor.get("1.0", "end-1c"))
                status.configure(text="已复制文字")
            def save_text():
                target = filedialog.asksaveasfilename(parent=win, defaultextension=".txt",
                            initialdir=self.last_dir, initialfile=name + ".txt",
                            filetypes=[("UTF-8 文本", "*.txt")])
                if target:
                    try:
                        with open(target, "w", encoding="utf-8") as stream:
                            stream.write(editor.get("1.0", "end-1c"))
                        status.configure(text="已保存文本")
                    except OSError as exc:
                        messagebox.showerror("保存失败", str(exc), parent=win)
            ttk.Button(buttons, text="保存 TXT", command=save_text).pack(side="right")
            ttk.Button(buttons, text="复制文字", command=copy_text).pack(side="right", padx=6)
        win.after(80, finish)

    def export_to(self, path):
        """按原始分辨率生成校正图并写盘，返回输出尺寸 (w, h)。"""
        out, ew, eh = render_document(
            self.img_small, self.img_full, self.src, self.dst, self.n_points,
            self.page_w, self.page_h, self.color_var.get(), self.bg_bgr())
        if not imwrite_unicode(path, out):
            raise IOError("无法写入文件")
        self._mark_saved()
        return ew, eh

    def export_to_pdf(self, path):
        """生成单页可搜索 PDF：图片 + OCR 不可见文字层。

        返回 (宽, 高, 写入文字行数)。
        """
        out, ew, eh = render_document(
            self.img_small, self.img_full, self.src, self.dst, self.n_points,
            self.page_w, self.page_h, self.color_var.get(), self.bg_bgr())
        fd, tmp = tempfile.mkstemp(suffix=".jpg", prefix="king_ocr_")
        os.close(fd)
        pwin = None
        try:
            if not imwrite_unicode(tmp, out, quality=92):
                raise IOError("无法写入临时图片")
            pwin, pvar, _pbar = self._progress_window(1, "生成可搜索 PDF")
            if pvar is not None:
                pvar.set("正在识别文字…")
                try:
                    pwin.update()
                except tk.TclError:
                    pass
            _blocks, written = write_searchable_pdf([tmp], path, text_layer=True)
            self._mark_saved()
            return ew, eh, written
        finally:
            if pwin is not None:
                try:
                    pwin.grab_release()
                    pwin.destroy()
                except tk.TclError:
                    pass
            try:
                os.remove(tmp)
            except OSError:
                pass

    # ------------------------------------------------------------ 批量导出
    def batch_export(self):
        """多选图片 → 核对已选 → 选输出文件夹 → 按原图位点 / 自动识别 → JPG + PDF。"""
        draft = os.path.join(os.path.dirname(template_store_path()), "batch-review.json")
        self._review_points = {}
        if os.path.isfile(draft) and messagebox.askyesno("批量复核", "继续上次保存的批量任务？", parent=self.root):
            try:
                with open(draft, encoding="utf-8") as stream:
                    saved = json.load(stream)
                if saved["mode"] != self.mode_var.get():
                    messagebox.showinfo("批量复核", "请先切换为保存任务时的校正模式")
                    return
                self._review_points = saved["points"]
                self._batch_picker(saved["paths"])
            except (OSError, KeyError, ValueError) as exc:
                messagebox.showerror("读取任务失败", str(exc))
            return
        paths = filedialog.askopenfilenames(
            title="选择要批量校正的图片（按住 Ctrl 或 Shift 可多选）",
            initialdir=self.last_dir,
            filetypes=[("图片", IMAGE_FILE_TYPES), ("所有文件", "*.*")])
        if not paths:
            return
        self.last_dir = os.path.dirname(paths[0])
        self._batch_picker(list(paths))

    def _batch_picker(self, initial):
        """导出前的已选照片预览：数量、缩略图、添加 / 移除。"""
        win = tk.Toplevel(self.root)
        win.title("批量导出 · 已选照片")
        win.transient(self.root)
        win.resizable(False, False)

        paths, seen = [], set()
        thumb_cache = {}
        thumbs = []                 # 保持 PhotoImage 引用，避免被回收

        head = ttk.Frame(win, padding=(16, 13, 16, 0))
        head.pack(fill="x")
        count_var = tk.StringVar(value="已选择 0 张照片")
        ttk.Label(head, textvariable=count_var, font=FONT_BD).pack(anchor="w")
        ttk.Label(head, text="按住 Ctrl / Shift 可多选；点缩略图右上角「×」移除",
                  style="Hint.TLabel").pack(anchor="w", pady=(3, 0))
        ttk.Label(head, text=self._batch_setting_hint(),
                  style="Hint.TLabel").pack(anchor="w")
        src_hint = ttk.Label(head, text=self._batch_src_hint(), style="Hint.TLabel")
        warn_lbl = ttk.Label(head, text="", style="Warn.TLabel", wraplength=620)
        ratio_cache = {}

        def ratio_of(path):
            # 同一窗口里反复增删照片时不重复做边缘检测
            if path not in ratio_cache:
                ratio_cache[path] = self._template_match_ratio(path)
            return ratio_cache[path]

        def refresh_src_hint():
            src_hint.configure(text=self._batch_src_hint())
            if self._src_template_for_batch() is None or not self.batch_src_var.get() \
                    or not paths:
                warn_lbl.configure(text="")
                return
            text = self._batch_template_warning(paths, ratio_of)
            warn_lbl.configure(text=text)
            if text:
                warn_lbl.configure(wraplength=max(320, win.winfo_width() - 40))

        if self._src_template_for_batch() is not None:
            check_text = "沿用模板原图位点" \
                if (self.template_active and self.template) else "沿用当前原图位点"
            src_check = ttk.Checkbutton(head, text=check_text,
                                        variable=self.batch_src_var,
                                        command=refresh_src_hint)
            src_check.pack(anchor="w", pady=(2, 0))
        src_hint.pack(anchor="w")
        warn_lbl.pack(anchor="w")
        ttk.Label(head, text=self._batch_layout_hint(),
                  style="Hint.TLabel").pack(anchor="w")

        body = ttk.Frame(win, padding=(16, 8, 16, 0))
        body.pack(fill="both", expand=True)
        canvas = tk.Canvas(body, bg="#eceef2", highlightthickness=0, width=660, height=400)
        scroll = ttk.Scrollbar(body, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=scroll.set)
        canvas.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        inner = tk.Frame(canvas, bg="#eceef2")
        inner_id = canvas.create_window((0, 0), window=inner, anchor="nw")
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>",
                    lambda e: canvas.itemconfigure(inner_id, width=e.width))

        def on_wheel(event):
            canvas.yview_scroll(int(-event.delta / 120), "units")

        canvas.bind("<Enter>", lambda e: canvas.bind_all("<MouseWheel>", on_wheel))
        canvas.bind("<Leave>", lambda e: canvas.unbind_all("<MouseWheel>"))

        def close():
            try:
                win.grab_release()
            except tk.TclError:
                pass
            canvas.unbind_all("<MouseWheel>")
            win.destroy()

        def key_of(path):
            return os.path.normcase(os.path.abspath(path))

        def load_thumb(path):
            if path in thumb_cache:
                return thumb_cache[path]
            img = imread_unicode(path)
            photo = None
            if img is not None:
                h, w = img.shape[:2]
                s = min(1.0, BATCH_THUMB / float(max(w, h)))
                if s < 1.0:
                    img = cv2.resize(img, (max(1, int(w * s)), max(1, int(h * s))),
                                     interpolation=cv2.INTER_AREA)
                points = self._review_points.get(path)
                if points:
                    th, tw = img.shape[:2]
                    source = [[x*tw,y*th] for x,y in points]
                    pw, ph = (self.page_w,self.page_h) if self.template_active else page_size_for_dims(
                        self.page_var.get(), *document_extent(source))
                    scale = BATCH_THUMB / max(pw,ph)
                    target = np.asarray(self._batch_dst(pw,ph,source),dtype=np.float32)*scale
                    img = warp_image(img,np.asarray(source,dtype=np.float32),target,
                                     (max(1,round(pw*scale)),max(1,round(ph*scale))),len(source))
                    img = _paint_uncovered(apply_color_mode(img,self.color_var.get()),target,len(source),self.bg_bgr())
                photo = ImageTk.PhotoImage(
                    Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB)))
            thumb_cache[path] = photo
            return photo

        def remove_path(path):
            paths.remove(path)
            seen.discard(key_of(path))
            rebuild()

        def save_draft():
            folder = os.path.dirname(template_store_path())
            os.makedirs(folder, exist_ok=True)
            target = os.path.join(folder, "batch-review.json")
            try:
                with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=folder, delete=False) as f:
                    json.dump(dict(paths=paths, points=self._review_points, mode=self.mode_var.get()), f)
                os.replace(f.name, target)
                count_var.set("已保存页序和复核点位")
            except OSError as exc:
                messagebox.showerror("保存失败", str(exc), parent=win)

        def move_page(i, offset):
            j = i + offset
            if 0 <= j < len(paths):
                paths[i], paths[j] = paths[j], paths[i]
                rebuild()

        def review(path):
            img = imread_unicode(path)
            if img is None:
                messagebox.showerror("读取失败", path, parent=win)
                return
            h, w = img.shape[:2]
            factor = min(780 / w, 490 / h, 1)
            w, h = max(2, round(w * factor)), max(2, round(h * factor))
            small = cv2.resize(img, (w,h))
            editor = tk.Toplevel(win)
            editor.title("逐页复核 · " + os.path.basename(path))
            editor.transient(win)
            editor.grab_set()
            cv = tk.Canvas(editor, width=w, height=h, highlightthickness=0, cursor="crosshair")
            cv.pack()
            photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(small, cv2.COLOR_BGR2RGB)))
            cv.create_image(0,0,image=photo,anchor="nw")
            cv.photo = photo
            pts = self._review_points.get(path)
            if pts is None:
                pts = self._src_template_for_batch() if self.batch_src_var.get() else None
            if pts is None:
                quad = detect_document_quad(small)
                quad = quad if quad is not None else [(0,0),(w-1,0),(w-1,h-1),(0,h-1)]
                pts = [[float(x)/w,float(y)/h] for x,y in quad]
                if self.n_points == 3:
                    pts = [pts[i] for i in (0,1,3)]
            coords = [[x*w,y*h] for x,y in pts]
            def draw():
                cv.delete("point")
                cv.create_polygon(*[v for pt in coords for v in pt],fill="",outline=CLR_LINE,width=2,tags="point")
                for i,(x,y) in enumerate(coords):
                    cv.create_oval(x-8,y-8,x+8,y+8,fill=CLR_SRC,tags="point")
                    cv.create_text(x,y,text=str(i+1),tags="point")
            active = []
            def press(e):
                active[:] = [min(range(len(coords)),key=lambda i:math.hypot(e.x-coords[i][0],e.y-coords[i][1]))]
            def drag(e):
                if active:
                    coords[active[0]] = [min(w,max(0,e.x)),min(h,max(0,e.y))]
                    draw()
            def done():
                if polygon_area(coords)<30 or quad_self_intersects(coords):
                    messagebox.showwarning("点位无效","请检查角点顺序和文档范围",parent=editor)
                    return
                self._review_points[path] = [[x/w,y/h] for x,y in coords]
                editor.destroy()
                win.grab_set()
                thumb_cache.pop(path,None)
                rebuild()
            cv.bind("<Button-1>",press)
            cv.bind("<B1-Motion>",drag)
            draw()
            ttk.Button(editor,text="保存本页角点",command=done).pack(pady=5)

        def rebuild():
            for child in inner.winfo_children():
                child.destroy()
            thumbs.clear()
            total = len(paths)
            count_var.set("已选择 %d 张照片" % total)
            refresh_src_hint()
            if not total:
                tk.Label(inner, text="还没有选择照片，点左下角「添加照片…」",
                         font=FONT_UI, bg="#eceef2", fg=CLR_TEXT_DIM).grid(
                    row=0, column=0, columnspan=BATCH_COLS, pady=60)
                return
            win.configure(cursor="watch")
            win.update_idletasks()
            for c in range(BATCH_COLS):
                inner.columnconfigure(c, weight=1)
            for i, path in enumerate(paths):
                card = tk.Frame(inner, bg="#ffffff", width=148, height=230,
                                highlightbackground="#d9dde4", highlightthickness=1)
                card.grid(row=i // BATCH_COLS, column=i % BATCH_COLS, padx=4, pady=6)
                card.pack_propagate(False)
                photo = load_thumb(path)
                if photo is None:
                    pic = tk.Label(card, text="无法预览", font=FONT_SM,
                                   bg="#ffffff", fg=CLR_TEXT_DIM, width=16, height=8)
                else:
                    thumbs.append(photo)
                    pic = tk.Label(card, image=photo, bg="#ffffff")
                pic.pack(pady=(8, 0))
                rm = tk.Label(card, text="×", bg="#ffffff", fg="#9aa1ad",
                              font=("Segoe UI", 12, "bold"), cursor="hand2")
                rm.place(in_=pic, relx=1.0, rely=0.0, x=-1, y=0, anchor="ne")
                rm.bind("<Button-1>", lambda e, p=path: remove_path(p))
                rm.bind("<Enter>", lambda e, w=rm: w.configure(fg="#e5484d"))
                rm.bind("<Leave>", lambda e, w=rm: w.configure(fg="#9aa1ad"))
                name = os.path.splitext(os.path.basename(path))[0]
                if len(name) > 12:
                    name = name[:11] + "…"
                tk.Label(card, text=name, font=FONT_SM, bg="#ffffff", fg="#4b5563",
                         justify="center").pack(padx=3, pady=(4, 0))
                controls = ttk.Frame(card)
                controls.pack()
                for title, action in (("‹", lambda i=i: move_page(i,-1)),
                                      ("复核✓" if path in self._review_points else "复核", lambda p=path: review(p)),
                                      ("›", lambda i=i: move_page(i,1))):
                    ttk.Button(controls,text=title,command=action,width=len(title)+1).pack(side="left")
                if i % 8 == 7:
                    win.update_idletasks()
            win.configure(cursor="")
            refresh_src_hint()

        def add_paths(items):
            added = False
            for p in items:
                k = key_of(p)
                if k in seen or not os.path.isfile(p):
                    continue
                seen.add(k)
                paths.append(p)
                added = True
            if added:
                rebuild()

        def add_more():
            more = filedialog.askopenfilenames(
                parent=win,
                title="继续添加图片（按住 Ctrl 或 Shift 可多选）",
                filetypes=[("图片", IMAGE_FILE_TYPES), ("所有文件", "*.*")])
            if more:
                add_paths(more)

        def start():
            if not paths:
                messagebox.showwarning("还没有照片", "请先添加至少一张要校正的照片。",
                                       parent=win)
                return
            out_dir = filedialog.askdirectory(
                parent=win, title="选择输出文件夹", initialdir=self.last_dir)
            if not out_dir:
                return
            self.last_dir = out_dir
            chosen = list(paths)
            mode = self.batch_output_var.get()
            ocr = self.batch_ocr_var.get()
            rename = self.batch_name_var.get()
            close()
            self._batch_process(chosen, out_dir, mode,
                                ocr=ocr, rename=rename)

        opt = ttk.Frame(win, padding=(16, 10, 16, 0))
        opt.pack(fill="x")
        ttk.Label(opt, text="输出内容", font=FONT_UI).pack(side="left")
        radios = []
        for label, value in (("图片 + PDF", "both"), ("仅图片", "image"), ("仅 PDF", "pdf")):
            rb = ttk.Radiobutton(opt, text=label, value=value,
                                 variable=self.batch_output_var)
            rb.pack(side="left", padx=(12, 0))
            radios.append(rb)

        opt2 = ttk.Frame(win, padding=(16, 6, 16, 0))
        opt2.pack(fill="x")
        ocr_chk = ttk.Checkbutton(opt2, text="PDF 可搜索（OCR 文字层）",
                                  variable=self.batch_ocr_var)
        ocr_chk.pack(side="left")
        name_chk = ttk.Checkbutton(opt2, text="按识别内容命名图片",
                                   variable=self.batch_name_var)
        name_chk.pack(side="left", padx=(14, 0))
        ocr_hint = ttk.Label(win, text="", style="Hint.TLabel")
        ocr_hint.pack(fill="x", padx=16, pady=(2, 0))

        def sync_ocr_options():
            mode = self.batch_output_var.get()
            ocr_chk.state(["!disabled"] if mode != "image" else ["disabled"])
            name_chk.state(["!disabled"] if mode != "pdf" else ["disabled"])
            if mode == "image":
                text = "仅图片：不会生成 PDF，可勾选「按识别内容命名图片」。"
            elif mode == "pdf":
                text = "仅 PDF：图片只是中间文件，按内容命名不会保留。"
            else:
                text = "文字层用于搜索 / 复制，不会改变图片外观；首次识别每页约需几秒。"
            ocr_hint.configure(text=text)

        for rb in radios:
            rb.configure(command=sync_ocr_options)
        sync_ocr_options()

        foot = ttk.Frame(win, padding=(16, 10, 16, 14))
        foot.pack(fill="x")
        ttk.Button(foot, text="开始导出", command=start).pack(side="right")
        ttk.Button(foot, text="取消", command=close).pack(side="right", padx=(0, 8))
        ttk.Button(foot, text="清空", command=lambda: (paths.clear(), seen.clear(),
                                                       rebuild())).pack(side="right", padx=(0, 8))
        ttk.Button(foot, text="保存任务", command=save_draft).pack(side="left")
        ttk.Button(foot, text="添加照片…", command=add_more).pack(side="left")

        win.protocol("WM_DELETE_WINDOW", close)
        add_paths(initial)
        win.update_idletasks()
        win.update()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 3
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        win.grab_set()

    def _batch_setting_hint(self):
        color = COLOR_MODES.get(self.color_var.get(), "原色")
        text = "导出设置：%s · %s · %s · 背景 %s" % (
            self.mode_name(), color, self.page_var.get(), self.bg_var.get())
        if self.template_active and self.template:
            text += " · 模板"
        return text

    def _target_template(self):
        """右侧当前目标点；数量不齐或几何无效时返回 None。"""
        n = self.n_points
        if len(self.dst) != n:
            return None
        dst = [[float(x), float(y)] for x, y in self.dst]
        if polygon_area(dst) < 30 or quad_self_intersects(dst):
            return None
        return dst

    def _batch_layout_hint(self):
        if self.template_active and self.template:
            return "输出点位：按模板布局（%d 点，%d×%d）" % (
                int(self.template.get("points", 4)),
                int(self.template.get("page_w", self.page_w)),
                int(self.template.get("page_h", self.page_h)))
        if self._target_template() is not None:
            return "输出点位：沿用右侧当前 %d 个目标点" % self.n_points
        return "输出点位：自动铺满纸面四角（右侧还没有完整的 %d 个目标点）" % self.n_points

    def _src_template(self):
        """当前源点归一化成 0~1 的比例，供批量按比例套用；不完整/无效返回 None。"""
        n = self.n_points
        if len(self.src) != n:
            return None
        if polygon_area(self.src) < 30 or quad_self_intersects(self.src):
            return None
        w, h = self._left_dims()
        if w <= 0 or h <= 0:
            return None
        return [[min(max(float(x) / w, 0.0), 1.0),
                 min(max(float(y) / h, 0.0), 1.0)] for x, y in self.src]

    def _src_template_for_batch(self):
        """批量用的源点位：模板模式下优先用模板自带的位点。"""
        if self.template_active and self.template:
            tpl = self.template.get("src", [])
            if len(tpl) == self.n_points:
                return [[float(x), float(y)] for x, y in tpl]
        return self._src_template()

    def _batch_src_hint(self):
        tpl = self._src_template_for_batch()
        if tpl is None:
            return "原图点位：每张自动识别文档边缘（当前没有完整的 %d 个源点）" \
                   % self.n_points
        if self.batch_src_var.get():
            if self.template_active and self.template:
                return "原图点位：沿用模板位点（按比例套用到每张）"
            return "原图点位：沿用当前 %d 个源点（按比例套用到每张）" % self.n_points
        return "原图点位：每张自动识别文档边缘"

    def _template_match_ratio(self, path):
        """当前位点套到这张照片上，与识别出的文档范围的重合度；无法判断返回 None。"""
        tpl = self._src_template_for_batch()
        if tpl is None:
            return None
        img = imread_unicode(path, cv2.IMREAD_REDUCED_COLOR_4)
        if img is None:
            return None
        h, w = img.shape[:2]
        src = [[fx * w, fy * h] for fx, fy in tpl]
        if polygon_area(src) < 30:
            return None
        quad = np.asarray(src, dtype=np.float32)
        if self.n_points == 3:
            quad = np.stack([quad[0], quad[1], quad[1] + quad[2] - quad[0], quad[2]])
        det = detect_document_quad(img)
        if det is None:
            return None
        return quad_overlap_ratio(quad, det)

    def _batch_template_warning(self, paths, ratio_of=None, limit=6):
        """抽前几张照片预检位点吻合度，取景差别明显时给一句提醒。

        批量处理本身仍按用户的选择执行，这里只负责避免「整组照片取景不一致
        却悄悄输出一堆歪图」。逐张检测太慢，只抽查前 limit 张。
        """
        ratio_of = ratio_of or self._template_match_ratio
        checked = list(paths[:limit])
        bad = []
        for p in checked:
            r = ratio_of(p)
            if r is not None and r < 0.3:
                bad.append(r)
        if not bad:
            return ""
        scope = "前 %d 张" % len(checked) if len(paths) > limit else "所选照片"
        what = "模板位点" if (self.template_active and self.template) else "当前位点"
        label = "模板原图位点" if (self.template_active and self.template) else "当前原图位点"
        return ("提示：%s里有 %d 张的取景与%s差别较大（最小重合 %d%%），"
                "若这些照片取景不一致，建议取消勾选「沿用%s」，让每张自动识别边缘"
                % (scope, len(bad), what, int(round(min(bad) * 100)), label))

    def _batch_dst(self, page_w, page_h, src):
        """批量导出用的目标点：优先沿用模板 / 右侧点位，按纸面尺寸等比换算。"""
        w, h = float(page_w), float(page_h)
        if self.template_active and self.template:
            tpl = self.template.get("dst", [])
            if len(tpl) == self.n_points:
                return [[float(x) * w, float(y) * h] for x, y in tpl]
        if (len(self.src) == len(self.dst) == self.n_points and
                np.allclose(self.dst, paper_targets(self.page_w, self.page_h, self.src, self.page_var.get()))):
            return paper_targets(w, h, src, self.page_var.get())
        tpl = self._target_template()
        if tpl is not None and self.page_w > 0 and self.page_h > 0:
            rx, ry = w / float(self.page_w), h / float(self.page_h)
            return [[x * rx, y * ry] for x, y in tpl]
        return paper_targets(w, h, src, self.page_var.get())

    def _batch_process(self, paths, out_dir, out_mode="both",
                       ocr=True, rename=False):
        # 仅 PDF 时中间图先落到临时目录，完成后删掉，用户输出文件夹里只留 PDF
        temp_dir = None
        image_dir = out_dir
        if out_mode == "pdf":
            temp_dir = tempfile.mkdtemp(prefix="rectify_pdf_")
            image_dir = temp_dir

        win = tk.Toplevel(self.root)
        win.title("批量校正")
        win.transient(self.root)
        win.resizable(False, False)

        frame = ttk.Frame(win, padding=(18, 16, 18, 14))
        frame.pack(fill="both", expand=True)
        label_var = tk.StringVar(value="准备中…")
        ttk.Label(frame, textvariable=label_var, font=FONT_UI,
                  width=46, anchor="w").pack(fill="x")
        bar = ttk.Progressbar(frame, length=380, maximum=len(paths),
                              mode="determinate")
        bar.pack(fill="x", pady=(10, 12))
        canceled = tk.BooleanVar(value=False)

        def request_cancel():
            canceled.set(True)
            label_var.set("正在取消…")

        ttk.Button(frame, text="取消", command=request_cancel).pack(side="right")
        win.protocol("WM_DELETE_WINDOW", request_cancel)
        # 先让窗口真正完成布局，再按实际尺寸居中（只 update_idletasks 时尺寸还不准）
        win.update_idletasks()
        win.update()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 3
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        win.grab_set()

        results, failures = [], []
        state = {"i": 0}

        def finish(was_canceled):
            try:
                win.grab_release()
            except tk.TclError:
                pass
            win.destroy()
            self._batch_finish(results, failures, out_dir, was_canceled,
                               out_mode, temp_dir, ocr=ocr, rename=rename)

        def step():
            if canceled.get() or state["i"] >= len(paths):
                finish(canceled.get())
                return
            path = paths[state["i"]]
            state["i"] += 1
            name = os.path.basename(path)
            if len(name) > 30:
                name = name[:14] + "…" + name[-12:]
            label_var.set("正在处理 %d/%d：%s" % (state["i"], len(paths), name))
            bar["value"] = state["i"] - 1
            win.update_idletasks()
            try:
                out_path = self._batch_one(path, image_dir)
            except Exception as exc:  # noqa: BLE001
                failures.append((path, str(exc)))
            else:
                if out_path:
                    results.append(out_path)
                else:
                    failures.append((path, "没找到完整的文档边缘"))
            bar["value"] = state["i"]
            # 交还一次事件循环，让进度条刷新、取消按钮可点
            win.after(10, step)

        win.after(40, step)

    def _batch_one(self, path, out_dir):
        """处理单张图片并输出 JPG：优先套用原图位点，否则自动识别；失败返回 None。"""
        img = imread_unicode(path)
        if img is None:
            raise IOError("无法读取图片")
        h, w = img.shape[:2]
        scale = min(1.0, PREVIEW_MAX / float(max(w, h)))
        if scale < 1.0:
            small = cv2.resize(img, (max(1, int(w * scale)), max(1, int(h * scale))),
                               interpolation=cv2.INTER_AREA)
        else:
            small = img.copy()

        tpl = self._src_template_for_batch() if self.batch_src_var.get() else None
        tpl = getattr(self, "_review_points", {}).get(path, tpl)
        if tpl is not None:
            # 沿用模板 / 用户设好的原图位点：按比例套到这张图上
            sw, sh = small.shape[1], small.shape[0]
            src = [[fx * sw, fy * sh] for fx, fy in tpl]
            if polygon_area(src) < 30:
                src = None
        else:
            src = None
        if src is None:
            quad = detect_document_quad(small)
            if quad is None:
                return None
            pts = [[float(x), float(y)] for x, y in quad]
            src = [pts[0], pts[1], pts[3]] if self.n_points == 3 else pts
        else:
            pts = np.asarray(src, dtype=np.float32)
            if self.n_points == 3:
                pts = np.stack([pts[0], pts[1], pts[1] + pts[2] - pts[0], pts[2]])
            pts = [[float(x), float(y)] for x, y in pts]
        n = self.n_points

        if self.template_active and self.template:
            # 模板模式：整批都用模板的输出比例 / 色彩 / 背景
            pw = int(self.template.get("page_w", self.page_w))
            ph = int(self.template.get("page_h", self.page_h))
            mode = self.template.get("color", "original")
            fill = bg_value_bgr(self.template.get("bg", "白"))
        else:
            # 纸面比例跟文档本身走，而不是跟整张照片（含桌面留白）走
            pw, ph = page_size_for_dims(self.page_var.get(), *document_extent(src))
            mode = self.color_var.get()
            fill = self.bg_bgr()
        dst = self._batch_dst(pw, ph, src)

        out, _, _ = render_document(small, img, src, dst, n, pw, ph, mode, fill)
        stem = os.path.splitext(os.path.basename(path))[0]
        out_path = os.path.join(out_dir, "%s_校正.jpg" % stem)
        k = 2
        while os.path.exists(out_path):
            out_path = os.path.join(out_dir, "%s_校正_%d.jpg" % (stem, k))
            k += 1
        if not imwrite_unicode(out_path, out):
            raise IOError("无法写入文件")
        return out_path

    def _progress_window(self, total, title):
        """OCR / 写 PDF 时的轻量进度窗，返回 (窗口, 文字变量, 进度条)。"""
        win = tk.Toplevel(self.root)
        win.title(title)
        win.transient(self.root)
        win.resizable(False, False)
        frame = ttk.Frame(win, padding=(18, 16, 18, 14))
        frame.pack(fill="both", expand=True)
        var = tk.StringVar(value="准备中…")
        ttk.Label(frame, textvariable=var, font=FONT_UI,
                  width=48, anchor="w").pack(fill="x")
        bar = None
        if total > 1:
            bar = ttk.Progressbar(frame, length=380, maximum=total,
                                  mode="determinate")
            bar.pack(fill="x", pady=(10, 2))
        else:
            frame.pack_configure(pady=(18, 18))
        win.update_idletasks()
        win.update()
        x = self.root.winfo_rootx() + (self.root.winfo_width() - win.winfo_width()) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - win.winfo_height()) // 3
        win.geometry("+%d+%d" % (max(0, x), max(0, y)))
        try:
            win.grab_set()
        except tk.TclError:
            pass
        return win, var, bar

    def _ocr_images(self, images, progress=None):
        """只做 OCR 不写 PDF（用于按内容重命名），返回每张图的文字块。"""
        blocks = []
        for i, path in enumerate(images):
            if progress:
                progress(i, len(images), path)
            blocks.append(ocr_text_blocks(path))
        if progress:
            progress(len(images), len(images), "")
        return blocks

    def _rename_by_ocr(self, images, blocks):
        """按每页第一行有效文字重命名图片，返回 (新路径列表, 重命名张数)。"""
        renamed, count = [], 0
        for path, items in zip(images, blocks):
            stem = ""
            for item in items:
                stem = safe_filename(item[0], 24)
                if len(stem) >= 2:
                    break
            if not stem:
                renamed.append(path)
                continue
            folder = os.path.dirname(path)
            ext = os.path.splitext(path)[1].lower() or ".jpg"
            target = unique_path(folder, stem, ext, "_校正")
            if os.path.normcase(os.path.abspath(target)) == \
                    os.path.normcase(os.path.abspath(path)):
                renamed.append(path)
                continue
            try:
                os.replace(path, target)
            except OSError:
                renamed.append(path)
            else:
                renamed.append(target)
                count += 1
        return renamed, count

    def _batch_finish(self, results, failures, out_dir, was_canceled,
                      out_mode="both", temp_dir=None, ocr=True, rename=False):
        def drop_temp():
            if temp_dir:
                shutil.rmtree(temp_dir, ignore_errors=True)

        if was_canceled and not results:
            drop_temp()
            self.flash("已取消批量处理")
            return

        pdf_path, pdf_err, pdf_note, name_note = None, None, "", ""
        pdf_wanted = out_mode in ("both", "pdf")
        keep_images = out_mode in ("both", "image")
        need_text = pdf_wanted and ocr
        need_blocks = need_text or (rename and keep_images)
        blocks = None
        renamed_count = 0

        if results and (pdf_wanted or (rename and keep_images)):
            self.flash("正在生成 PDF…" if pdf_wanted else "正在识别文字…", 8000)
            self.root.configure(cursor="watch")
            self.root.update_idletasks()
            pwin = pvar = pbar = None
            if need_blocks and results:
                pwin, pvar, pbar = self._progress_window(
                    len(results), "识别文档文字")

            def report(done, total, path):
                if pwin is None:
                    return
                if path:
                    name = os.path.basename(path)
                    if len(name) > 34:
                        name = name[:15] + "…" + name[-14:]
                    pvar.set("正在识别 %d/%d：%s" % (done + 1, total, name))
                    if pbar is not None:
                        pbar["value"] = done
                else:
                    pvar.set("正在写入 PDF…" if pdf_wanted else "正在收尾…")
                    if pbar is not None:
                        pbar["value"] = total
                try:
                    pwin.update()
                except tk.TclError:
                    pass

            try:
                if pdf_wanted:
                    pdf_path, blocks = self._write_pdf(
                        results, out_dir, text_layer=need_text,
                        collect_text=need_blocks, progress=report,
                        return_blocks=True)
                else:
                    blocks = self._ocr_images(results, progress=report)
            except Exception as exc:  # noqa: BLE001
                if pdf_wanted and need_text:
                    # OCR 组件缺失 / 模型异常时，至少保证有普通 PDF
                    try:
                        pdf_path = self._write_pdf(
                            results, out_dir, text_layer=False)
                        pdf_note = "文字层生成失败，已输出普通 PDF：%s" % exc
                    except Exception as exc2:  # noqa: BLE001
                        pdf_err = str(exc2)
                elif pdf_wanted:
                    pdf_err = str(exc)
                else:
                    name_note = "按识别内容命名失败：%s" % exc
            finally:
                if pwin is not None:
                    try:
                        pwin.grab_release()
                        pwin.destroy()
                    except tk.TclError:
                        pass
                self.root.configure(cursor="")

            if rename and keep_images and blocks:
                results, renamed_count = self._rename_by_ocr(results, blocks)

        if out_mode == "pdf" and (pdf_path or not results):
            drop_temp()

        text_total = sum(len(b) for b in blocks) if blocks else 0
        lines = []
        if was_canceled:
            lines.append("已取消：完成 %d 张，跳过 %d 张。" % (len(results), len(failures)))
        else:
            lines.append("成功 %d 张，跳过 %d 张。" % (len(results), len(failures)))
        if results and keep_images:
            lines.append("图片输出：%s" % out_dir)
        if pdf_path:
            suffix = ""
            if need_text and not pdf_note:
                suffix = "（文字层 %d 行，可搜索）" % text_total if text_total \
                    else "（未识别到文字）"
            lines.append("PDF：%s%s" % (os.path.basename(pdf_path), suffix))
        elif pdf_err:
            lines.append("PDF 生成失败：%s" % pdf_err)
            if out_mode == "pdf" and results:
                lines.append("临时图片保留在：%s" % temp_dir)
        if pdf_note:
            lines.append(pdf_note)
        if rename and keep_images:
            if renamed_count:
                lines.append("已按识别内容重命名 %d 张图片。" % renamed_count)
            elif name_note:
                lines.append(name_note)
            else:
                lines.append("没有识别到可用于命名的文字，图片名保持不变。")
        if failures:
            lines.append("")
            lines.append("跳过明细：")
            for p, reason in failures[:8]:
                lines.append("· %s：%s" % (os.path.basename(p), reason))
            if len(failures) > 8:
                lines.append("· …（共 %d 张）" % len(failures))

        self.flash("批量完成：成功 %d 张，跳过 %d 张"
                   % (len(results), len(failures)), 4200)
        if failures and messagebox.askyesno("重试未完成的页面", "\n".join(lines) + "\n\n单独复核并重试失败页？"):
            self._batch_picker([path for path, reason in failures])
        elif not failures:
            messagebox.showinfo("批量导出完成", "\n".join(lines))

    def _write_pdf(self, images, out_dir, text_layer=False,
                   collect_text=False, progress=None, return_blocks=False):
        """把导出的 JPG 合成多页 PDF；return_blocks 时同时返回每页文字块。"""
        stamp = time.strftime("%Y%m%d_%H%M%S")
        pdf_path = unique_path(out_dir, "批量校正_%s" % stamp, ".pdf")
        blocks, _written = write_searchable_pdf(
            images, pdf_path, text_layer=text_layer,
            collect_text=collect_text, progress=progress)
        if return_blocks:
            return pdf_path, blocks
        return pdf_path

    # ------------------------------------------------------------ 状态与刷新
    def update_status(self):
        n = self.n_points
        if self.img_small is None:
            if self.src:
                hint = ("未导入图片：已设 %d/%d 个相对位点，批量导出会按比例套用；"
                        "也可打开图片继续调整" % (len(self.src), n))
            else:
                hint = "未导入图片：可先在左侧点选相对位点供批量导出套用，或打开图片"
            if self.dst:
                hint += "；目标点 %d/%d" % (len(self.dst), n)
        elif len(self.src) < n:
            order = "左上 → 右上 → 左下" if n == 3 else "左上 → 右上 → 右下 → 左下"
            hint = "在左侧按「%s」点选 %d 个点（%d/%d），或直接点「自动识别」" \
                   % (order, n, len(self.src), n)
        elif len(self.dst) < n:
            hint = "在右侧纸面点选对应的 %d 个目标点（%d/%d），或点「自动目标点」" \
                   % (n, len(self.dst), n)
        else:
            hint = "拖动任意控制点可实时微调；右键单击控制点可删除"

        if self.render_msg:
            hint = self.render_msg
        if self.template_active and self.template:
            hint = "模板已套用｜" + hint
        self.status_var.set("%s　|　%s" % (self.mode_name(), hint))
        self.left_count.config(text="%d/%d" % (len(self.src), n))
        self.right_count.config(text="%d/%d" % (len(self.dst), n))

    def flash(self, text, ms=2200):
        self.status_var.set(text)
        if self._flash_job is not None:
            try:
                self.root.after_cancel(self._flash_job)
            except Exception:  # noqa: BLE001
                pass
        self._flash_job = self.root.after(ms, self._restore_status)

    def _restore_status(self):
        self._flash_job = None
        self.update_status()

    def toast(self, text, ms=1500):
        """在画面上方弹一条短提示，避免底部状态栏的字太小看不见。"""
        old = getattr(self, "_toast", None)
        if old is not None:
            try:
                old.destroy()
            except tk.TclError:
                pass
        job = getattr(self, "_toast_job", None)
        if job is not None:
            try:
                self.root.after_cancel(job)
            except tk.TclError:
                pass
        lbl = tk.Label(self.root, text=text, bg="#24282e", fg="#ffffff",
                       font=FONT_BD, padx=20, pady=10, justify="center",
                       bd=0, highlightthickness=1,
                       highlightbackground="#5b616b")
        lbl.place(relx=0.5, y=118, anchor="n")
        lbl.lift()
        self._toast = lbl

        def _hide():
            try:
                lbl.destroy()
            except tk.TclError:
                pass
            if getattr(self, "_toast", None) is lbl:
                self._toast = None
            self._toast_job = None

        self._toast_job = self.root.after(ms, _hide)

    def _on_canvas_configure(self, event=None):
        if self._resize_job is None:
            self._resize_job = self.root.after(24, self._do_canvas_resize)

    def _do_canvas_resize(self):
        self._resize_job = None
        self.draw_left()
        geom = self._page_geom()
        if (geom and self.img_small is not None and self.right_bgr is None
                and len(self.src) == len(self.dst) == self.n_points):
            self.render()
            return
        if geom and self.right_bgr is not None:
            size = geom[3:]
            if size != self._right_photo_size:
                pixels = cv2.resize(self.right_bgr, size, interpolation=cv2.INTER_LINEAR)
                self.right_photo = ImageTk.PhotoImage(Image.fromarray(cv2.cvtColor(pixels, cv2.COLOR_BGR2RGB)))
                self._right_photo_size = size
        self.draw_right()

    def _initial_draw(self):
        self.draw_left()
        self.render()


def enable_dpi_awareness():
    """让界面在高分屏上保持清晰。"""
    if sys.platform != "win32":
        return
    try:
        from ctypes import windll
        try:
            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            windll.user32.SetProcessDPIAware()
    except Exception:  # noqa: BLE001
        pass


def main():
    enable_dpi_awareness()
    if "--ocr-selftest" in sys.argv:
        # 打包自检：验证 OCR 模型与 PDF 文字层在 exe 里可用，结果写到旁路 txt
        i = sys.argv.index("--ocr-selftest")
        try:
            src, out = sys.argv[i + 1], sys.argv[i + 2]
            _blocks, written = write_searchable_pdf([src], out, text_layer=True)
            msg = "OK lines=%d" % written
        except Exception as exc:  # noqa: BLE001
            out = sys.argv[i + 2] if len(sys.argv) > i + 2 else "ocr_selftest.pdf"
            msg = "ERR %s: %s" % (type(exc).__name__, exc)
        try:
            with open(out + ".txt", "w", encoding="utf-8") as fh:
                fh.write(msg + "\n")
        except OSError:
            pass
        return
    root = TkinterDnD.Tk()
    try:
        root.tk.call("tk", "scaling", max(1.0, root.winfo_fpixels("1i") / 72.0))
    except Exception:  # noqa: BLE001
        pass
    app = DocRectifyApp(root)
    if "--selftest" in sys.argv:
        # 打包后自检用：把界面完整建起来再退出，用于验证 exe 能正常启动
        root.update_idletasks()
        root.update()
        root.destroy()
        return
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if args and os.path.isfile(args[0]):
        root.after(120, lambda p=args[0]: app.open_path(p))
    root.mainloop()


if __name__ == "__main__":
    main()
