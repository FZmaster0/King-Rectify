# -*- mode: python ; coding: utf-8 -*-

from PyInstaller.utils.hooks import collect_data_files, collect_all

# OCR 模型 / onnxruntime 都是运行时才加载的，需要显式收集
rapidocr_datas, rapidocr_bins, rapidocr_hidden = collect_all("rapidocr_onnxruntime")
onnx_datas, onnx_bins, onnx_hidden = collect_all("onnxruntime")
a = Analysis(
    ['doc_rectify.py'],
    pathex=['.'],
    binaries=rapidocr_bins + onnx_bins,
    datas=collect_data_files("tkinterdnd2") + rapidocr_datas + onnx_datas,
    hiddenimports=rapidocr_hidden + onnx_hidden,
    hookspath=['hooks'],
    hooksconfig={},
    runtime_hooks=[],
    excludes=['pymupdf', 'fitz', 'pymupdf4llm', 'pymupdf_layout', 'pymupdf.layout',
              'matplotlib', 'scipy'],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='King校正',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    version='version_info.txt',
    icon=['doc_rectify.ico'],
)

app = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="King校正")
