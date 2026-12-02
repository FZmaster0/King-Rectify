# -*- coding: utf-8 -*-
"""让 pytest 在未安装本项目的情况下也能 import kingrect。"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
