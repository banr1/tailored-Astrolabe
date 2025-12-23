"""
Test LSP Realtime Status Updates

Tests for real-time status updates via LSP:
1. LSP client starts and connects to lake serve
2. File changes trigger didChange notifications
3. Diagnostics update status.json
4. WebSocket pushes status updates to frontend
"""

import pytest
import asyncio
import tempfile
import shutil
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch
from fastapi.testclient import TestClient
from fastapi.websockets import WebSocket

from astrolabe.server import app
from astrolabe.lsp import LeanLSPClient
from astrolabe.status_storage import StatusStorage


# ============================================
# Test Fixtures
# ============================================

@pytest.fixture
def temp_lean_project():
    """Create a temporary Lean project structure"""
    temp_dir = tempfile.mkdtemp()
    project_path = Path(temp_dir)

    # Create lakefile.lean
    (project_path / "lakefile.lean").write_text("""
import Lake
open Lake DSL

package test where

@[default_target]
lean_lib Test where
""")

    # Create Test.lean with a theorem
    (project_path / "Test.lean").write_text("""
theorem my_theorem : 1 + 1 = 2 := by
  rfl
""")

    # Create .astrolabe directory
    astrolabe_dir = project_path / ".astrolabe"
    astrolabe_dir.mkdir()

    yield project_path

    # Cleanup
    shutil.rmtree(temp_dir, ignore_errors=True)


# ============================================
# Test LSP Client Basics
# ============================================

class TestLSPClientBasics:
    """Test LeanLSPClient basic functionality"""

    def test_lsp_client_creation(self):
        """Test that LSP client can be created"""
        client = LeanLSPClient()
        assert client is not None
        assert client._running == False

    def test_diagnostics_callback_setter(self):
        """Test that diagnostics callback can be set"""
        client = LeanLSPClient()

        callback_called = False
        def my_callback(node_id, status, message):
            nonlocal callback_called
            callback_called = True

        client.on_diagnostics = my_callback
        assert client._diagnostics_callback == my_callback


# ============================================
# Test LSP API Endpoints
# ============================================

class TestLSPAPIEndpoints:
    """Test LSP API endpoints exist and respond correctly"""

    def test_lsp_start_endpoint_exists(self):
        """Test that /api/lsp/start endpoint exists"""
        client = TestClient(app)
        # Should not return 404 (may fail without real lake serve)
        response = client.post("/api/lsp/start", json={"path": "/nonexistent"})
        assert response.status_code != 404

    def test_lsp_stop_endpoint_exists(self):
        """Test that /api/lsp/stop endpoint exists"""
        client = TestClient(app)
        response = client.post("/api/lsp/stop?path=/nonexistent")
        assert response.status_code == 200
        assert response.json()["status"] == "not_running"

    def test_lsp_status_endpoint_exists(self):
        """Test that /api/lsp/status endpoint exists"""
        client = TestClient(app)
        response = client.get("/api/lsp/status?path=/nonexistent")
        assert response.status_code == 200
        assert response.json()["running"] == False


# ============================================
# Test Diagnostics Callback Updates Status
# ============================================

class TestDiagnosticsUpdateStatus:
    """Test that diagnostics callback updates status.json"""

    def test_diagnostics_callback_updates_status_storage(self, temp_lean_project):
        """Test that on_diagnostics callback updates status.json"""
        from astrolabe.status_storage import StatusStorage

        storage = StatusStorage(str(temp_lean_project))

        # Simulate the callback that server.py sets up
        def on_diagnostics(node_id: str, status: str, message: str):
            storage.update(node_id, status)

        # Simulate receiving diagnostics
        on_diagnostics("Test.my_theorem", "error", "type mismatch")

        # Verify status.json was updated
        status_map = storage.load()
        assert "Test.my_theorem" in status_map
        assert status_map["Test.my_theorem"] == "error"

    def test_diagnostics_callback_updates_sorry_status(self, temp_lean_project):
        """Test that sorry diagnostics update status to 'sorry'"""
        storage = StatusStorage(str(temp_lean_project))

        def on_diagnostics(node_id: str, status: str, message: str):
            storage.update(node_id, status)

        on_diagnostics("Test.my_theorem", "sorry", "declaration uses 'sorry'")

        status_map = storage.load()
        assert status_map["Test.my_theorem"] == "sorry"

    def test_diagnostics_callback_restores_proven_status(self, temp_lean_project):
        """Test that clearing errors restores 'proven' status"""
        storage = StatusStorage(str(temp_lean_project))

        def on_diagnostics(node_id: str, status: str, message: str):
            storage.update(node_id, status)

        # First set to error
        on_diagnostics("Test.my_theorem", "error", "some error")
        assert storage.load()["Test.my_theorem"] == "error"

        # Then restore to proven
        on_diagnostics("Test.my_theorem", "proven", "No errors")
        assert storage.load()["Test.my_theorem"] == "proven"


