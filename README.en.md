# King Rectify

Photograph a contract, a receipt, a form at an angle — drag four corners and get a flat, scanned-looking page. **Everything runs on your machine. No uploads, no account, no subscription.**

English · [中文](README.md)

[![Release](https://img.shields.io/github/v/release/FZmaster0/King-Rectify?label=release&color=2f81f7)](https://github.com/FZmaster0/King-Rectify/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/FZmaster0/King-Rectify/total?label=downloads&color=2f81f7)](https://github.com/FZmaster0/King-Rectify/releases)
[![tests](https://github.com/FZmaster0/King-Rectify/actions/workflows/tests.yml/badge.svg)](https://github.com/FZmaster0/King-Rectify/actions/workflows/tests.yml)
[![Platform](https://img.shields.io/badge/platform-Windows%20x64-0078D6)](#install)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[🌐 Try it in your browser](https://fzmaster0.github.io/King-Rectify/)** · **[⬇️ Download for Windows](https://github.com/FZmaster0/King-Rectify/releases/latest)** · [Issues](https://github.com/FZmaster0/King-Rectify/issues)

![Demo: open a photo taken at an angle, click four corners, the right pane flattens immediately](docs/demo.gif)

## What it does

- **Flatten** — drag four corners to turn a skewed page back into a rectangle. Or run it backwards: project a flat image onto any quadrilateral to compose the output you want.
- **Reuse a layout** — generate a template from one source photo plus one ideal output, then apply it to a whole folder of shots from the same position. Review and nudge individual pages afterwards.
- **Hand over usable files** — export images, merge to PDF, or produce a **searchable PDF** with an OCR text layer. Recognition runs locally, offline.

## Try it without installing

Open **[fzmaster0.github.io/King-Rectify](https://fzmaster0.github.io/King-Rectify/)** and drop an image on the page.

Like the desktop build, it has **two sets of corners**: drag the red ones on the left to choose what part of the photo to take, drag the blue ones on the right to decide where that content lands on the page — and in what shape.

The web demo runs the same homography + bilinear resampling in plain JavaScript, and **has no upload endpoint**: the image is decoded in your browser. Templates, batch review, OCR and searchable PDF live in the desktop build.

## Modes

| Mode | Control | When |
| --- | --- | --- |
| Affine · 3 points | Three non-collinear pairs fix translation, rotation, scale and shear. Parallel lines stay parallel. | Slight rotation, aspect-ratio correction, align to three reference marks. |
| Perspective · 4 points | Four pairs map one quadrilateral onto another; every corner moves independently. | Phone shots with keystone distortion, trapezoidal pages, composed layouts. |

Drop an image on the left pane or press **Ctrl+V**. Use *Auto detect* when the page edge is clear; otherwise pick points in the order top-left → top-right → bottom-left (3 points) or clockwise from top-left (4 points). A magnifier, arrow-key nudging (Shift ×10), undo/redo and a clean preview (points hidden) are all there for fine alignment.

![Four-point perspective: the red quad on the left selects the source area, the blue quad on the right places it on the page](docs/preview.png)

## Batch and output

- Add many images, re-check and reorder page by page, then export images, a merged PDF, or both.
- Save a task mid-way and resume it later; retry individual failed pages.
- Paper: keep the document's aspect ratio, or fit A4 landscape/portrait with margins.
- Colour: original, auto, colour scan (keeps red seals and highlights) or black & white.
- Optional KB size cap for JPEG export — quality is reduced first, pixels only if necessary.

## Command line

No window needed. Point coordinates are in source-image pixels:

```powershell
# auto-detect edges, write a single-page PDF
python doc_rectify.py --cli -i contract.jpg -o contract.pdf

# apply one set of corners to a whole folder
python doc_rectify.py --cli -i scans\ -o out\ --page "A4 纵向" --color scan `
    --points "95,130 600,95 640,795 70,830"

# merge several images into one PDF
python doc_rectify.py --cli -i a.jpg -i b.jpg -o merged.pdf
```

Run `python doc_rectify.py --cli --help` for the full flag list.

## Install

Windows x64, per-user install, OCR models included — no Python required. The installer is not code-signed yet, so SmartScreen will warn once: *More info* → *Run anyway*. Check the SHA-256 in `SHA256SUMS.txt` on the release page if you want to verify the download.

## Build and test

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe doc_rectify.py

.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

UI and algorithms are separated: `doc_rectify.py` is the Tkinter shell, `kingrect/` holds the testable core (geometry, edge detection, enhancement, image I/O, OCR). Tests need neither a display nor OCR models.

Packaging uses PyInstaller plus NSIS 3; see the Chinese README for the exact commands.

## FAQ

**Is it free?**
Yes. MIT licensed, no account, no in-app purchase.

**Does it upload my files?**
No. There are no network calls — unplug the network and it still rectifies, OCRs and exports PDFs.

**macOS / Linux?**
Windows x64 only for the desktop build. The core (`kingrect/`) is plain Python + OpenCV; the UI is Tkinter, so a port mainly means rewriting the UI layer. The browser demo runs everywhere but only does the warp, no OCR.

**Why is the installer 128 MB?**
The OCR models are bundled so you don't need Python or a separate model download. A slim build is planned.

**Windows SmartScreen / antivirus warning**
The installer isn't code-signed. Verify the download with `SHA256SUMS.txt`, or run from source.

**Can it unbend curved book pages?**
No. This is a planar homography; page curl needs a different algorithm.

## Privacy

Geometric warping, OCR and PDF generation all happen in-process on your machine. Originals never leave the computer — which matters for contracts, invoices and medical records.

## License

Project code is [MIT](LICENSE). Third-party components and OCR models keep their own licenses — see [NOTICE.md](NOTICE.md).

If this saves you a scanner-app subscription, a ⭐ Star is the easiest way to say thanks — and it helps the next person find the repo.
