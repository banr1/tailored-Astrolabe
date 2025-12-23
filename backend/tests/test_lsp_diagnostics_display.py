"""
LSP Diagnostics Display Tests

TDD: 测试 LSP 诊断信息推送到前端的功能

测试目标:
1. LeanLSPClient 应该支持 on_raw_diagnostics 回调
2. _handle_diagnostics 应该调用 on_raw_diagnostics
3. 回调应该收到完整的诊断列表 (file_path, diagnostics[])
4. WebSocket 应该推送 diagnostics_update 消息
"""

import pytest
from unittest.mock import Mock, AsyncMock, patch
from pathlib import Path


# ============================================
# Test 1: LeanLSPClient 支持 on_raw_diagnostics 回调
# ============================================
class TestRawDiagnosticsCallback:
    """原始诊断回调测试"""

    def test_client_has_on_raw_diagnostics_property(self):
        """LeanLSPClient 应该有 on_raw_diagnostics 属性"""
        from astrolabe.lsp.client import LeanLSPClient

        client = LeanLSPClient()

        # 应该有 on_raw_diagnostics 属性
        assert hasattr(client, 'on_raw_diagnostics')

    def test_can_set_on_raw_diagnostics_callback(self):
        """应该能设置 on_raw_diagnostics 回调"""
        from astrolabe.lsp.client import LeanLSPClient

        client = LeanLSPClient()
        callback = Mock()

        # 应该能设置回调
        client.on_raw_diagnostics = callback

        # 应该能读取回调
        assert client.on_raw_diagnostics == callback


# ============================================
# Test 2: _handle_diagnostics 调用 on_raw_diagnostics
# ============================================
class TestHandleDiagnosticsCallsRawCallback:
    """_handle_diagnostics 应该调用 on_raw_diagnostics"""

    @pytest.mark.asyncio
    async def test_handle_diagnostics_calls_raw_callback(self):
        """收到诊断时应该调用 on_raw_diagnostics"""
        from astrolabe.lsp.client import LeanLSPClient
        from astrolabe.lsp.protocol import Diagnostic

        client = LeanLSPClient()
        client._project_path = "/test/project"
        client._running = True

        # 设置回调
        raw_callback = Mock()
        client.on_raw_diagnostics = raw_callback

        # 模拟收到诊断
        params = {
            "uri": "file:///test/project/Test.lean",
            "diagnostics": [
                {
                    "range": {
                        "start": {"line": 10, "character": 5},
                        "end": {"line": 10, "character": 15},
                    },
                    "severity": 1,  # Error
                    "message": "type mismatch",
                    "source": "lean4",
                }
            ]
        }

        await client._handle_diagnostics(params)

        # on_raw_diagnostics 应该被调用
        raw_callback.assert_called_once()

        # 检查调用参数
        call_args = raw_callback.call_args
        file_path, diagnostics = call_args[0]

        assert file_path == "/test/project/Test.lean"
        assert len(diagnostics) == 1
        assert diagnostics[0].message == "type mismatch"
        assert diagnostics[0].severity == 1

    @pytest.mark.asyncio
    async def test_handle_diagnostics_with_empty_list(self):
        """诊断列表为空时也应该调用 on_raw_diagnostics"""
        from astrolabe.lsp.client import LeanLSPClient

        client = LeanLSPClient()
        client._project_path = "/test/project"
        client._running = True
        client._file_theorems = {}

        # 设置回调
        raw_callback = Mock()
        client.on_raw_diagnostics = raw_callback

        # 模拟收到空诊断（表示没有错误）
        params = {
            "uri": "file:///test/project/Test.lean",
            "diagnostics": []
        }

        await client._handle_diagnostics(params)

        # on_raw_diagnostics 应该被调用（即使是空列表）
        raw_callback.assert_called_once()

        # 检查调用参数
        call_args = raw_callback.call_args
        file_path, diagnostics = call_args[0]

        assert file_path == "/test/project/Test.lean"
        assert len(diagnostics) == 0


# ============================================
# Test 3: 诊断信息格式正确
# ============================================
class TestDiagnosticsFormat:
    """诊断信息格式测试"""

    @pytest.mark.asyncio
    async def test_diagnostics_contain_position_info(self):
        """诊断应该包含位置信息"""
        from astrolabe.lsp.client import LeanLSPClient

        client = LeanLSPClient()
        client._project_path = "/test/project"
        client._running = True

        raw_callback = Mock()
        client.on_raw_diagnostics = raw_callback

        params = {
            "uri": "file:///test/project/Test.lean",
            "diagnostics": [
                {
                    "range": {
                        "start": {"line": 5, "character": 10},
                        "end": {"line": 5, "character": 20},
                    },
                    "severity": 2,  # Warning
                    "message": "declaration uses 'sorry'",
                    "source": "lean4",
                }
            ]
        }

        await client._handle_diagnostics(params)

        _, diagnostics = raw_callback.call_args[0]
        diag = diagnostics[0]

        # 检查位置信息 (0-indexed from LSP)
        assert diag.range_start_line == 5
        assert diag.range_start_char == 10
        assert diag.range_end_line == 5
        assert diag.range_end_char == 20

    @pytest.mark.asyncio
    async def test_diagnostics_contain_severity(self):
        """诊断应该包含严重程度"""
        from astrolabe.lsp.client import LeanLSPClient

        client = LeanLSPClient()
        client._project_path = "/test/project"
        client._running = True

        raw_callback = Mock()
        client.on_raw_diagnostics = raw_callback

        params = {
            "uri": "file:///test/project/Test.lean",
            "diagnostics": [
                {
                    "range": {"start": {"line": 0, "character": 0}, "end": {"line": 0, "character": 1}},
                    "severity": 1,  # Error
                    "message": "error",
                },
                {
                    "range": {"start": {"line": 1, "character": 0}, "end": {"line": 1, "character": 1}},
                    "severity": 2,  # Warning
                    "message": "warning",
                },
                {
                    "range": {"start": {"line": 2, "character": 0}, "end": {"line": 2, "character": 1}},
                    "severity": 3,  # Info
                    "message": "info",
                },
            ]
        }

        await client._handle_diagnostics(params)

        _, diagnostics = raw_callback.call_args[0]

        assert diagnostics[0].severity == 1  # Error
        assert diagnostics[1].severity == 2  # Warning
        assert diagnostics[2].severity == 3  # Info


# ============================================
# Test 4: RawDiagnosticsCallback 类型定义
# ============================================
class TestRawDiagnosticsCallbackType:
    """RawDiagnosticsCallback 类型测试"""

    def test_callback_type_exists(self):
        """RawDiagnosticsCallback 类型应该存在"""
        from astrolabe.lsp.client import RawDiagnosticsCallback

        # 类型应该存在
        assert RawDiagnosticsCallback is not None

    def test_callback_type_signature(self):
        """回调签名应该是 (file_path: str, diagnostics: list[Diagnostic]) -> None"""
        from astrolabe.lsp.client import RawDiagnosticsCallback, LeanLSPClient
        from astrolabe.lsp.protocol import Diagnostic

        # 创建符合签名的函数
        def valid_callback(file_path: str, diagnostics: list) -> None:
            pass

        client = LeanLSPClient()

        # 应该能设置这个回调
        client.on_raw_diagnostics = valid_callback
        assert client.on_raw_diagnostics == valid_callback
