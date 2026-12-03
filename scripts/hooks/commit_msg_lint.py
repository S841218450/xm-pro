#!/usr/bin/env python3
"""commit-msg hook：校验提交信息格式 `emoji 类型(范围): 中文描述`。

唯一事实源：docs/规范/工程规范.md §3。
退出码：0 通过 / 1 格式错误（hook 阻止提交）。

用法：python3 scripts/hooks/commit_msg_lint.py <commit-msg-file>
"""

import re
import sys
from pathlib import Path

# 类型 → emoji 映射（与工程规范 §3 一致）
TYPE_EMOJI = {
    "功能": "✨",
    "修复": "🐛",
    "文档": "📝",
    "重构": "♻️",
    "格式": "🎨",
    "测试": "✅",
    "性能": "⚡",
    "构建": "📦",
    "配置": "🔧",
    "依赖": "⬆️",
    "清理": "🗑️",
    "维护": "🛠️",
    "合并": "🔀",
}

# 范围词表：仓库级 + orchard 内细分
SCOPES = {
    "portal",
    "server",
    "extractor",
    "extension",
    "infra",
    "orchard",
    "api",
    "admin-web",
    "h5",
    "shared",
    "docs",
}

# 标题行：emoji + 空格 + 中文类型 + (可选范围) + ": " + 描述
HEADER_RE = re.compile(
    r"^(?P<emoji>\S+)\s+(?P<type>[^\s(（]+)(?:[(（](?P<scope>[^)）]+)[)）])?:\s+(?P<desc>.+)$"
)

# 允许跳过校验的特殊提交（merge/revert/revert 嵌套自动生成格式）
SKIP_PREFIXES = ("Merge ", "Revert ", "fixup!", "squash!")

# 描述须以中文（含中文标点/字母数字混排均可）开头，禁止纯英文开头
DESC_CJK_RE = re.compile(r"[\u4e00-\u9fff]")

# 合并提交的 emoji 允许在标题外单独出现（git 默认 Merge 提交不走此路径）


def fail(line_no: int, msg: str) -> None:
    print(f"[commit-msg] 第 {line_no} 行：{msg}", file=sys.stderr)


def check_header(header: str) -> bool:
    m = HEADER_RE.match(header)
    if not m:
        print(
            "[commit-msg] 标题行格式应为：emoji 类型(范围): 中文描述（范围可省略）",
            file=sys.stderr,
        )
        return False

    ok = True
    emoji, ctype, scope, desc = m.group("emoji"), m.group("type"), m.group("scope"), m.group("desc")

    if ctype not in TYPE_EMOJI:
        fail(1, f"未知类型「{ctype}」，允许：{' '.join(TYPE_EMOJI)}（禁用 feat/fix 等英文类型）")
        ok = False
    elif TYPE_EMOJI[ctype] != emoji:
        fail(1, f"类型「{ctype}」应使用 emoji「{TYPE_EMOJI[ctype]}」，实际为「{emoji}」")
        ok = False

    if scope is not None and scope not in SCOPES:
        fail(1, f"未知范围「{scope}」，允许：{' '.join(sorted(SCOPES))}")
        ok = False

    if not DESC_CJK_RE.search(desc):
        fail(1, "描述须为中文（至少含一个中文字符）")
        ok = False

    return ok


def main() -> int:
    if len(sys.argv) != 2:
        print("用法：python3 scripts/hooks/commit_msg_lint.py <commit-msg-file>", file=sys.stderr)
        return 1

    msg_file = Path(sys.argv[1])
    lines = msg_file.read_text(encoding="utf-8").splitlines()
    if not lines or not lines[0].strip():
        print("[commit-msg] 提交信息为空", file=sys.stderr)
        return 1

    header = lines[0].strip()
    if header.startswith(SKIP_PREFIXES):
        return 0

    ok = check_header(header)

    # 正文行宽 ≤ 72 字符（按 unicode 码点计）
    for i, line in enumerate(lines[1:], start=2):
        if len(line) > 72:
            fail(i, f"正文行宽 {len(line)} 超过 72 字符")
            ok = False

    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
