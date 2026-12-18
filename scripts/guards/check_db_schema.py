"""DB 规则：外键索引、时区、数值类型、表名、无界查询、拼 SQL、排序索引。

对应规范：[数据库规范](../docs/规范/数据库规范.md) §2/§3.5/§5/§9。
规则 ID：DB-001 ~ DB-009。
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

from _common import (
    LEVEL_WARN,
    Violation,
    call_name,
    is_allowed,
    iter_files,
    keyword_is_true,
    parse_allows,
    parse_ast,
    read_text,
    unparse,
)

TABLE_NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
STAR_SELECT_RE = re.compile(r"select\s+\*", re.IGNORECASE)
# 混合继承自 mixin 的通用列：id 有主键索引，时间戳默认无索引（DB-008 用它判断）
MIXIN_COLUMNS = {"id": True, "created_at": False, "updated_at": False}


def module_dirs(api_app: Path) -> list[Path]:
    root = api_app / "modules"
    if not root.exists():
        return []
    return sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith("_"))


def model_files(api_app: Path) -> list[Path]:
    files: list[Path] = []
    for module in module_dirs(api_app):
        flat = module / "models.py"
        if flat.is_file():
            files.append(flat)
        sub = module / "models"
        if sub.is_dir():
            files += list(iter_files(sub, {".py"}))
    base = api_app / "db" / "base.py"
    if base.is_file():
        files.append(base)
    return files


def repo_files(api_app: Path) -> list[Path]:
    files: list[Path] = []
    for module in module_dirs(api_app):
        flat = module / "repo.py"
        if flat.is_file():
            files.append(flat)
        sub = module / "repo"
        if sub.is_dir():
            files += list(iter_files(sub, {".py"}))
    return files


def _model_classes(path: Path):
    tree = parse_ast(path)
    if tree is None:
        return []
    return [n for n in tree.body if isinstance(n, ast.ClassDef)]


def check_fk_index(api_app: Path) -> list[Violation]:
    """DB-001：外键列必须建索引。"""
    violations: list[Violation] = []
    for path in model_files(api_app):
        text = read_text(path)
        allows = parse_allows(text)
        for cls in _model_classes(path):
            for stmt in cls.body:
                if not isinstance(stmt, ast.AnnAssign) or not isinstance(stmt.value, ast.Call):
                    continue
                call = stmt.value
                if call_name(call) != "mapped_column":
                    continue
                is_fk = any(
                    isinstance(arg, ast.Call) and call_name(arg) == "ForeignKey"
                    for arg in call.args
                )
                if not is_fk:
                    continue
                indexed = (
                    keyword_is_true(call, "index")
                    or keyword_is_true(call, "unique")
                    or keyword_is_true(call, "primary_key")
                )
                if indexed:
                    continue
                violation = Violation(
                    "DB-001",
                    path,
                    stmt.lineno,
                    f"外键列 {cls.name}.{unparse(stmt.target)} 缺索引"
                    "（加 index=True，见数据库规范 §5.1）",
                )
                if is_allowed(violation.rule, stmt.lineno, allows):
                    continue
                violations.append(violation)
    return violations


def check_datetime_timezone(api_app: Path) -> list[Violation]:
    """DB-002：DateTime 必须 timezone=True。"""
    violations: list[Violation] = []
    for path in model_files(api_app):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or call_name(node) != "DateTime":
                continue
            if keyword_is_true(node, "timezone"):
                continue
            violation = Violation(
                "DB-002",
                path,
                node.lineno,
                "DateTime 缺 timezone=True（时间统一 timestamptz，见数据库规范 §2）",
            )
            if is_allowed(violation.rule, violation.line, allows):
                continue
            violations.append(violation)
    return violations


def check_float(api_app: Path) -> list[Violation]:
    """DB-003：禁用 Float / REAL / DOUBLE。"""
    violations: list[Violation] = []
    banned = {"Float", "REAL", "DOUBLE", "DOUBLE_PRECISION"}
    for path in model_files(api_app):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in ast.walk(tree):
            line = getattr(node, "lineno", 1)
            if isinstance(node, ast.ImportFrom) and any(a.name in banned for a in node.names):
                hit = True
            elif isinstance(node, ast.Call) and call_name(node) in banned:
                hit = True
            else:
                hit = False
            if not hit:
                continue
            violation = Violation(
                "DB-003",
                path,
                line,
                "使用浮点列类型（Float/REAL），金额/重量必须 NUMERIC + Decimal",
            )
            if is_allowed(violation.rule, line, allows):
                continue
            violations.append(violation)
    return violations


def check_table_names(api_app: Path) -> list[Violation]:
    """DB-004：表名单数 snake_case（疑似复数给 warn，避免误报）。"""
    violations: list[Violation] = []
    for path in model_files(api_app):
        for cls in _model_classes(path):
            for stmt in cls.body:
                if not isinstance(stmt, ast.Assign):
                    continue
                target = stmt.targets[0]
                if not isinstance(target, ast.Name) or target.id != "__tablename__":
                    continue
                if not isinstance(stmt.value, ast.Constant):
                    continue
                name = str(stmt.value.value)
                if not TABLE_NAME_RE.match(name):
                    violations.append(
                        Violation(
                            "DB-004",
                            path,
                            stmt.lineno,
                            f"表名 {name} 不是 snake_case（数据库规范 §2）",
                        )
                    )
                elif name.endswith("s") and not name.endswith("ss"):
                    violations.append(
                        Violation(
                            "DB-004",
                            path,
                            stmt.lineno,
                            f"表名 {name} 疑似复数，表名用单数（数据库规范 §2）",
                            LEVEL_WARN,
                        )
                    )
    return violations


def check_repo_limit(api_app: Path) -> list[Violation]:
    """DB-005：repo 的 `list_*` 查询必须带 limit()。"""
    violations: list[Violation] = []
    for path in repo_files(api_app):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not node.name.startswith("list_"):
                continue
            has_limit = any(
                isinstance(child, ast.Call) and call_name(child) == "limit"
                for child in ast.walk(node)
            )
            if has_limit:
                continue
            violation = Violation(
                "DB-005",
                path,
                node.lineno,
                f"查询 {node.name} 未使用 limit()，禁止无界返回（数据库规范 §5.4）",
            )
            if is_allowed(violation.rule, node.lineno, allows):
                continue
            violations.append(violation)
    return violations


def check_star_select(api_app: Path) -> list[Violation]:
    """DB-006：禁止 SELECT *。"""
    violations: list[Violation] = []
    for path in iter_files(api_app, {".py"}):
        text = read_text(path)
        allows = parse_allows(text)
        for i, line in enumerate(text.splitlines(), start=1):
            if not STAR_SELECT_RE.search(line):
                continue
            violation = Violation(
                "DB-006", path, i, "出现 SELECT *，须显式列或 ORM 实体（数据库规范 §5.5）"
            )
            if is_allowed(violation.rule, i, allows):
                continue
            violations.append(violation)
    return violations


def check_sql_string_interp(api_app: Path) -> list[Violation]:
    """DB-007：禁止 f-string / format 拼 SQL。"""
    violations: list[Violation] = []
    for path in iter_files(api_app, {".py"}):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            if call_name(node) not in {"execute", "executemany", "text"}:
                continue
            for arg in node.args:
                dynamic = isinstance(arg, ast.JoinedStr) or (
                    isinstance(arg, ast.Call) and call_name(arg) == "format"
                )
                if not dynamic:
                    continue
                violation = Violation(
                    "DB-007",
                    path,
                    node.lineno,
                    "SQL 使用 f-string/format 拼接，必须用参数绑定（数据库规范 §5.5）",
                )
                if is_allowed(violation.rule, node.lineno, allows):
                    continue
                violations.append(violation)
    return violations


def mixin_columns(api_app: Path) -> dict[str, bool]:
    """从 db/base.py 的 mixin 类读出通用列是否有索引（id/created_at/...）。"""
    defaults = dict(MIXIN_COLUMNS)
    base = api_app / "db" / "base.py"
    if not base.is_file():
        return defaults
    tree = parse_ast(base)
    if tree is None:
        return defaults
    for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
        if "Id" not in cls.name and "Timestamp" not in cls.name:
            continue
        for stmt in cls.body:
            if not isinstance(stmt, ast.AnnAssign) or not isinstance(stmt.value, ast.Call):
                continue
            col = unparse(stmt.target)
            defaults[col] = (
                keyword_is_true(stmt.value, "index")
                or keyword_is_true(stmt.value, "primary_key")
                or keyword_is_true(stmt.value, "unique")
            )
    return defaults


def indexed_columns(api_app: Path) -> dict[str, dict[str, bool]]:
    """模型类 → {列名: 是否有索引}；mixin 通用列从 base.py 实读。"""
    result: dict[str, dict[str, bool]] = {}
    mixin = mixin_columns(api_app)
    for path in model_files(api_app):
        for cls in _model_classes(path):
            cols = dict(mixin)
            for stmt in cls.body:
                if not isinstance(stmt, ast.AnnAssign):
                    continue
                col = unparse(stmt.target)
                indexed = False
                if isinstance(stmt.value, ast.Call):
                    indexed = (
                        keyword_is_true(stmt.value, "index")
                        or keyword_is_true(stmt.value, "primary_key")
                        or keyword_is_true(stmt.value, "unique")
                    )
                cols[col] = indexed
            if len(cols) > len(mixin):
                result[cls.name] = cols
    return result


def check_order_by_index(api_app: Path) -> list[Violation]:
    """DB-008：order_by 使用无索引列（warn：小表可接受，大表会慢）。"""
    columns = indexed_columns(api_app)
    violations: list[Violation] = []
    for path in repo_files(api_app):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call) or call_name(node) != "order_by":
                continue
            # 只看 order_by 的实参：链路调用（.where(...)）里出现的列不是排序键，
            # 早先写法对整棵 Call 树遍历，会把 where 里的列误报成"无索引排序键"。
            for arg in (child for a in node.args for child in ast.walk(a)):
                if not isinstance(arg, ast.Attribute) or not isinstance(arg.value, ast.Name):
                    continue
                model, col = arg.value.id, arg.attr
                if model not in columns:
                    continue
                if columns[model].get(col, True):
                    continue
                violation = Violation(
                    "DB-008",
                    path,
                    arg.lineno,
                    f"order_by({model}.{col}) 但该列无索引（数据库规范 §5.1/§5.4）",
                    LEVEL_WARN,
                )
                if is_allowed(violation.rule, arg.lineno, allows):
                    continue
                violations.append(violation)
    return violations


SQL_LOOP_METHODS = {"get", "scalar", "scalars", "execute"}


def check_loop_queries(api_app: Path) -> list[Violation]:
    """DB-009：for 循环内禁止逐条执行 session 查询（N+1）。"""
    violations: list[Violation] = []
    seen: set[tuple[Path, int]] = set()
    for path in iter_files(api_app, {".py"}):
        text = read_text(path)
        allows = parse_allows(text)
        tree = parse_ast(path)
        if tree is None:
            continue
        functions = (
            node
            for node in ast.walk(tree)
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        )
        for function in functions:
            loops = (
                node
                for node in ast.walk(function)
                if isinstance(node, (ast.For, ast.AsyncFor))
            )
            for loop in loops:
                for node in ast.walk(loop):
                    if not isinstance(node, ast.Await) or not isinstance(node.value, ast.Call):
                        continue
                    call = node.value
                    if not isinstance(call.func, ast.Attribute):
                        continue
                    if call.func.attr not in SQL_LOOP_METHODS:
                        continue
                    owner = call.func.value
                    if not (isinstance(owner, ast.Name) and owner.id == "session"):
                        continue
                    key = (path, node.lineno)
                    if key in seen:
                        continue
                    seen.add(key)
                    if is_allowed("DB-009", node.lineno, allows):
                        continue
                    violations.append(
                        Violation(
                            "DB-009",
                            path,
                            node.lineno,
                            "for 循环内逐条执行 session 查询（N+1），改批量 IN/join "
                            "或把查询移到循环外（数据库规范 §5.4）",
                        )
                    )
    return violations


def run(api_app: Path) -> tuple[list[Violation], list[str]]:
    violations: list[Violation] = []
    violations += check_fk_index(api_app)
    violations += check_datetime_timezone(api_app)
    violations += check_float(api_app)
    violations += check_table_names(api_app)
    violations += check_repo_limit(api_app)
    violations += check_star_select(api_app)
    violations += check_sql_string_interp(api_app)
    violations += check_order_by_index(api_app)
    violations += check_loop_queries(api_app)
    return violations, []
