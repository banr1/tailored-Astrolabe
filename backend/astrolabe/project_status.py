"""
项目状态检测模块

检测 Lean 项目的状态：
- 是否是 Lean 项目
- 是否有构建缓存
- 是否需要初始化
"""

from pathlib import Path
from dataclasses import dataclass
from typing import Optional
import re


@dataclass
class ProjectStatus:
    """项目状态"""
    is_lean_project: bool  # 是否是 Lean 项目（有 lakefile.lean）
    has_lake_dir: bool  # 是否有 .lake 目录
    has_build_cache: bool  # 是否有构建缓存（.lake/build）
    has_ilean_files: bool  # 是否有 .ilean 索引文件
    uses_mathlib: bool  # 是否依赖 Mathlib
    lean_version: Optional[str]  # Lean 版本
    needs_init: bool  # 是否需要初始化

    def to_dict(self) -> dict:
        return {
            "is_lean_project": self.is_lean_project,
            "has_lake_dir": self.has_lake_dir,
            "has_build_cache": self.has_build_cache,
            "has_ilean_files": self.has_ilean_files,
            "uses_mathlib": self.uses_mathlib,
            "lean_version": self.lean_version,
            "needs_init": self.needs_init,
        }


def check_project_status(project_path: str) -> ProjectStatus:
    """
    检测项目状态

    Args:
        project_path: 项目路径

    Returns:
        ProjectStatus 对象
    """
    path = Path(project_path)

    # 1. 检查是否是 Lean 项目
    lakefile_lean = path / "lakefile.lean"
    lakefile_toml = path / "lakefile.toml"
    is_lean_project = lakefile_lean.exists() or lakefile_toml.exists()

    # 2. 检查 .lake 目录
    lake_dir = path / ".lake"
    has_lake_dir = lake_dir.exists() and lake_dir.is_dir()

    # 3. 检查构建缓存
    build_dir = path / ".lake" / "build"
    has_build_cache = build_dir.exists() and build_dir.is_dir()

    # 4. 检查 .ilean 文件
    has_ilean_files = False
    if has_build_cache:
        lib_dir = build_dir / "lib"
        if lib_dir.exists():
            # 递归查找 .ilean 文件
            ilean_files = list(lib_dir.rglob("*.ilean"))
            has_ilean_files = len(ilean_files) > 0

    # 5. 检查是否依赖 Mathlib
    uses_mathlib = False
    if lakefile_lean.exists():
        try:
            content = lakefile_lean.read_text()
            # 检查 require mathlib 或类似的依赖声明
            uses_mathlib = bool(re.search(r'require\s+.*mathlib', content, re.IGNORECASE))
        except Exception:
            pass
    elif lakefile_toml.exists():
        try:
            content = lakefile_toml.read_text()
            uses_mathlib = "mathlib" in content.lower()
        except Exception:
            pass

    # 6. 读取 Lean 版本
    lean_version = None
    toolchain_file = path / "lean-toolchain"
    if toolchain_file.exists():
        try:
            lean_version = toolchain_file.read_text().strip()
        except Exception:
            pass

    # 7. 判断是否需要初始化
    # 需要初始化的条件：是 Lean 项目，但没有 .ilean 文件
    needs_init = is_lean_project and not has_ilean_files

    return ProjectStatus(
        is_lean_project=is_lean_project,
        has_lake_dir=has_lake_dir,
        has_build_cache=has_build_cache,
        has_ilean_files=has_ilean_files,
        uses_mathlib=uses_mathlib,
        lean_version=lean_version,
        needs_init=needs_init,
    )
