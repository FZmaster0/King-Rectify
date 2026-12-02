from pathlib import Path
import importlib.metadata as md
import sys,shutil
root=Path(sys.argv[1]).resolve()
dest=root/"第三方许可"
dest.mkdir(exist_ok=True)
rows=["组件\t版本\t发行元数据中的许可"]
for name in ("reportlab","numpy","pillow","opencv-python","rapidocr-onnxruntime","onnxruntime","tkinterdnd2","pyinstaller","shapely","pyclipper","PyYAML","charset-normalizer"):
    d=md.distribution(name)
    license=d.metadata.get("License-Expression") or d.metadata.get("License") or "见组件许可文件"
    rows.append(f"{name}\t{d.version}\t{license.splitlines()[0]}")
    for f in d.files or ():
        if any(w in f.name.lower() for w in ("license","copying","notice")) and not f.suffix in (".py",".pyc"):
            src=Path(d.locate_file(f))
            if src.is_file():
                target=dest/name/str(f).replace("../","").replace("..\\","")
                target.parent.mkdir(parents=True,exist_ok=True)
                shutil.copyfile(src,target)
(dest/"组件清单.txt").write_text("\n".join(rows),encoding="utf-8-sig")
