"""LAYOUT 规则：后端目录形态与文件行数。

对应规范：[后端规范 §4](../docs/规范/后端规范.md) 文件行数上限、[§2/§3] 目录与分层。
规则 ID：LAYOUT-001 ~ LAYOUT-009。
"""

from __future__ import annotations

from pathlib import Path

from _common import (
    LEVEL_WARN,
    SOURCE_SUFFIXES,
    Violation,
    collects,
    header_allows,
    iter_files,
    line_count,
    parse_allows,
    parse_ast,
    read_text,
)

HARD_LIMIT = 1500
WARN_LIMIT = 600
# 模块层单文件上限：纯装配层窄，模型/DTO 层宽
LAYER_LIMITS: dict[str, int] = {
    "service.py": 200,
    "router.py": 200,
    "repo.py": 200,
    "schemas.py": 400,
    "models.py": 400,
}
LAYER_DIR_LIMITS: dict[str, int] = {
    "service": 200,
    "router": 200,
    "repo": 200,
    "schemas": 400,
    "models": 400,
}
FLAT_LAYER_SUFFIXES = ("_service.py", "_repo.py", "_router.py", "_schemas.py", "_models.py")
MODULE_ROOT_MAX_FILES = 10


def module_dirs(api_app: Path) -> list[Path]:
    modules_root = api_app / "modules"
    if not modules_root.exists():
        return []
    return sorted(p for p in modules_root.iterdir() if p.is_dir() and not p.name.startswith("_"))


def check_file_sizes(root: Path) -> list[Violation]:
    """LAYOUT-001（>1500 行，error）/ LAYOUT-002（>600 行，warn）。"""
    violations: list[Violation] = []
    for path in iter_files(root, SOURCE_SUFFIXES):
        text = read_text(path)
        allowed = header_allows(text)
        count = len(text.splitlines())

        if count > HARD_LIMIT and "LAYOUT-001" not in allowed:
            violations.append(
                Violation(
                    "LAYOUT-001",
                    path,
                    1,
                    f"文件 {count} 行，超过硬红线 {HARD_LIMIT} 行，必须拆分"
                    "（见后端规范 §4）",
                )
            )
        elif count > WARN_LIMIT and "LAYOUT-002" not in allowed:
            violations.append(
                Violation(
                    "LAYOUT-002",
                    path,
                    1,
                    f"文件 {count} 行，超过预警线 {WARN_LIMIT} 行，请规划拆分",
                    LEVEL_WARN,
                )
            )
    return violations


def check_layer_file_sizes(api_app: Path) -> list[Violation]:
    """LAYOUT-003：模块层文件超上限必须拆成目录（单文件形态与目录内文件同样受限）。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        for name, limit in LAYER_LIMITS.items():
            flat = module / name
            if flat.is_file() and not _exempted(flat, "LAYOUT-003"):
                count = line_count(flat)
                if count > limit:
                    violations.append(
                        Violation(
                            "LAYOUT-003",
                            flat,
                            1,
                            f"{name} {count} 行，超过 {limit} 行，"
                            f"须改为 {name[:-3]}/ 目录按资源拆分",
                        )
                    )
        for dirname, limit in LAYER_DIR_LIMITS.items():
            layer_dir = module / dirname
            if not layer_dir.is_dir():
                continue
            for path in iter_files(layer_dir, {".py"}):
                if _exempted(path, "LAYOUT-003"):
                    continue
                count = line_count(path)
                if count > limit:
                    violations.append(
                        Violation(
                            "LAYOUT-003",
                            path,
                            1,
                            f"{dirname}/ 内文件 {count} 行，超过 {limit} 行，按资源继续拆",
                        )
                    )
    return violations


def check_dir_conflicts(api_app: Path) -> list[Violation]:
    """LAYOUT-007：同层 `service.py` 与 `service/` 不得并存。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        for dirname in LAYER_DIR_LIMITS:
            flat = module / f"{dirname}.py"
            layer_dir = module / dirname
            if flat.is_file() and layer_dir.is_dir():
                violations.append(
                    Violation(
                        "LAYOUT-007",
                        flat,
                        1,
                        f"{dirname}.py 与 {dirname}/ 并存，二选一（多资源用目录）",
                    )
                )
    return violations


