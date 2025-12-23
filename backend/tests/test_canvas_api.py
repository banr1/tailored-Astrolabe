"""
测试 Canvas API 端点的 3D 位置功能

确保：
- POST /api/canvas/positions 接收和保存 3D 坐标 {x, y, z}
- GET /api/canvas 返回 3D 位置
- 位置更新不影响其他节点
"""

import pytest
from fastapi.testclient import TestClient
from astrolabe.server import app
from astrolabe.canvas import CanvasStore


@pytest.fixture
def client():
    """创建测试客户端"""
    return TestClient(app)


@pytest.fixture
def project_with_canvas(tmp_path):
    """创建一个有 canvas 数据的测试项目"""
    # 创建 .astrolabe 目录
    astrolabe_dir = tmp_path / ".astrolabe"
    astrolabe_dir.mkdir()

    # 初始化 canvas 并添加一些节点
    store = CanvasStore(str(tmp_path))
    store.add_node("node_1")
    store.add_node("node_2")
    store.add_node("node_3")

    return str(tmp_path)


class TestCanvasPositionsAPI:
    """测试 POST /api/canvas/positions 端点"""

    def test_save_3d_positions(self, client, project_with_canvas):
        """
        POST /api/canvas/positions 应该接收并保存 3D 坐标

        请求格式：
        {
            "path": "/project/path",
            "positions": {
                "node_1": {"x": 10.0, "y": 20.0, "z": 30.0}
            }
        }
        """
        response = client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {
                    "node_1": {"x": 10.0, "y": 20.0, "z": 30.0},
                    "node_2": {"x": 40.0, "y": 50.0, "z": 60.0},
                },
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["updated"] == 2

        # 验证保存的位置包含 z 坐标
        assert "positions" in data
        assert data["positions"]["node_1"] == {"x": 10.0, "y": 20.0, "z": 30.0}
        assert data["positions"]["node_2"] == {"x": 40.0, "y": 50.0, "z": 60.0}

    def test_save_positions_returns_all_positions(self, client, project_with_canvas):
        """
        保存部分节点位置后，响应应返回所有节点的位置
        """
        # 先保存 node_1 的位置
        client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {"node_1": {"x": 1.0, "y": 2.0, "z": 3.0}},
            },
        )

        # 再保存 node_2 的位置
        response = client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {"node_2": {"x": 4.0, "y": 5.0, "z": 6.0}},
            },
        )

        data = response.json()

        # 响应应包含所有已保存的位置
        assert "node_1" in data["positions"]
        assert "node_2" in data["positions"]
        assert data["positions"]["node_1"] == {"x": 1.0, "y": 2.0, "z": 3.0}
        assert data["positions"]["node_2"] == {"x": 4.0, "y": 5.0, "z": 6.0}

    def test_partial_position_update_preserves_others(self, client, project_with_canvas):
        """
        更新部分节点位置不应影响其他节点的位置
        """
        # 先保存所有节点位置
        client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {
                    "node_1": {"x": 100.0, "y": 200.0, "z": 300.0},
                    "node_2": {"x": 400.0, "y": 500.0, "z": 600.0},
                },
            },
        )

        # 只更新 node_1
        response = client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {"node_1": {"x": 999.0, "y": 888.0, "z": 777.0}},
            },
        )

        data = response.json()

        # node_1 应该更新
        assert data["positions"]["node_1"] == {"x": 999.0, "y": 888.0, "z": 777.0}
        # node_2 应该保持不变
        assert data["positions"]["node_2"] == {"x": 400.0, "y": 500.0, "z": 600.0}

    def test_save_position_with_negative_coordinates(self, client, project_with_canvas):
        """
        应该正确处理负坐标值
        """
        response = client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {
                    "node_1": {"x": -10.5, "y": -20.5, "z": -30.5},
                },
            },
        )

        data = response.json()
        assert data["positions"]["node_1"] == {"x": -10.5, "y": -20.5, "z": -30.5}

    def test_save_position_with_zero_z(self, client, project_with_canvas):
        """
        z=0 的情况应该正确保存（不应被忽略）
        """
        response = client.post(
            "/api/canvas/positions",
            json={
                "path": project_with_canvas,
                "positions": {
                    "node_1": {"x": 10.0, "y": 20.0, "z": 0.0},
                },
            },
        )

        data = response.json()
        pos = data["positions"]["node_1"]
        assert pos["z"] == 0.0


