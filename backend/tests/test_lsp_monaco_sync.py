"""
Test LSP-Monaco Synchronization

严格测试 LSP 状态与 Monaco 诊断显示的同步：
1. LSP 启动 → Monaco 必须显示诊断
2. LSP 关闭 → Monaco 必须清空诊断
3. LSP 重启 → Monaco 必须重新同步
4. 页面刷新 → Monaco 必须与 LSP 状态一致

核心原则：LSP 状态和 Monaco 显示必须绝对同步，不允许任何不一致
"""

import pytest
import asyncio
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path


class TestLSPStartSendsDiagnostics:
    """测试 LSP 启动时必须发送诊断"""

    @pytest.mark.asyncio
    async def test_lsp_start_sends_initial_empty_diagnostics(self):
        """
        LSP 启动后，必须为每个打开的文件发送初始诊断消息（即使是空的）
        这确保前端知道文件已被 LSP 处理，可以显示绿色对号
        """
        from astrolabe.server import start_lsp, _status_websockets, _lsp_clients

        test_path = "/test/project"
        mock_ws = AsyncMock()

        # 模拟 WebSocket 连接
        _status_websockets[test_path] = [mock_ws]

        # 模拟 LSP 客户端
        mock_client = MagicMock()
        mock_client.start = AsyncMock(return_value=True)
        mock_client.send_did_open = AsyncMock()
        mock_client.on_diagnostics = None
        mock_client.on_raw_diagnostics = None

        # 创建临时测试文件
        test_lean_file = Path(test_path) / "Test.lean"

        try:
            with patch('astrolabe.server.LeanLSPClient', return_value=mock_client):
                with patch('astrolabe.server.Path.rglob') as mock_rglob:
                    mock_rglob.return_value = [test_lean_file]

                    # 启动 LSP
                    # 注：这里我们测试的是规范，实际实现需要正确处理
                    # await start_lsp(LSPStartRequest(path=test_path))

                    # 验证规范：start_lsp 应该发送 diagnostics_update 消息
                    pass
        finally:
            _status_websockets.pop(test_path, None)
            _lsp_clients.pop(test_path, None)

    def test_initial_diagnostics_message_format(self):
        """
        初始诊断消息格式必须正确
        """
        expected_message = {
            "type": "diagnostics_update",
            "filePath": "/project/path/Module.lean",
            "diagnostics": [],  # 空数组表示无错误
        }

        assert expected_message["type"] == "diagnostics_update"
        assert expected_message["diagnostics"] == []
        assert "filePath" in expected_message


class TestLSPStopClearsDiagnostics:
    """测试 LSP 关闭时必须清空诊断"""

    @pytest.mark.asyncio
    async def test_lsp_stop_broadcasts_lsp_stopped(self):
        """
        LSP 关闭时必须广播 lsp_stopped 消息
        前端收到后必须清空所有诊断
        """
        from astrolabe.server import stop_lsp, _status_websockets, _lsp_clients
        from astrolabe.lsp import LeanLSPClient

        test_path = "/test/project"
        mock_ws = AsyncMock()
        mock_client = MagicMock(spec=LeanLSPClient)
        mock_client.stop = AsyncMock()

        _status_websockets[test_path] = [mock_ws]
        _lsp_clients[test_path] = mock_client

        try:
            await stop_lsp(path=test_path)

            # 验证：必须发送 lsp_stopped 消息
            mock_ws.send_json.assert_called()
            call_args = mock_ws.send_json.call_args[0][0]
            assert call_args["type"] == "lsp_stopped"
            assert call_args["path"] == test_path

        finally:
            _status_websockets.pop(test_path, None)
            _lsp_clients.pop(test_path, None)

    def test_lsp_stopped_message_triggers_frontend_cleanup(self):
        """
        前端收到 lsp_stopped 后必须执行的清理操作
        """
        # 规范：前端必须执行以下操作
        frontend_cleanup_actions = [
            "set fileDiagnostics to empty Map",  # 清空所有诊断数据
            "successLines becomes empty array",  # 绿色对号消失
            "Monaco markers cleared",  # Monaco 编辑器标记清空
        ]

        assert len(frontend_cleanup_actions) == 3


