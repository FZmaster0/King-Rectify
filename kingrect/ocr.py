# -*- coding: utf-8 -*-
"""RapidOCR 懒加载、文字块提取与可搜索 PDF 生成。"""

import os
import tempfile

from PIL import Image

from .config import (APP_VERSION, OCR_MIN_SCORE, PDF_DPI)


_OCR_ENGINE = None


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
        pdf.setCreator("King 校正 %s" % APP_VERSION)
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