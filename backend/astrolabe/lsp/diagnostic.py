"""
Diagnostic Parser

解析 LSP 诊断信息，提取定理名和状态
"""

import re
from typing import Optional


# 声明关键字
DECL_KEYWORDS = {"theorem", "lemma", "def", "definition", "axiom", "example"}

# 匹配声明开头的正则
DECL_PATTERN = re.compile(
    r"^\s*(theorem|lemma|def|definition|axiom|example)\s+(\w+)",
    re.IGNORECASE
)


def find_theorem_above(lines: list[str], line: int) -> Optional[str]:
    """
    从诊断行号向上搜索，找到所属的定理/引理名称

    Args:
        lines: 源文件所有行
        line: 诊断所在行号（0-indexed）

    Returns:
        定理名，找不到返回 None
    """
    if not lines or line < 0 or line >= len(lines):
        return None

    # 从当前行向上搜索
    for i in range(line, -1, -1):
        match = DECL_PATTERN.match(lines[i])
        if match:
            return match.group(2)

    return None


def parse_diagnostic_status(message: str) -> str:
    """
    从诊断消息解析节点状态

    Args:
        message: 诊断消息内容

    Returns:
        状态: "sorry" | "error"
    """
    message_lower = message.lower()

    # sorry 检测
    if "sorry" in message_lower:
        return "sorry"

    # 其他都是 error
    return "error"


def get_module_name(file_path: str, project_root: str) -> str:
    """
    从文件路径获取模块名

    例如：/path/to/project/Foo/Bar.lean -> Foo.Bar

    Args:
        file_path: 文件绝对路径
        project_root: 项目根目录

    Returns:
        模块名
    """
    from pathlib import Path

    fp = Path(file_path)
    pr = Path(project_root)

    # 获取相对路径
    try:
        rel = fp.relative_to(pr)
    except ValueError:
        # 不在项目目录下
        return fp.stem

    # 移除 .lean 后缀，转换分隔符
    parts = rel.with_suffix("").parts
    return ".".join(parts)


def make_full_name(module_name: str, theorem_name: str) -> str:
    """
    构造完整的定理名（包含模块名）

    Args:
        module_name: 模块名（如 Foo.Bar）
        theorem_name: 定理名（如 my_theorem）

    Returns:
        完整名称（如 Foo.Bar.my_theorem）
    """
    return f"{module_name}.{theorem_name}"


def find_all_theorems(lines: list[str]) -> list[str]:
    """
    查找文件中所有定理/引理名称

    Args:
        lines: 源文件所有行

    Returns:
        定理名列表
    """
    theorems = []
    for line in lines:
        match = DECL_PATTERN.match(line)
        if match:
            theorems.append(match.group(2))
    return theorems
