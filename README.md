# King校正

在 Windows 上把斜拍的纸质材料拉正，提取文字，再交付成清晰的图片或可搜索 PDF。图片校正和 OCR 均在本机运行。

**下载 Windows 安装包**：打开本仓库的 **Releases**，在最新版的 Assets 中下载 `King-Rectify-1.1.0-Setup.exe`。安装包按当前用户安装，内含 OCR 模型，无需另外安装 Python。此内测包尚未做代码签名，可将文件的 SHA-256 与同一 Release 中的 `SHA256SUMS.txt` 核对。

![左侧选取原图四角，右侧查看校正结果](docs/preview.png)

## 第一次校正

1. 将照片拖到左侧，或按 **Ctrl+V** 粘贴截图。
2. 点击 **自动识别**，或沿文档边缘依次选择左上、右上、右下、左下四角。拖动控制点可微调。
3. 保留原文档比例，或选 **A4 纵向留白** 放进标准纸张。在右侧检查边缘和输出尺寸。
4. 点击 **导出结果** 保存图片或可搜索 PDF。图片默认使用原文件名加 `_校正`，例如 `合同第3页_校正.jpg`。

## 常用工作流

| 场景 | 操作 |
| --- | --- |
| 在线表单限制附件大小 | 在「限大小导出」中输入 KB 上限，生成符合限制的 JPEG。 |
| 从扫描件摘录文字 | 点「提取文字」，校对结果后复制或保存为 UTF-8 文本。 |
| 提交多页材料 | 在「批量导出」里添加图片、调整页序、逐页复核角点，再合成可搜索 PDF。 |
| 下次继续批量校正 | 点「保存任务」，保留原图路径；下次打开批量导出时恢复。 |

## 从源码运行

开发和打包环境为 Windows x64、Python 3.12。以下命令在仓库根目录的 PowerShell 中执行。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe doc_rectify.py
```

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

## 反馈与许可

欢迎通过 Issues 反馈。请附上应用版本、Windows 版本、显示缩放比例、复现步骤和预期结果。提交样图前请移除姓名、证件号、地址等私人信息。

本仓库公开源代码供查看，目前未为项目自有代码授予开源许可证。第三方组件、OCR 模型及其他第三方材料依各自许可分发；安装目录中附有主要组件的第三方许可文件。