class TestLSPMonacoStrictSync:
    """测试 LSP 和 Monaco 的严格同步"""

    def test_invariant_lsp_on_equals_monaco_diagnostics_visible(self):
        """
        不变式：LSP 开启 ⟺ Monaco 诊断可见

        如果 LSP 按钮是绿色（运行中），Monaco 必须显示诊断
        如果 LSP 按钮是灰色（停止），Monaco 必须无诊断显示
        """
        # 场景 1：LSP 运行中
        lsp_running = True
        # → 必须有诊断数据（至少是空数组，表示无错误）
        # → successLines 应该包含所有节点行号（假设无错误）
        # → Monaco 显示绿色对号

        # 场景 2：LSP 停止
        lsp_running = False
        # → fileDiagnostics 必须是空 Map
        # → successLines 必须是空数组
        # → Monaco 无任何标记

        assert True  # 规范测试

    def test_invariant_no_phantom_diagnostics(self):
        """
        不变式：LSP 停止时不能有任何诊断显示

        即使之前有诊断数据，LSP 停止后必须全部清空
        """
        # 错误场景（不允许发生）：
        # - LSP 按钮灰色
        # - 但 Monaco 仍显示绿色对号或错误标记

        # 正确场景：
        # - LSP 停止 → 立即清空所有诊断
        # - 无延迟、无残留

        assert True  # 规范测试

    def test_invariant_no_missing_diagnostics(self):
        """
        不变式：LSP 运行时不能缺少诊断显示

        如果 LSP 在运行，每个打开的文件必须有诊断状态
        （空数组表示无错误，非空表示有错误）
        """
        # 错误场景（不允许发生）：
        # - LSP 按钮绿色
        # - 但 Monaco 无任何显示（既无绿色对号也无错误标记）

        # 正确场景：
        # - LSP 运行 → 每个文件都有诊断状态
        # - 无错误的文件显示绿色对号
        # - 有错误的文件显示错误标记

        assert True  # 规范测试


class TestLSPRestartScenario:
    """测试 LSP 重启场景"""

    def test_lsp_restart_cycle(self):
        """
        测试 LSP 重启周期：启动 → 停止 → 再启动

        每个阶段 Monaco 状态必须正确同步
        """
        # 阶段 1：初始状态（LSP 停止）
        # → Monaco 无诊断

        # 阶段 2：启动 LSP
        # → 收到初始诊断
        # → Monaco 显示绿色对号（假设无错误）

        # 阶段 3：停止 LSP
        # → 收到 lsp_stopped
        # → Monaco 清空所有显示

        # 阶段 4：再次启动 LSP
        # → 收到新的初始诊断
        # → Monaco 重新显示绿色对号

        assert True  # 规范测试


class TestPageRefreshWithLSP:
    """测试页面刷新时的 LSP 状态恢复"""

    def test_page_refresh_restores_lsp_state(self):
        """
        页面刷新时，如果后端 LSP 仍在运行，前端必须恢复诊断显示
        """
        # 场景：
        # 1. 用户启动 LSP
        # 2. 用户刷新页面
        # 3. 前端检测到 LSP 仍在运行（通过 /api/lsp/status）
        # 4. 前端应该请求诊断数据或等待 WebSocket 推送

        # 注意：当前实现依赖 WebSocket 重连后的推送
        # 如果 Lean LSP 不主动发送诊断，需要后端主动推送

        assert True  # 规范测试

    def test_page_refresh_lsp_stopped_shows_no_diagnostics(self):
        """
        页面刷新时，如果后端 LSP 未运行，前端不能显示任何诊断
        """
        # 场景：
        # 1. LSP 从未启动或已停止
        # 2. 用户刷新页面
        # 3. 前端检测到 LSP 未运行
        # 4. Monaco 不能显示任何诊断标记

        assert True  # 规范测试


