"""API 规则：信封、列表分页、返回体形态、分层泄漏、入参字段、错误码常量。

对应规范：[接口规范](../docs/规范/接口规范.md) §1/§3/§4/§8/§9、
[后端规范](../docs/规范/后端规范.md) §3/§6。
规则 ID：API-001 ~ API-007。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from _common import (
    Violation,
    is_allowed,
    iter_files,
    parse_allows,
    parse_ast,
    read_text,
    unparse,
)

ROUTE_METHODS = {"get", "post", "put", "patch", "delete"}
SERVER_FIELDS = {"id", "created_at", "updated_at", "deleted_at"}
BIZERROR_MAGIC_RE = re.compile(r"BizError\(\s*(?:code\s*=\s*)?(\d{3,4})\b")
LIST_ANNOTATION_PREFIXES = ("list[", "List[", "Sequence[", "tuple[")


def module_dirs(api_app: Path) -> list[Path]:
    root = api_app / "modules"
    if not root.exists():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_"))


def router_files(api_app: Path) -> list[Path]:
    files: list[Path] = []
    for module in module_dirs(api_app):
        flat = module / "router.py"
        if flat.is_file():
            files.append(flat)
        layer = module / "router"
        if layer.is_dir():
            files += list(iter_files(layer, {".py"}))
    routers_dir = api_app / "routers"
    if routers_dir.is_dir():
        files += list(iter_files(routers_dir, {".py"}))
    return files


def layer_files(api_app: Path, layer: str) -> list[Path]:
    files: list[Path] = []
    for module in module_dirs(api_app):
        flat = module / f"{layer}.py"
        if flat.is_file():
            files.append(flat)
        sub = module / layer
        if sub.is_dir():
            files += list(iter_files(sub, {".py"}))
    return files


def _route_functions(tree: ast.Module):
    for node in ast.walk(tree):
        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        routes = [
            d
            for d in node.decorator_list
            if isinstance(d, ast.Call)
            and isinstance(d.func, ast.Attribute)
            and d.func.attr in ROUTE_METHODS
        ]
        if routes:
            yield node, routes


def _response_model_text(routes: list[ast.Call]) -> str:
    for route in routes:
        for kw in route.keywords:
            if kw.arg == "response_model":
                return unparse(kw.value)
    return ""


def _scan(files: list[Path], fn) -> list[Violation]:
    violations: list[Violation] = []
    for path in files:
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        violations += fn(path, tree, text, allows)
    return violations


def check_envelope(api_app: Path) -> list[Violation]:
    """API-001：路由必须标注 response_model=Envelope[...]。"""

    def impl(path, tree, text, allows):
        out = []
        for node, routes in _route_functions(tree):
            model = _response_model_text(routes)
            if "Envelope[" in model:
                continue
            violation = Violation(
                "API-001",
                path,
                node.lineno,
                f"路由 {node.name} 缺少 response_model=Envelope[...] 标注（接口规范 §8）",
            )
            if is_allowed(violation.rule, node.lineno, allows):
                continue
            out.append(violation)
        return out

    return _scan(router_files(api_app), impl)


def check_list_pagination(api_app: Path) -> list[Violation]:
    """API-002：`list_*` 路由必须返回 Envelope[PageData[...]]。"""

    def impl(path, tree, text, allows):
        out = []
        for node, routes in _route_functions(tree):
            if not node.name.startswith("list_"):
                continue
            model = _response_model_text(routes)
            if "PageData[" in model:
                continue
            violation = Violation(
                "API-002",
                path,
                node.lineno,
                f"列表路由 {node.name} 必须返回 Envelope[PageData[...]]（接口规范 §5）",
            )
            if is_allowed(violation.rule, node.lineno, allows):
                continue
            out.append(violation)
        return out

    return _scan(router_files(api_app), impl)


def check_list_out_no_nested_collection(api_app: Path) -> list[Violation]:
    """API-003：列表返回体（PageData[XxxOut] 的 XxxOut）不得含集合字段。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        used = _paged_models(module)
        if not used:
            continue
        for path, cls in _out_classes(module, used):
            text = read_text(path)
            allows = parse_allows(text)
            for stmt in cls.body:
                if not isinstance(stmt, ast.AnnAssign):
                    continue
                annotation = unparse(stmt.annotation)
                if not annotation.startswith(LIST_ANNOTATION_PREFIXES):
                    continue
                violation = Violation(
                    "API-003",
                    path,
                    stmt.lineno,
                    f"列表返回体 {cls.name} 含集合字段 {unparse(stmt.target)}"
                    f"（{annotation}），列表接口不得内嵌明细（接口规范 §3）",
                )
                if is_allowed(violation.rule, stmt.lineno, allows):
                    continue
                violations.append(violation)
    return violations


