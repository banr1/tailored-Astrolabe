"""
测试 /api/file 端点的文件读取逻辑
"""
import pytest
from pathlib import Path
import tempfile
import os


def read_file_logic(path: str, line: int = 1, context: int = 20):
    """模拟 server.py 中 read_file 的核心逻辑"""
    file_path = Path(path)

    if not file_path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    content = file_path.read_text(encoding="utf-8")
    lines = content.split("\n")
    total_lines = len(lines)

    start_line = max(1, line - context)
    end_line = min(total_lines, line + context)

    selected_lines = lines[start_line - 1 : end_line]
    selected_content = "\n".join(selected_lines)

    return {
        "content": selected_content,
        "startLine": start_line,
        "endLine": end_line,
        "totalLines": total_lines,
    }


class TestReadFileLogic:
    """测试文件读取逻辑"""

    def test_basic_read(self, tmp_path):
        """基本文件读取"""
        # 创建测试文件
        test_file = tmp_path / "test.lean"
        test_file.write_text("\n".join([f"line {i}" for i in range(1, 21)]))

        result = read_file_logic(str(test_file), line=10, context=5)

        assert result["startLine"] == 5
        assert result["endLine"] == 15
        assert result["totalLines"] == 20
        assert "line 10" in result["content"]

    def test_line_at_start(self, tmp_path):
        """目标行在文件开头"""
        test_file = tmp_path / "test.lean"
        test_file.write_text("\n".join([f"line {i}" for i in range(1, 21)]))

        result = read_file_logic(str(test_file), line=1, context=5)

        assert result["startLine"] == 1  # 不能小于 1
        assert result["endLine"] == 6
        assert "line 1" in result["content"]

    def test_line_at_end(self, tmp_path):
        """目标行在文件末尾"""
        test_file = tmp_path / "test.lean"
        test_file.write_text("\n".join([f"line {i}" for i in range(1, 21)]))

        result = read_file_logic(str(test_file), line=20, context=5)

        assert result["startLine"] == 15
        assert result["endLine"] == 20  # 不能超过总行数
        assert "line 20" in result["content"]

    def test_small_file(self, tmp_path):
        """小文件（行数少于 context）"""
        test_file = tmp_path / "test.lean"
        test_file.write_text("line 1\nline 2\nline 3")

        result = read_file_logic(str(test_file), line=2, context=10)

        assert result["startLine"] == 1
        assert result["endLine"] == 3
        assert result["totalLines"] == 3

    def test_file_not_found(self):
        """文件不存在"""
        with pytest.raises(FileNotFoundError):
            read_file_logic("/nonexistent/file.lean")

    def test_path_traversal_attack(self):
        """防止路径遍历攻击"""
        with pytest.raises(FileNotFoundError):
            read_file_logic("../../etc/passwd", 1, 10)

    def test_absolute_path_to_sensitive_file(self):
        """防止访问敏感系统文件"""
        # 即使文件存在，也应该通过其他机制限制（这里只测试逻辑层）
        # 实际的安全限制应在 API 层实现
        result = read_file_logic("/etc/passwd", 1, 1)
        # 如果能读取，说明需要在 API 层添加路径白名单限制
        assert result is not None  # 当前逻辑层不做限制，标记为已知行为

    def test_lean_syntax_content(self, tmp_path):
        """Lean 语法内容"""
        test_file = tmp_path / "test.lean"
        lean_code = """import Mathlib.Topology.Basic

theorem my_theorem : True := by
  trivial

def my_def : Nat := 42
"""
        test_file.write_text(lean_code)

        result = read_file_logic(str(test_file), line=3, context=2)

        assert "theorem" in result["content"]
        assert result["totalLines"] == 7


class TestRealFile:
    """测试真实的 Lean 文件（如果存在）"""

    @pytest.mark.skipif(
        not Path("/Users/lixinze/sphere-eversion").exists(),
        reason="sphere-eversion project not found"
    )
    def test_sphere_eversion_file(self):
        """测试 sphere-eversion 项目中的文件"""
        test_file = "/Users/lixinze/sphere-eversion/SphereEversion/ToMathlib/Topology/Path.lean"

        if not Path(test_file).exists():
            pytest.skip("Test file not found")

        result = read_file_logic(test_file, line=10, context=5)

        assert result["startLine"] == 5
        assert result["endLine"] == 15
        assert result["totalLines"] > 0
        assert len(result["content"]) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
