# King 校正

手机拍歪的合同、票据、表格，拖四个点就能拉平成平整的扫描件。**全部在本机完成，不联网、不上传、没有会员。**

[English](README.en.md) · 中文

[![Release](https://img.shields.io/github/v/release/FZmaster0/King-Rectify?label=release&color=2f81f7)](https://github.com/FZmaster0/King-Rectify/releases/latest)
[![Downloads](https://img.shields.io/github/downloads/FZmaster0/King-Rectify/total?label=downloads&color=2f81f7)](https://github.com/FZmaster0/King-Rectify/releases)
[![tests](https://github.com/FZmaster0/King-Rectify/actions/workflows/tests.yml/badge.svg)](https://github.com/FZmaster0/King-Rectify/actions/workflows/tests.yml)
[![Platform](https://img.shields.io/badge/platform-Windows%20x64-0078D6)](#安装)
[![Python](https://img.shields.io/badge/python-3.12-3776AB)](#从源码运行)
[![License](https://img.shields.io/badge/license-MIT-green)](LICENSE)

**[🌐 在线试用（不用安装）](https://fzmaster0.github.io/King-Rectify/)** · **[⬇️ 下载 Windows 安装包](https://github.com/FZmaster0/King-Rectify/releases/latest)** · [使用说明](#自定义几何变换原图取哪一块成品放在哪里) · [反馈问题](https://github.com/FZmaster0/King-Rectify/issues)

![演示：打开斜拍的页面，点四个角，右侧立刻变平整](docs/demo.gif)

> 如果它替你省下了扫描 App 的会员费，点一个 ⭐ Star 就是最直接的支持 —— 也让下一个需要它的人能搜到这个仓库。

## 它解决什么

手机拍的文件总是歪的、梯形的、字被压扁的。扫描 App 要会员，还往往要把原件传到别人的服务器上；用 Photoshop 做透视裁切，一张两张还行，一百张就要疯。

King 校正只做三件事：

- **拉平** —— 拖四个角点，把斜拍的纸面还原成矩形；也能反过来，把平面图投到任意四边形里设计构图。
- **复用版式** —— 用一对「原图 + 理想输出图」生成模板，同机位的几十张图套同一个版式，还能逐页复核微调。
- **交出能用的文件** —— 导出图片、合并 PDF，或带 OCR 文字层的**可搜索 PDF**。识别在本地跑，断网也能用。

## 在线试用

不想先下载 128 MB 的安装包？打开 **[fzmaster0.github.io/King-Rectify](https://fzmaster0.github.io/King-Rectify/)**，把图片拖进浏览器就能用。

和桌面版一样是**两组点**：拖左边红点决定从原图取哪一块，拖右边蓝点决定这块内容落在纸面的哪里、什么形状 —— 想把画面斜着摆、只占纸面一角，都可以直接拖出来。

网页版用纯 JavaScript 实现同一套单应矩阵 + 双线性重采样，**没有上传接口**，图片只在本地解码。模板、批量、OCR、可搜索 PDF 这些仍在桌面版里。

## 自定义几何变换：原图取哪一块，成品放在哪里

左侧指定**原图中要使用的区域**，右侧指定**这块内容在输出页面上的位置和形状**。每一对同号控制点都定义一组对应关系。

![四点透视示例：左侧红点框住完整图片，右侧蓝点将相同内容映射到自定义四边形](docs/preview.png)

图中最值得看的是 **2 号点**。左侧红色 2 号点位于原图右上角，右侧蓝色 2 号点却被移到了纸面内部。两点依然对应，因此原图右上角会落到蓝点处，文字和边缘随整块图像一起产生透视变化。调整右侧四点，就能直接设计输出构图。

| 模式 | 如何控制 | 适用场景 |
| --- | --- | --- |
| 仿射 · 3 点 | 用三对不共线的点确定平移、旋转、缩放和错切。变换后原本平行的直线仍平行。 | 扫描件整体偏斜、横纵比例需要调整，或要把图案按三个基准点对齐。 |
| 透视 · 4 点 | 用四对点指定平面四边形之间的映射，四个角都可以独立定位。 | 手机斜拍造成近大远小、纸面呈梯形，或希望得到图中这样的透视构图。 |

把图片拖到左侧或按 **Ctrl+V** 粘贴。边缘清楚时可用「自动识别」；手动操作时，三点依次选左上、右上、左下，四点则沿左上、右上、右下、左下绕一圈。左侧选满且右侧尚无目标点时，软件会自动生成初始布局，之后可拖动右侧蓝点继续调整。

精细对齐时，打开「取点放大镜」，选中控制点后用方向键微调，按住 **Shift** 可将步长放大十倍。右键可删除点，撤回与重做便于比较两次调整。检查成品时勾选「净图预览」，可暂时隐藏右侧点号和连线，直接看裁边和留白。

## 模板：用一对样图复用整套版式

例如，你有一组固定机位拍摄的表单，希望每一张都裁到相同范围，放在纸面的同一位置，并保留相似的页边距。先准备其中一张**原始照片**，再准备**同一张照片对应的理想输出图**。输出图中内容的位置、角度和外圈背景，都是生成模板的参考。

1. **建立模板。** 打开「模板 → 从原图 + 输出生成模板…」，依次选择这两张图片。软件检测文档范围，并在两图间有足够可匹配特征时，进一步估算原图角点在成品中的落点。
2. **核对布局。** 模板记录四个源点和四个目标点的相对位置、输出纸张比例，以及从样图估计的色彩模式和背景色。使用「套用到当前原图」后，在左右预览中检查边缘、朝向和留白。点位按比例换算，可以用于同样构图、不同像素尺寸的图片。
3. **用于一批图片。** 同机位、同取景的材料可沿用模板原图位点。若照片里的纸张位置变化较大，可在批量窗口取消沿用原图位点，让程序逐张找边，再复核个别页面。这样既能统一输出布局，也给每页保留单独调整的余地。

模板保存在本机。临时处理另一类材料时可选「停用模板」，之后还可以重新套用；需要移除已存配置时再选「删除已保存模板」。

## 批量复核与输出

- **逐页修正和排序。** 在「批量处理」中添加多张图片，点「复核」调整某一页的角点，用前后箭头改变页序。保存本页后可以接着处理下一页，按最终顺序导出图片、合并 PDF，或同时生成两者。
- **分次完成任务。** 「保存任务」记录图片路径、页序和已复核的角点。保留原文件的位置，下次打开批量处理时可以恢复任务。批处理中若有失败页，可单独复核并重试。
- **选择纸张和外观。** 按文档比例输出可保留横版材料的形状；需要标准页面时，可选 A4 横向或纵向留白。色彩提供原色、智能、彩色和黑白模式，背景可选预设颜色或自行调色。
- **按交付要求导出。** 普通图片默认用原文件名加 `_校正`，例如 `合同第3页_校正.jpg`。遇到上传容量限制，可选「限大小导出」并输入 KB 上限：程序先调整 JPEG 压缩质量，必要时才缩小像素尺寸。

## 离线 OCR：提取可编辑文字，或保留原版面

![未选控制点时直接从原图提取文字；识别结果可在窗口中校对、复制或保存 TXT](docs/ocr.png)

图中左右两栏都是 **0/4**，仍可点击「提取文字」。已有校正结果时，软件会从校正图识别；尚未选点时则直接读取原图。识别结果逐行显示，可修改错字和符号，再复制到其他应用或保存为 UTF-8 文本。截图中的代码提示符也展示了人工校对的用途。

若需要保留印章、表格线或原始排版，导出**可搜索 PDF**。页面以图像保存外观，同时在对应位置写入 OCR 文字层，阅读时可以搜索或选取文字。「提取文字」适合拿走内容，可搜索 PDF 适合交付整页材料。

## 和现成方案比

|  | 通用云端扫描 App | Photoshop 手动透视 | King 校正 |
| --- | --- | --- | --- |
| 原件是否离开本机 | 通常需要上传或登录 | 不会 | **不会，全本地** |
| 同一版式批量复用 | 受限或需付费 | 每张手做 | **模板套用** |
| 输出到任意四边形构图 | 一般只做「摆正」 | 支持 | **支持** |
| 离线 OCR + 可搜索 PDF | 多为会员功能 | 无 | **内置** |
| 逐页复核后统一出 PDF | 视产品而定 | 无 | **支持** |
| 价格 | 订阅 | 订阅 | **免费** |

> 表里写的是各类方案的常见形态，具体以各家产品当前版本为准。

## 隐私

几何变换、OCR、PDF 生成全部在本机进程内完成，原件不离开这台电脑。合同、票据、病历这类不适合上传的材料，可以放心处理。

## 安装

安装包面向 **Windows x64**，按当前用户安装，已包含 OCR 模型，**无需另装 Python**。

安装包尚未进行代码签名，SmartScreen 首次运行会拦截一次：

1. 点「更多信息」；
2. 点「仍要运行」。

介意的话可以先核对校验值：

```powershell
certutil -hashfile .\King-Rectify-1.2.0-Setup.exe SHA256
# 与 Releases 页面同版本的 SHA256SUMS.txt 对比
```

## 从源码运行

开发和打包环境为 Windows x64、Python 3.12。以下命令在仓库根目录的 PowerShell 中执行。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe doc_rectify.py
```

## 项目结构

界面与算法是分开的：`kingrect/` 不依赖 Tkinter，可以单独导入，也能无界面跑测试。

```text
doc_rectify.py        界面与交互（Tkinter）
kingrect/
  config.py           常量、纸张换算、模板路径
  geometry.py         点序整理、单应矩阵、像素重采样
  detection.py        自动找边（边缘 / 亮区 / 纸面三路候选）
  enhance.py          去阴影、纸面白平衡、黑白与彩色模式
  imageio.py          中文路径读写、重名与体积上限
  ocr.py              RapidOCR 懒加载、文字块、可搜索 PDF
tests/                pytest 单元测试，不需要界面和 OCR 模型
installer/            NSIS 安装包脚本
```

## 测试

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
```

测试只覆盖核心逻辑（几何、找边、增强、纸张换算），因此不需要 OCR 模型和图形界面，CI 上也跑得很快。

## 命令行模式

不想开界面时，可以直接批量跑（坐标是原图像素）：

```powershell
# 自动找边，导出单页 PDF
python doc_rectify.py --cli -i 合同.jpg -o 合同.pdf

# 整个目录沿用同一套点位，导出到文件夹
python doc_rectify.py --cli -i 扫描\ -o 输出\ --page "A4 纵向" --color scan `
    --points "95,130 600,95 640,795 70,830"

# 多张合并成一个 PDF
python doc_rectify.py --cli -i a.jpg -i b.jpg -o 合并.pdf
```

| 参数 | 说明 |
| --- | --- |
| `-i, --input` | 图片或目录，可重复 |
| `-o, --output` | `.jpg` / `.png` 单图、`.pdf` 文档；不带扩展名时当作目录 |
| `-p, --points` | 原图上的 3 个（仿射）或 4 个（透视）点，省略则逐张自动找边 |
| `--page` | `auto`（按原图比例）或 `A4 纵向` / `A4 横向` / `A4 纵向留白` / `A4 横向留白` / `正方形` |
| `--color` | `original` / `auto` / `color_scan` / `scan` |
| `--bg` | 背景色，预设名或 `#RRGGBB` |
| `--max-kb` | JPEG 体积上限，超出时先降质量再缩像素 |
| `--no-text-layer` | PDF 不写 OCR 文字层（没装 OCR 组件时也会自动退回） |

## 当库用

核心逻辑不依赖界面，可以直接 import：

```python
from kingrect import rectify

img, w, h = rectify(
    "photo.jpg",
    points=[[95, 130], [600, 95], [640, 795], [70, 830]],  # 省略则自动找边
    page="A4 纵向",
    color="scan",
)
```

`rectify()` 返回校正后的 BGR 数组，`rectify_file()` 直接写盘。装进自己的环境：

```powershell
pip install "kingrect @ git+https://github.com/FZmaster0/King-Rectify"
```

需要 OCR 文字层时加 `[ocr]` 附加依赖。尚未发布到 PyPI。

## 构建

```powershell
.\.venv\Scripts\python.exe -m pip install PyInstaller==6.22.3
.\.venv\Scripts\python.exe -m PyInstaller --noconfirm 'King校正.spec'
& '.\dist\King校正\King校正.exe' --selftest
```

安装包使用 NSIS 3。在已激活上述虚拟环境的 PowerShell 中执行，按本机情况设置编译器路径。

```powershell
.\.venv\Scripts\Activate.ps1
.\installer\build-installer.ps1 -Build '.\dist\King校正' -Compiler 'C:\Program Files (x86)\NSIS\makensis.exe' -Package "$PWD\King-Rectify-Setup.exe"
```

## 路线图

- [ ] 便携版精简包：OCR 模型按需下载，安装包体积从 135 MB 降到 40 MB 左右
- [ ] 模板导入 / 导出，便于同组同事共用一套版式
- [ ] 英文界面

## 常见问题

**要钱吗？有内购吗？**
不要钱，MIT 许可，没有内购、没有账号体系。代码可以自己编译、自己改。

**会把我的文件传上去吗？**
不会。程序里没有任何网络请求，断网也能完成校正、OCR 和导出 PDF。不放心的话可以拔网线试，或用防火墙拦一下再跑。

**支持 Mac / Linux / 手机吗？**
桌面版目前只有 Windows x64。代码是 Python + Tkinter，核心算法在 `kingrect/` 里是纯 Python + OpenCV，移植主要是重写界面层。
网页版（[fzmaster0.github.io/King-Rectify](https://fzmaster0.github.io/King-Rectify/)）任何系统都能用，手机浏览器也能打开，但它只做拉平，不含 OCR。

**安装包为什么 128 MB？**
因为把 OCR 模型（onnxruntime）一起打进去了，用户不用另装 Python、也不用自己下模型。后续会出不含 OCR 的精简包，需要文字层时再按需下载。

**Windows 提示「已保护你的电脑」，杀软也报了**
安装包没有做代码签名（证书一年几千块）。可以用 Releases 里的 `SHA256SUMS.txt` 校验下载；也可以直接用源码跑，源码和安装包是同一份逻辑。

**和扫描全能王、白描这些比呢？**
它们更擅长「自动」：自动找边、自动去弯曲、手机端起手就用。
这个工具强在「手动可控」：两组控制点可以精确指定取景和排版，能把画面排进纸面任意四边形；支持模板批量套用；全程离线。缺点也明显：没有手机 App，也不能展平弯曲的书页。

**能处理弯曲的书页吗？**
不能。这里只做平面到平面的透视变换（单应矩阵）。书页弯曲需要另一套展平算法。

**批量能处理多少张？**
没有硬性上限，按内存走。流程支持逐页复核、保存任务、失败页单独重试。

## 反馈与贡献

欢迎通过 [Issues](https://github.com/FZmaster0/King-Rectify/issues) 反馈，也可以发邮件到 [953218551@qq.com](mailto:953218551@qq.com)。请附上应用版本、Windows 版本、显示缩放比例、复现步骤和预期结果。提交样图前请移除姓名、证件号、地址等私人信息。

## 许可

项目自有代码以 [MIT](LICENSE) 许可发布，可自由使用、修改、分发，也可用于商业项目，保留版权声明即可。

第三方组件与 OCR 模型依各自许可分发，清单见 [NOTICE.md](NOTICE.md)；安装目录中也附有主要组件的许可文件。

如果这个项目对你有用，Star 是最省事的支持方式 —— 它决定了这个仓库会不会被更多人看到。
