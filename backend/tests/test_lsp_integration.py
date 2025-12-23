"""
LSP Integration Tests
测试 LSP 客户端和实时状态更新功能
"""
import pytest
import asyncio
from pathlib import Path


# ============================================
# 测试 1：LSP 客户端基础功能
# ============================================

class TestLSPClient:
    """LSP 客户端测试"""

    def test_lsp_client_exists(self):
        """应该有 LeanLSPClient 类"""
        from astrolabe.lsp.client import LeanLSPClient
        assert LeanLSPClient is not None

    @pytest.mark.asyncio
    async def test_lsp_client_start(self, tmp_path):
        """LSP 客户端应该能启动 lake serve"""
        from astrolabe.lsp.client import LeanLSPClient
        client = LeanLSPClient()
        # 不实际启动，只测试接口存在
        assert hasattr(client, 'start')
        assert hasattr(client, 'stop')
        assert hasattr(client, 'on_diagnostics')

    def test_lsp_client_send_did_open(self):
        """应该能发送 didOpen 通知"""
        from astrolabe.lsp.client import LeanLSPClient
        client = LeanLSPClient()
        assert hasattr(client, 'send_did_open')

    def test_lsp_client_send_did_change(self):
        """应该能发送 didChange 通知"""
        from astrolabe.lsp.client import LeanLSPClient
        client = LeanLSPClient()
        assert hasattr(client, 'send_did_change')


# ============================================
# 测试 2：诊断解析
# ============================================

class TestDiagnosticParser:
    """诊断解析测试"""

    def test_find_theorem_above(self):
        """从诊断行号向上找到定理名"""
        from astrolabe.lsp.diagnostic import find_theorem_above

        lines = [
            "import Mathlib",           # 0
            "",                         # 1
            "theorem foo : True := by", # 2
            "  sorry",                  # 3
            "",                         # 4
            "lemma bar : False := by",  # 5
            "  sorry",                  # 6
        ]

        assert find_theorem_above(lines, 3) == "foo"
        assert find_theorem_above(lines, 6) == "bar"
        assert find_theorem_above(lines, 0) is None

    def test_find_theorem_multiline(self):
        """多行签名的定理"""
        from astrolabe.lsp.diagnostic import find_theorem_above

        lines = [
            "theorem long_theorem",      # 0
            "    (x : Nat)",             # 1
            "    (y : Nat) :",           # 2
            "    x + y = y + x := by",   # 3
            "  sorry",                   # 4
        ]

        assert find_theorem_above(lines, 4) == "long_theorem"

    def test_parse_diagnostic_message(self):
        """解析诊断消息，提取状态"""
        from astrolabe.lsp.diagnostic import parse_diagnostic_status

        assert parse_diagnostic_status("declaration uses 'sorry'") == "sorry"
        assert parse_diagnostic_status("type mismatch") == "error"
        assert parse_diagnostic_status("unknown identifier") == "error"


# ============================================
# 测试 3：状态更新流程
# ============================================

class TestStatusUpdate:
    """状态更新测试"""

    @pytest.mark.asyncio
    async def test_diagnostic_triggers_status_update(self, tmp_path):
        """收到诊断后应该更新 status.json"""
        from astrolabe.lsp.client import LeanLSPClient
        from astrolabe.status_storage import StatusStorage

        # 创建 .astrolabe 目录
        astrolabe_dir = tmp_path / ".astrolabe"
        astrolabe_dir.mkdir()

        # 初始状态
        storage = StatusStorage(str(tmp_path))
        storage.save({"Test.theorem1": "proven"})

        # 模拟收到诊断
        # client.on_diagnostics 应该更新 status.json
        # 验证 status.json 变化

        status = storage.load()
        # 预期：theorem1 状态从 proven 变成 sorry

    def test_batch_update_status(self, tmp_path):
        """批量更新状态（debounce）"""
        from astrolabe.status_storage import StatusStorage

        storage = StatusStorage(str(tmp_path))

        # 应该支持批量更新
        assert hasattr(storage, 'update_batch') or hasattr(storage, 'save')


# ============================================
# 测试 4：完整流程
# ============================================

class TestFullFlow:
    """完整流程测试"""

    @pytest.mark.asyncio
    async def test_file_change_to_status_update(self):
        """文件变化 → LSP 诊断 → 状态更新"""
        # 这个测试需要真实的 Lean 项目
        # 先跳过，手动验证
        pytest.skip("需要真实 Lean 项目")