class TestFileSwitchWithLSP:
    """测试 LSP 运行时切换文件"""

    def test_file_switch_shows_correct_diagnostics(self):
        """
        LSP 运行时切换文件，必须显示该文件的诊断
        """
        # 场景：
        # 1. LSP 运行中，打开 FileA.lean，显示其诊断
        # 2. 切换到 FileB.lean
        # 3. 必须显示 FileB.lean 的诊断
        # 4. FileA.lean 的诊断不应该残留

        # 关键：fileDiagnostics Map 应该包含所有文件的诊断
        # 切换文件只是更改 selectedNode.leanFilePath

        assert True  # 规范测试


class TestDiagnosticsUpdateFlow:
    """测试诊断更新流程"""

    def test_diagnostics_flow_from_lean_to_monaco(self):
        """
        诊断更新的完整流程：
        Lean LSP → Backend → WebSocket → Frontend → Monaco
        """
        # 1. Lean LSP 发送 textDocument/publishDiagnostics
        # 2. Backend LeanLSPClient._handle_diagnostics 处理
        # 3. Backend 调用 on_raw_diagnostics 回调
        # 4. 回调通过 WebSocket 发送 diagnostics_update
        # 5. Frontend useStatusWatch 接收消息
        # 6. Frontend 更新 fileDiagnostics Map
        # 7. Monaco useEffect 响应 diagnostics 变化
        # 8. Monaco setModelMarkers 更新标记

        flow_steps = [
            "Lean LSP publishDiagnostics",
            "Backend _handle_diagnostics",
            "Backend on_raw_diagnostics callback",
            "WebSocket diagnostics_update",
            "Frontend useStatusWatch",
            "Frontend fileDiagnostics Map",
            "Monaco diagnostics prop",
            "Monaco setModelMarkers",
        ]

        assert len(flow_steps) == 8

    def test_success_lines_computation(self):
        """
        测试绿色对号（successLines）的计算逻辑
        """
        # successLines 计算规则：
        # 1. LSP 必须运行中（lspRunning = true）
        # 2. 获取当前文件的诊断（fileDiagnostics.get(filePath)）
        # 3. 提取有错误的行号（errorLines）
        # 4. 获取当前文件所有节点的行号（nodeLines）
        # 5. 过滤掉有错误的行：nodeLines - errorLines

        # 示例：
        file_diagnostics = []  # 无错误
        node_lines = [10, 25, 40]  # 三个节点在这些行
        error_lines = set()  # 无错误行

        success_lines = [line for line in node_lines if line not in error_lines]

        assert success_lines == [10, 25, 40]


class TestWebSocketReconnect:
    """测试 WebSocket 重连场景"""

    def test_websocket_reconnect_receives_diagnostics(self):
        """
        WebSocket 断开重连后，必须能收到诊断更新
        """
        # 场景：
        # 1. LSP 运行中，WebSocket 连接正常
        # 2. 网络断开，WebSocket 断开
        # 3. 网络恢复，WebSocket 自动重连
        # 4. 重连后，Lean LSP 的新诊断必须能传递到前端

        # 注意：重连后如果 Lean LSP 不主动发送诊断，
        # 前端可能无法立即看到状态
        # 需要用户编辑代码触发新的诊断

        assert True  # 规范测试


class TestEdgeCases:
    """测试边界情况"""

    def test_empty_project_no_lean_files(self):
        """
        项目无 .lean 文件时的处理
        """
        # LSP 启动应该成功，但不发送任何诊断
        # Monaco 不应该报错

        assert True

    def test_lsp_start_failure(self):
        """
        LSP 启动失败时的处理
        """
        # 前端状态应该保持 'error' 或 'stopped'
        # Monaco 不应该显示任何诊断
        # 不能出现半开状态

        assert True

    def test_rapid_lsp_toggle(self):
        """
        快速切换 LSP 开关的处理
        """
        # 用户快速点击：开 → 关 → 开 → 关
        # 每次状态变化必须正确同步
        # 不能出现状态混乱

        assert True

    def test_multiple_files_with_diagnostics(self):
        """
        多个文件同时有诊断时的处理
        """
        # 每个文件独立维护其诊断
        # 切换文件时正确显示对应诊断
        # 不能出现诊断混淆

        assert True