class TestCanvasLoadAPI:
    """测试 GET /api/canvas 返回 3D 位置"""

    def test_load_returns_3d_positions(self, client, project_with_canvas):
        """
        GET /api/canvas 应该返回 3D 位置格式 {x, y, z}
        """
        # 先保存一些 3D 位置
        store = CanvasStore(project_with_canvas)
        store.update_position("node_1", 10.0, 20.0, 30.0)
        store.update_position("node_2", 40.0, 50.0, 60.0)

        # 加载 canvas
        response = client.get(
            f"/api/canvas?path={project_with_canvas}"
        )

        assert response.status_code == 200
        data = response.json()

        # 验证位置是 3D 格式
        assert "positions" in data
        assert data["positions"]["node_1"] == {"x": 10.0, "y": 20.0, "z": 30.0}
        assert data["positions"]["node_2"] == {"x": 40.0, "y": 50.0, "z": 60.0}

    def test_load_empty_canvas_returns_empty_positions(self, client, tmp_path):
        """
        空画布应该返回空的 positions 对象
        """
        # 创建空的 .astrolabe 目录
        (tmp_path / ".astrolabe").mkdir()

        response = client.get(
            f"/api/canvas?path={str(tmp_path)}"
        )

        assert response.status_code == 200
        data = response.json()

        assert data["visible_nodes"] == []
        assert data["positions"] == {}

    def test_load_canvas_includes_all_fields(self, client, project_with_canvas):
        """
        GET /api/canvas 响应应包含所有必要字段
        """
        response = client.get(
            f"/api/canvas?path={project_with_canvas}"
        )

        data = response.json()

        # 必要字段
        assert "visible_nodes" in data
        assert "positions" in data
        assert isinstance(data["visible_nodes"], list)
        assert isinstance(data["positions"], dict)


class TestCanvasAddNodeAPI:
    """测试 POST /api/canvas/add 返回的位置格式"""

    def test_add_node_returns_positions_field(self, client, project_with_canvas):
        """
        添加节点后响应应包含 positions 字段
        """
        # 先设置一些位置
        store = CanvasStore(project_with_canvas)
        store.update_position("node_1", 1.0, 2.0, 3.0)

        # 添加新节点
        response = client.post(
            "/api/canvas/add",
            json={
                "path": project_with_canvas,
                "node_id": "new_node",
            },
        )

        assert response.status_code == 200
        data = response.json()

        # 响应应包含 positions
        assert "positions" in data
        # 现有位置应保持
        assert data["positions"]["node_1"] == {"x": 1.0, "y": 2.0, "z": 3.0}


class TestCanvasRemoveNodeAPI:
    """测试 POST /api/canvas/remove 的位置清理"""

    def test_remove_node_removes_its_position(self, client, project_with_canvas):
        """
        移除节点时应同时移除其位置
        """
        # 先设置位置
        store = CanvasStore(project_with_canvas)
        store.update_position("node_1", 1.0, 2.0, 3.0)
        store.update_position("node_2", 4.0, 5.0, 6.0)

        # 移除 node_1
        response = client.post(
            "/api/canvas/remove",
            json={
                "path": project_with_canvas,
                "node_id": "node_1",
            },
        )

        data = response.json()

        # node_1 的位置应该被移除
        assert "node_1" not in data["positions"]
        # node_2 的位置应该保持
        assert data["positions"]["node_2"] == {"x": 4.0, "y": 5.0, "z": 6.0}


class TestViewportSelectedEdge:
    """测试 viewport 的 selected_edge_id 持久化"""

    def test_save_selected_edge_id(self, client, project_with_canvas):
        """
        PATCH /api/canvas/viewport 应该能保存 selected_edge_id
        """
        response = client.patch(
            "/api/canvas/viewport",
            json={
                "path": project_with_canvas,
                "selected_edge_id": "node_1->node_2",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ok"
        assert data["viewport"]["selected_edge_id"] == "node_1->node_2"

    def test_load_selected_edge_id(self, client, project_with_canvas):
        """
        GET /api/canvas/viewport 应该返回已保存的 selected_edge_id
        """
        # 先保存
        client.patch(
            "/api/canvas/viewport",
            json={
                "path": project_with_canvas,
                "selected_edge_id": "node_2->node_3",
            },
        )

        # 再加载
        response = client.get(
            f"/api/canvas/viewport?path={project_with_canvas}"
        )

        assert response.status_code == 200
        data = response.json()
        assert data["selected_edge_id"] == "node_2->node_3"

    def test_clear_selected_edge_id(self, client, project_with_canvas):
        """
        selected_edge_id 设为空字符串时应该清除
        """
        # 先保存一个值
        client.patch(
            "/api/canvas/viewport",
            json={
                "path": project_with_canvas,
                "selected_edge_id": "node_1->node_2",
            },
        )

        # 设为空字符串清除
        response = client.patch(
            "/api/canvas/viewport",
            json={
                "path": project_with_canvas,
                "selected_edge_id": "",
            },
        )

        assert response.status_code == 200
        data = response.json()
        # selected_edge_id 应该不存在（空字符串不输出）
        assert data["viewport"].get("selected_edge_id") is None

    def test_save_both_selected_node_and_edge(self, client, project_with_canvas):
        """
        应该能同时保存 selected_node_id 和 selected_edge_id
        """
        response = client.patch(
            "/api/canvas/viewport",
            json={
                "path": project_with_canvas,
                "selected_node_id": "node_1",
                "selected_edge_id": "node_1->node_2",
            },
        )

        assert response.status_code == 200
        data = response.json()
        assert data["viewport"]["selected_node_id"] == "node_1"
        assert data["viewport"]["selected_edge_id"] == "node_1->node_2"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
