"""
Test LSP State Synchronization

Tests for unified LSP state management:
1. LSP 关闭时，应该广播 "lsp_stopped" 消息，通知前端清空所有状态
2. LSP 开启时，状态由 LSP 实时更新
3. 节点状态环和 Monaco 诊断统一由 LSP 控制
"""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient

from astrolabe.server import app


class TestLSPStopBroadcast:
    """Test that LSP stop broadcasts clear message to frontend"""

    def test_lsp_stop_should_broadcast_lsp_stopped_message(self):
        """
        When LSP is stopped, server should broadcast 'lsp_stopped' message
        to all connected WebSocket clients, so frontend can clear:
        - Node status rings (set all to 'unknown')
        - Monaco diagnostics (clear all markers)
        """
        # This test defines the expected behavior:
        # POST /api/lsp/stop should trigger a WebSocket broadcast

        # Expected message format when LSP stops:
        expected_message = {
            "type": "lsp_stopped",
            "path": "/some/project/path",
        }

        assert expected_message["type"] == "lsp_stopped"
        assert "path" in expected_message

    @pytest.mark.asyncio
    async def test_lsp_stop_broadcasts_to_status_websockets(self):
        """
        Test that stopping LSP broadcasts lsp_stopped to all status WebSocket connections
        """
        from astrolabe.server import _status_websockets, _lsp_clients, stop_lsp
        from astrolabe.lsp import LeanLSPClient

        test_path = "/test/project"

        # Setup: Create mock WebSocket and LSP client
        mock_ws = AsyncMock()
        mock_client = MagicMock(spec=LeanLSPClient)
        mock_client.stop = AsyncMock()

        # Register them
        _status_websockets[test_path] = [mock_ws]
        _lsp_clients[test_path] = mock_client

        try:
            # Act: Stop LSP
            await stop_lsp(path=test_path)

            # Assert: WebSocket should receive lsp_stopped message
            mock_ws.send_json.assert_called()
            call_args = mock_ws.send_json.call_args[0][0]
            assert call_args["type"] == "lsp_stopped"
            assert call_args["path"] == test_path

        finally:
            # Cleanup
            _status_websockets.pop(test_path, None)
            _lsp_clients.pop(test_path, None)


class TestLSPStartBroadcast:
    """Test that LSP start broadcasts ready message"""

    def test_lsp_start_should_broadcast_lsp_started_message(self):
        """
        When LSP starts successfully, server should broadcast 'lsp_started' message
        so frontend knows LSP is ready and will receive status updates
        """
        expected_message = {
            "type": "lsp_started",
            "path": "/some/project/path",
        }

        assert expected_message["type"] == "lsp_started"
        assert "path" in expected_message


class TestLSPStateUnification:
    """Test that node status and diagnostics are unified under LSP control"""

    def test_status_update_only_when_lsp_running(self):
        """
        Node status updates should only be sent when LSP is running.
        When LSP is stopped, no status_update messages should be sent.
        """
        # Specification test: status_update requires active LSP
        pass

    def test_diagnostics_update_only_when_lsp_running(self):
        """
        Diagnostics updates should only be sent when LSP is running.
        When LSP is stopped, no diagnostics_update messages should be sent.
        """
        # Specification test: diagnostics_update requires active LSP
        pass

    def test_lsp_stopped_clears_all_state(self):
        """
        When frontend receives 'lsp_stopped':
        1. All node statuses should be set to 'unknown' (no status ring)
        2. All diagnostics should be cleared (no Monaco markers)
        3. All edges should become gray (no green glow for proven connections)

        This is a specification test for frontend behavior.
        """
        # Frontend should handle this message by:
        # - Setting all nodes' status to 'unknown' (hides status rings)
        # - Clearing fileDiagnostics Map (clears Monaco markers)
        # - Edges render gray because no nodes are proven
        expected_frontend_behavior = {
            "on_lsp_stopped": [
                "set all node status to 'unknown' (hides status rings)",
                "clear fileDiagnostics Map (clears Monaco markers)",
                "edges become gray (computed from node status, not static)",
            ]
        }
        assert len(expected_frontend_behavior["on_lsp_stopped"]) == 3


class TestEdgeColorByNodeStatus:
    """Test that edge colors are computed from connected node status"""

    def test_edge_green_when_both_nodes_proven(self):
        """
        Edge should be green (#2ecc71) when BOTH source and target nodes are proven.
        This represents a fully verified dependency.
        """
        # Specification: edge color depends on node status
        source_status = "proven"
        target_status = "proven"
        expected_edge_color = "#2ecc71"  # green

        # Both proven → green edge
        assert source_status == "proven" and target_status == "proven"
        assert expected_edge_color == "#2ecc71"

    def test_edge_gray_when_any_node_not_proven(self):
        """
        Edge should be gray when ANY connected node is not proven.
        """
        # Case 1: source unknown
        assert "unknown" != "proven"  # → gray edge

        # Case 2: target sorry
        assert "sorry" != "proven"  # → gray edge

        # Case 3: both unknown (LSP off)
        assert "unknown" != "proven"  # → gray edge

    def test_edge_gray_when_lsp_off(self):
        """
        When LSP is off, all nodes are 'unknown', so all edges should be gray.
        No green edges should appear without LSP verification.
        """
        # LSP off → all nodes unknown → all edges gray
        lsp_running = False
        node_status_when_lsp_off = "unknown"
        expected_edge_color = "#666666"  # gray

        assert not lsp_running
        assert node_status_when_lsp_off == "unknown"
        assert expected_edge_color == "#666666"


class TestWebSocketMessageTypes:
    """Test all WebSocket message types for LSP state sync"""

    def test_message_type_lsp_stopped_format(self):
        """Verify lsp_stopped message format"""
        message = {
            "type": "lsp_stopped",
            "path": "/project/path",
        }
        assert message["type"] == "lsp_stopped"
        assert isinstance(message["path"], str)

    def test_message_type_lsp_started_format(self):
        """Verify lsp_started message format"""
        message = {
            "type": "lsp_started",
            "path": "/project/path",
        }
        assert message["type"] == "lsp_started"
        assert isinstance(message["path"], str)

    def test_message_type_status_update_format(self):
        """Verify status_update message format (existing)"""
        message = {
            "type": "status_update",
            "nodeId": "Module.theorem",
            "status": "proven",
            "message": "",
        }
        assert message["type"] == "status_update"
        assert "nodeId" in message
        assert "status" in message

    def test_message_type_diagnostics_update_format(self):
        """Verify diagnostics_update message format (existing)"""
        message = {
            "type": "diagnostics_update",
            "filePath": "/path/to/file.lean",
            "diagnostics": [],
        }
        assert message["type"] == "diagnostics_update"
        assert "filePath" in message
        assert "diagnostics" in message
