"""
测试 Canvas 3D 位置存储

设计原则：
- canvas.json 保存 3D 位置 {x, y, z}
- meta.json 不保存位置信息
- 加载时直接从 canvas.json 读取 3D 位置渲染
"""

import pytest
import json
from pathlib import Path
from astrolabe.canvas import CanvasStore, CanvasData


class TestCanvas3DPositions:
    """测试 canvas.json 3D 位置存储"""

    def test_update_position_3d(self, tmp_path):
        """位置应该是 3D 的 {x, y, z}"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        canvas = store.update_position("node_1", 10.0, 20.0, 30.0)

        assert canvas.positions["node_1"] == {"x": 10.0, "y": 20.0, "z": 30.0}

    def test_update_position_3d_persisted(self, tmp_path):
        """3D 位置应该正确持久化到文件"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.update_position("node_1", 1.5, 2.5, 3.5)

        # 直接读取文件验证
        canvas_file = tmp_path / ".astrolabe" / "canvas.json"
        with open(canvas_file, "r") as f:
            data = json.load(f)

        assert data["positions"]["node_1"] == {"x": 1.5, "y": 2.5, "z": 3.5}

    def test_update_positions_batch_3d(self, tmp_path):
        """批量更新 3D 位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.add_node("node_2")
        store.add_node("node_3")

        positions = {
            "node_1": {"x": 1.0, "y": 2.0, "z": 3.0},
            "node_2": {"x": 4.0, "y": 5.0, "z": 6.0},
            "node_3": {"x": 7.0, "y": 8.0, "z": 9.0},
        }

        canvas = store.update_positions(positions)

        assert canvas.positions["node_1"] == {"x": 1.0, "y": 2.0, "z": 3.0}
        assert canvas.positions["node_2"] == {"x": 4.0, "y": 5.0, "z": 6.0}
        assert canvas.positions["node_3"] == {"x": 7.0, "y": 8.0, "z": 9.0}

    def test_load_3d_positions(self, tmp_path):
        """加载时应该正确读取 3D 位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.update_position("node_1", 100.0, 200.0, 300.0)

        # 新建 store 实例模拟重新加载
        new_store = CanvasStore(str(tmp_path))
        canvas = new_store.load()

        assert canvas.positions["node_1"] == {"x": 100.0, "y": 200.0, "z": 300.0}

    def test_position_has_z_field(self, tmp_path):
        """验证位置必须包含 z 字段"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        canvas = store.update_position("node_1", 1.0, 2.0, 3.0)

        pos = canvas.positions["node_1"]
        assert "x" in pos
        assert "y" in pos
        assert "z" in pos

    def test_remove_node_removes_3d_position(self, tmp_path):
        """移除节点时也应该移除对应的 3D 位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.update_position("node_1", 1.0, 2.0, 3.0)

        canvas = store.remove_node("node_1")

        assert "node_1" not in canvas.positions

    def test_clear_removes_all_3d_positions(self, tmp_path):
        """清空画布应该移除所有 3D 位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.add_node("node_2")
        store.update_position("node_1", 1.0, 2.0, 3.0)
        store.update_position("node_2", 4.0, 5.0, 6.0)

        store.clear()
        canvas = store.load()

        assert len(canvas.positions) == 0


class TestCanvasDataSerialization:
    """测试 CanvasData 3D 位置序列化"""

    def test_to_dict_with_3d_positions(self):
        """序列化应该包含 3D 位置"""
        canvas = CanvasData(
            visible_nodes=["node_1"],
            positions={"node_1": {"x": 1.0, "y": 2.0, "z": 3.0}},
        )

        data = canvas.to_dict()

        assert data["positions"]["node_1"] == {"x": 1.0, "y": 2.0, "z": 3.0}

    def test_from_dict_with_3d_positions(self):
        """反序列化应该正确读取 3D 位置"""
        data = {
            "visible_nodes": ["node_1"],
            "positions": {"node_1": {"x": 1.0, "y": 2.0, "z": 3.0}},
        }

        canvas = CanvasData.from_dict(data)

        assert canvas.positions["node_1"] == {"x": 1.0, "y": 2.0, "z": 3.0}

    def test_backward_compatibility_2d_to_3d(self):
        """向后兼容：读取旧的 2D 位置时 z 默认为 0"""
        data = {
            "visible_nodes": ["node_1"],
            "positions": {"node_1": {"x": 1.0, "y": 2.0}},  # 旧格式，无 z
        }

        canvas = CanvasData.from_dict(data)

        # z 应该默认为 0
        pos = canvas.positions["node_1"]
        assert pos.get("z", 0) == 0


class TestCanvas3DWorkflow:
    """完整 3D 工作流程测试"""

    def test_full_3d_workflow(self, tmp_path):
        """完整的 3D 位置工作流程"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 1. 添加节点到画布
        store.add_node("theorem_1")
        store.add_node("lemma_1")

        # 2. 设置 3D 位置（模拟用户拖拽）
        store.update_position("theorem_1", 5.0, 10.0, 15.0)
        store.update_position("lemma_1", -5.0, 0.0, 5.0)

        # 3. 保存后重新加载
        new_store = CanvasStore(str(tmp_path))
        canvas = new_store.load()

        # 4. 验证位置被正确保存和加载
        assert "theorem_1" in canvas.visible_nodes
        assert "lemma_1" in canvas.visible_nodes
        assert canvas.positions["theorem_1"] == {"x": 5.0, "y": 10.0, "z": 15.0}
        assert canvas.positions["lemma_1"] == {"x": -5.0, "y": 0.0, "z": 5.0}

    def test_add_node_without_position(self, tmp_path):
        """添加节点时不需要立即设置位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        canvas = store.add_node("node_1")

        # 节点在可见列表中，但没有位置
        assert "node_1" in canvas.visible_nodes
        assert "node_1" not in canvas.positions

    def test_position_update_after_add(self, tmp_path):
        """先添加节点，后设置位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加节点（无位置）
        store.add_node("node_1")

        # 后续设置位置（物理模拟稳定后）
        canvas = store.update_position("node_1", 1.0, 2.0, 3.0)

        assert canvas.positions["node_1"] == {"x": 1.0, "y": 2.0, "z": 3.0}


class TestEmptyCanvas:
    """空画布测试"""

    def test_empty_canvas_has_no_positions(self, tmp_path):
        """空画布没有位置数据"""
        store = CanvasStore(str(tmp_path))
        canvas = store.load()

        assert len(canvas.visible_nodes) == 0
        assert len(canvas.positions) == 0

    def test_new_project_starts_empty(self, tmp_path):
        """新项目从空画布开始"""
        store = CanvasStore(str(tmp_path))

        # 不存在 canvas.json
        canvas_file = tmp_path / ".astrolabe" / "canvas.json"
        assert not canvas_file.exists()

        # load 返回空画布
        canvas = store.load()
        assert len(canvas.visible_nodes) == 0
        assert len(canvas.positions) == 0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