def check_flat_layer_naming(api_app: Path) -> list[Violation]:
    """LAYOUT-006：模块根禁止平铺 `*_service.py` / `*_repo.py` 等按资源命名的文件。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        for path in sorted(module.iterdir()):
            if path.is_file() and path.name.endswith(FLAT_LAYER_SUFFIXES):
                violations.append(
                    Violation(
                        "LAYOUT-006",
                        path,
                        1,
                        "按资源命名的层文件平铺在模块根，"
                        f"应放入 {path.stem.split('_')[-1]}/ 目录",
                    )
                )
    return violations


def check_module_root_files(api_app: Path) -> list[Violation]:
    """LAYOUT-008：模块根 .py 文件过多（>10）说明该分层了。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        files = [p for p in module.iterdir() if p.is_file() and p.suffix == ".py"]
        if len(files) > MODULE_ROOT_MAX_FILES:
            violations.append(
                Violation(
                    "LAYOUT-008",
                    module,
                    1,
                    f"模块根有 {len(files)} 个 .py 文件（上限 {MODULE_ROOT_MAX_FILES}），"
                    "考虑按资源收进子目录",
                    LEVEL_WARN,
                )
            )
    return violations


def check_layer_import_direction(api_app: Path) -> list[Violation]:
    """LAYOUT-004：repo 不得依赖 schemas；LAYOUT-005：core 不得依赖 modules。"""
    violations: list[Violation] = []
    for module in module_dirs(api_app):
        repo_files = [module / "repo.py"] if (module / "repo.py").is_file() else []
        repo_dir = module / "repo"
        if repo_dir.is_dir():
            repo_files += list(iter_files(repo_dir, {".py"}))
        for path in repo_files:
            if not path.is_file():
                continue
            violations += _check_imports(path, {"schemas"}, "LAYOUT-004", "repo 层依赖了 schemas")

    core = api_app / "core"
    if core.exists():
        for path in iter_files(core, {".py"}):
            violations += _check_imports(
                path,
                {"modules"},
                "LAYOUT-005",
                "core 层依赖了 modules（依赖方向倒置）",
                prefix=True,
            )
    return violations


def check_tests_layout(api_app: Path) -> list[Violation]:
    """LAYOUT-009：tests/ 根平铺 test_*.py 必报；只能落 tests/core/ 或 tests/modules/**。"""
    violations: list[Violation] = []
    tests_root = api_app.parent / "tests"
    if not tests_root.is_dir():
        return violations
    for path in iter_files(tests_root, {".py"}):
        if not path.name.startswith("test_"):
            continue
        parts = path.relative_to(tests_root).parts
        if len(parts) >= 2 and parts[0] in {"core", "modules"}:
            continue
        if _exempted(path, "LAYOUT-009"):
            continue
        violations.append(
            Violation(
                "LAYOUT-009",
                path,
                1,
                "test_* 平铺在 tests/ 根，应按归属归入 tests/core/ 或 tests/modules/<module>/"
                "（见测试规范 §4）",
            )
        )
    return violations


def _check_imports(
    path: Path,
    targets: set[str],
    rule: str,
    message: str,
    prefix: bool = False,
) -> list[Violation]:
    tree = parse_ast(path)
    if tree is None:
        return []
    text = read_text(path)
    allows = parse_allows(text)
    violations: list[Violation] = []
    exemptions: list[str] = []
    for node in ast_walk_imports(tree):
        module = node.module or ""
        names = [alias.name for alias in node.names]
        hit = False
        for target in targets:
            if prefix:
                # 按路径段判断：app.modules.auth → 段 ['app','modules','auth']
                hit = hit or target in module.split(".")
            else:
                hit = hit or module == target or module.endswith(f".{target}") or target in names
        if not hit:
            continue
        violation = Violation(rule, path, node.lineno, message)
        if collects(exemptions, violation, allows):
            continue
        violations.append(violation)
    return violations


def ast_walk_imports(tree):
    import ast

    return [n for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]


def _exempted(path: Path, rule: str) -> bool:
    return rule in header_allows(read_text(path))


def run(api_app: Path, repo_root: Path) -> tuple[list[Violation], list[str]]:
    """执行全部 LAYOUT 规则。repo_root 用于全仓库大文件扫描。"""
    exemptions: list[str] = []
    violations: list[Violation] = []
    violations += check_file_sizes(repo_root)
    violations += check_layer_file_sizes(api_app)
    violations += check_dir_conflicts(api_app)
    violations += check_flat_layer_naming(api_app)
    violations += check_module_root_files(api_app)
    violations += check_layer_import_direction(api_app)
    violations += check_tests_layout(api_app)
    return violations, exemptions
