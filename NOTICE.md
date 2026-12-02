# 第三方组件声明

本仓库**自有代码**以 [MIT](LICENSE) 许可发布。下列第三方组件与模型依各自许可分发，
不受 MIT 许可约束。

## 运行时依赖

| 组件 | 用途 | 许可 |
| --- | --- | --- |
| [numpy](https://pypi.org/project/numpy/) | 数值计算 | BSD-3-Clause |
| [Pillow](https://pypi.org/project/Pillow/) | 图像读取与 PDF 页面 | MIT-CMU |
| [opencv-python](https://pypi.org/project/opencv-python/) | 图像变换、找边、编码 | Apache-2.0 |
| [rapidocr-onnxruntime](https://pypi.org/project/rapidocr-onnxruntime/) | 本地 OCR | Apache-2.0 |
| [onnxruntime](https://pypi.org/project/onnxruntime/) | OCR 模型推理 | MIT |
| [tkinterdnd2](https://pypi.org/project/tkinterdnd2/) | 拖拽导入 | MIT |
| [reportlab](https://pypi.org/project/reportlab/) | 生成可搜索 PDF | BSD-3-Clause |

## 打包与构建

| 组件 | 用途 | 许可 |
| --- | --- | --- |
| [PyInstaller](https://pypi.org/project/pyinstaller/) | 打包可执行文件 | GPL-2.0-or-later，附例外条款 |
| [NSIS](https://nsis.sourceforge.io/) | 生成安装包 | zlib/libpng |

## OCR 模型

安装包内置的 OCR 模型由 RapidOCR 项目提供，其许可与归属见安装目录中的第三方许可文件
（由 `installer/notices.py` 收集）。如需替换模型，请自行确认新模型的许可。

## 备注

上表按各项目在 PyPI 上标注的许可整理。若与实际随附的许可文件不一致，以组件自身
随附的 `LICENSE` 为准。

版权与许可咨询：FZmaster0 <953218551@qq.com>。
