# -*- coding: utf-8 -*-
"""结构守卫：拆包时最容易静默丢掉的就是入口和模块常量。

这些用例只解析源码文本，不导入 Tkinter，所以能在 CI 上跑。
"""
import ast
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MAIN = ROOT / "doc_rectify.py"


def _main_tree():
    return ast.parse(io.open(MAIN, encoding="utf-8").read())


def test_entry_point_guard_exists():
    """没有这个 guard，python doc_rectify.py 会静默什么都不做。"""
    tree = _main_tree()
    guards = [n for n in tree.body
              if isinstance(n, ast.If)
              and "__name__" in ast.dump(n.test)]
    assert guards, "doc_rectify.py 缺少 if __name__ == '__main__': main()"
    calls = [n for n in ast.walk(guards[0]) if isinstance(n, ast.Call)]
    assert any(isinstance(c.func, ast.Name) and c.func.id == "main" for c in calls)


def test_main_defines_gui_entry():
    tree = _main_tree()
    names = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    assert {"main", "enable_dpi_awareness"} <= names
    classes = {n.name for n in tree.body if isinstance(n, ast.ClassDef)}
    assert "DocRectifyApp" in classes


def test_gui_module_does_not_redefine_core_logic():
    """核心函数应该只在 kingrect/ 里定义一次，界面文件不应出现副本。"""
    tree = _main_tree()
    defined = {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}
    moved = {"build_transform", "warp_image", "render_document",
             "detect_document_quad", "apply_color_mode", "write_searchable_pdf"}
    assert not (defined & moved), "这些函数应该从 kingrect 导入，而不是重新定义"