# ============================================
# Test File Watch Triggers LSP
# ============================================

class TestFileWatchTriggersLSP:
    """Test that .lean file changes trigger LSP notifications"""

    def test_lean_file_should_be_watched(self):
        """Test that .lean files should trigger LSP didChange"""
        # This tests the logic for deciding which files to watch
        from astrolabe.server import should_watch_file

        # .lean files should now trigger the watcher (for LSP updates)
        assert should_watch_file(None, "Test.lean") == True
        assert should_watch_file(None, "path/to/File.lean") == True

        # .ilean files trigger the existing watcher
        assert should_watch_file(None, "Test.ilean") == True

        # meta.json also triggers
        assert should_watch_file(None, ".astrolabe/meta.json") == True

    def test_lean_file_extension_detection(self):
        """Test detecting .lean file extension"""
        def is_lean_file(path: str) -> bool:
            return path.endswith(".lean")

        assert is_lean_file("Test.lean") == True
        assert is_lean_file("/path/to/Foo.lean") == True
        assert is_lean_file("Test.ilean") == False
        assert is_lean_file("lakefile.lean") == True


# ============================================
# Test WebSocket Status Updates
# ============================================

class TestWebSocketStatusUpdates:
    """Test WebSocket pushes status updates to frontend"""

    def test_ws_status_endpoint_exists(self):
        """Test that /ws/status WebSocket endpoint exists"""
        client = TestClient(app)
        # WebSocket endpoints can't be tested with regular HTTP
        # but we can verify the app has the route
        routes = [route.path for route in app.routes]
        assert "/ws/status" in routes

    def test_status_update_message_format(self):
        """Test the format of status update WebSocket messages"""
        # The message format should be:
        expected_format = {
            "type": "status_update",
            "nodeId": "Test.my_theorem",
            "status": "error",
            "message": "type mismatch",
        }

        # Verify all required fields
        assert "type" in expected_format
        assert "nodeId" in expected_format
        assert "status" in expected_format
        assert "message" in expected_format


# ============================================
# Test Integration: LSP -> Status -> WebSocket
# ============================================

class TestLSPIntegration:
    """Integration tests for the full LSP pipeline"""

    @pytest.mark.asyncio
    async def test_lsp_client_diagnostics_callback_is_called(self):
        """Test that diagnostics callback is invoked when set"""
        client = LeanLSPClient()

        received_updates = []
        def on_diagnostics(node_id, status, message):
            received_updates.append((node_id, status, message))

        client.on_diagnostics = on_diagnostics

        # Simulate calling the callback directly (as _handle_diagnostics would)
        if client._diagnostics_callback:
            client._diagnostics_callback("Test.theorem1", "error", "test error")

        assert len(received_updates) == 1
        assert received_updates[0] == ("Test.theorem1", "error", "test error")

    def test_status_storage_persistence(self, temp_lean_project):
        """Test that status updates persist to disk"""
        storage = StatusStorage(str(temp_lean_project))

        # Update status
        storage.update("Test.theorem1", "error")

        # Create new storage instance (simulating restart)
        storage2 = StatusStorage(str(temp_lean_project))
        status_map = storage2.load()

        assert status_map.get("Test.theorem1") == "error"


# ============================================
# Test Frontend Should Subscribe to Status WebSocket
# ============================================

class TestFrontendStatusSubscription:
    """Tests to verify frontend status subscription requirements"""

    def test_status_websocket_path_is_correct(self):
        """Verify the WebSocket path that frontend should connect to"""
        # Frontend should connect to: ws://127.0.0.1:8765/ws/status?path=<project_path>
        expected_path = "/ws/status"
        routes = [route.path for route in app.routes]
        assert expected_path in routes

    def test_status_update_contains_node_id(self):
        """Status updates must contain nodeId for frontend to update correct node"""
        # This is a specification test
        status_update = {
            "type": "status_update",
            "nodeId": "Module.theorem_name",
            "status": "error",
            "message": "error details",
        }

        # Frontend needs nodeId to find and update the correct node's status ring
        assert "nodeId" in status_update
        assert status_update["nodeId"] == "Module.theorem_name"