def _paged_models(module: Path) -> set[str]:
    """收集该模块路由里 PageData[...] 用到的模型名。"""
    names: set[str] = set()
    files = [module / "router.py"] if (module / "router.py").is_file() else []
    if (module / "router").is_dir():
        files += list(iter_files(module / "router", {".py"}))
    pattern = re.compile(r"PageData\[(\w+)\]")
    for path in files:
        if path.is_file():
            names.update(pattern.findall(read_text(path)))
    return names


def _out_classes(module: Path, names: set[str]):
    """在模块 schemas 中定位这些模型类。"""
    files = [module / "schemas.py"] if (module / "schemas.py").is_file() else []
    if (module / "schemas").is_dir():
        files += list(iter_files(module / "schemas", {".py"}))
    for path in files:
        if not path.is_file():
            continue
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name in names:
                yield path, node


def check_layer_leaks(api_app: Path) -> list[Violation]:
    """API-004：service/repo/models 不得 import fastapi；API-005：router 不得写 SQL。"""
    violations: list[Violation] = []
    for layer in ("service", "repo", "models"):
        for path in layer_files(api_app, layer):
            text = read_text(path)
            allows = parse_allows(text)
            tree = parse_ast(path)
            if tree is None:
                continue
            for node in ast.walk(tree):
                name = ""
                if isinstance(node, ast.ImportFrom):
                    name = node.module or ""
                elif isinstance(node, ast.Import):
                    name = ",".join(alias.name for alias in node.names)
                if "fastapi" not in name:
                    continue
                violation = Violation(
                    "API-004",
                    path,
                    getattr(node, "lineno", 1),
                    f"{layer} 层引入 fastapi，框架不得渗进业务/数据层（后端规范 §3）",
                )
                if is_allowed(violation.rule, violation.line, allows):
                    continue
                violations.append(violation)

    for path in router_files(api_app):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in ast.walk(tree):
            bad = isinstance(node, ast.ImportFrom) and "sqlalchemy" in (node.module or "")
            if not bad:
                continue
            violation = Violation(
                "API-005",
                path,
                node.lineno,
                "router 层引入 sqlalchemy（SQL 只准出现在 repo；SessionDep 从 db.session 取）",
            )
            if is_allowed(violation.rule, violation.line, allows):
                continue
            violations.append(violation)
    return violations


def check_in_schema_fields(api_app: Path) -> list[Violation]:
    """API-006：`XxxIn` 不得包含服务端字段。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        files = [module / "schemas.py"] if (module / "schemas.py").is_file() else []
        if (module / "schemas").is_dir():
            files += list(iter_files(module / "schemas", {".py"}))
        for path in files:
            if not path.is_file():
                continue
            text = read_text(path)
            allows = parse_allows(text)
            tree = parse_ast(path)
            if tree is None:
                continue
            for cls in tree.body:
                if not isinstance(cls, ast.ClassDef) or not cls.name.endswith("In"):
                    continue
                for stmt in cls.body:
                    if not isinstance(stmt, ast.AnnAssign):
                        continue
                    field = unparse(stmt.target)
                    if field not in SERVER_FIELDS:
                        continue
                    violation = Violation(
                        "API-006",
                        path,
                        stmt.lineno,
                        f"入参 {cls.name} 含服务端字段 {field}（接口规范 §3.5）",
                    )
                    if is_allowed(violation.rule, stmt.lineno, allows):
                        continue
                    violations.append(violation)
    return violations


def check_bizerror_magic(api_app: Path) -> list[Violation]:
    """API-007：BizError 错误码必须取常量。"""
    violations: list[Violation] = []
    for path in iter_files(api_app, {".py"}):
        text = read_text(path)
        allows = parse_allows(text)
        for i, line in enumerate(text.splitlines(), start=1):
            m = BIZERROR_MAGIC_RE.search(line)
            if not m:
                continue
            violation = Violation(
                "API-007",
                path,
                i,
                f"BizError 使用魔法数字 {m.group(1)}，须改用 core/error_codes.py 常量",
            )
            if is_allowed(violation.rule, i, allows):
                continue
            violations.append(violation)
    return violations


def run(api_app: Path) -> tuple[list[Violation], list[str]]:
    violations: list[Violation] = []
    violations += check_envelope(api_app)
    violations += check_list_pagination(api_app)
    violations += check_list_out_no_nested_collection(api_app)
    violations += check_layer_leaks(api_app)
    violations += check_in_schema_fields(api_app)
    violations += check_bizerror_magic(api_app)
    return violations, []
