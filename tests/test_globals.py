# -*- coding: utf-8 -*-
"""静态检查：每个模块引用的全局名都必须有定义。

拆包时最容易犯的错是「名字用了但没导入」，而这类错误只在运行时才炸。
这里用 AST 做一次近似的作用域检查，不需要启动界面。
"""
import ast
import builtins
import io
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BUILTINS = set(dir(builtins)) | {"__name__", "__file__", "__doc__", "__spec__"}


def _names_in(node):
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def module_bound(tree):
    """模块顶层绑定过的名字：def / class / import / 赋值（含元组解包）。"""
    names = set()
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, ast.Assign):
            for target in node.targets:
                names |= _names_in(target)
        elif isinstance(node, ast.AnnAssign):
            names |= _names_in(node.target)
        elif isinstance(node, (ast.If, ast.Try, ast.For, ast.While, ast.With)):
            names |= {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
    return names


def locally_bound(tree):
    """函数参数、局部赋值、for/with/except、推导式变量——近似即可。"""
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            names.add(node.name)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            args = node.args
            for arg in (list(args.posonlyargs) + list(args.args) + list(args.kwonlyargs)):
                names.add(arg.arg)
            if args.vararg:
                names.add(args.vararg.arg)
            if args.kwarg:
                names.add(args.kwarg.arg)
        elif isinstance(node, ast.Name) and isinstance(node.ctx, (ast.Store, ast.Del)):
            names.add(node.id)
        elif isinstance(node, ast.ExceptHandler) and node.name:
            names.add(node.name)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            for alias in node.names:
                names.add(alias.asname or alias.name.split(".")[0])
        elif isinstance(node, (ast.Global, ast.Nonlocal)):
            names.update(node.names)
    return names


def undefined_globals(source):
    tree = ast.parse(source)
    used = {n.id for n in ast.walk(tree)
            if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}
    known = module_bound(tree) | locally_bound(tree) | BUILTINS
    return used - known


def test_gui_module_has_no_undefined_globals():
    source = io.open(ROOT / "doc_rectify.py", encoding="utf-8").read()
    assert undefined_globals(source) == set()


def test_package_modules_have_no_undefined_globals():
    for path in sorted((ROOT / "kingrect").glob("*.py")):
        source = io.open(path, encoding="utf-8").read()
        missing = undefined_globals(source)
        assert not missing, "%s 里引用了未定义的名字：%s" % (path.name, sorted(missing))
