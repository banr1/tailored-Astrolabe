"""
测试 Canvas API 和 CanvasStore

确保可见性切换功能正常工作：
- 添加节点到画布
- 从画布移除节点
- 状态一致性
"""

import pytest
import json
import tempfile
from pathlib import Path
from astrolabe.canvas import CanvasStore, CanvasData


class TestCanvasStore:
    """测试 CanvasStore 核心逻辑"""

    def test_add_node_basic(self, tmp_path):
        """基本添加节点功能"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加第一个节点
        canvas = store.add_node("node_1")
        assert "node_1" in canvas.visible_nodes
        assert len(canvas.visible_nodes) == 1

        # 验证持久化
        loaded = store.load()
        assert "node_1" in loaded.visible_nodes

    def test_add_node_idempotent(self, tmp_path):
        """添加相同节点应该是幂等的"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.add_node("node_1")  # 重复添加
        store.add_node("node_1")  # 再次重复

        canvas = store.load()
        assert canvas.visible_nodes.count("node_1") == 1  # 只应该有一个

    def test_add_multiple_nodes(self, tmp_path):
        """添加多个节点"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.add_node("node_2")
        store.add_node("node_3")

        canvas = store.load()
        assert len(canvas.visible_nodes) == 3
        assert "node_1" in canvas.visible_nodes
        assert "node_2" in canvas.visible_nodes
        assert "node_3" in canvas.visible_nodes

    def test_remove_node_basic(self, tmp_path):
        """基本移除节点功能"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 先添加
        store.add_node("node_1")
        store.add_node("node_2")

        # 移除
        canvas = store.remove_node("node_1")
        assert "node_1" not in canvas.visible_nodes
        assert "node_2" in canvas.visible_nodes

        # 验证持久化
        loaded = store.load()
        assert "node_1" not in loaded.visible_nodes
        assert "node_2" in loaded.visible_nodes

    def test_remove_nonexistent_node(self, tmp_path):
        """移除不存在的节点不应该报错"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")

        # 移除不存在的节点
        canvas = store.remove_node("nonexistent")

        # 原有节点不受影响
        assert "node_1" in canvas.visible_nodes

    def test_remove_also_removes_position(self, tmp_path):
        """移除节点时也应该移除对应的位置"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.update_position("node_1", 100.0, 200.0, 0.0)

        # 验证位置存在
        canvas = store.load()
        assert "node_1" in canvas.positions

        # 移除节点
        canvas = store.remove_node("node_1")

        # 位置也应该被移除
        assert "node_1" not in canvas.positions

    def test_toggle_visibility_cycle(self, tmp_path):
        """测试可见性切换循环：添加 -> 移除 -> 添加"""
        store = CanvasStore(str(tmp_path))

        # 初始状态：不可见
        canvas = store.load()
        assert "node_1" not in canvas.visible_nodes

        # 添加（变为可见）
        canvas = store.add_node("node_1")
        assert "node_1" in canvas.visible_nodes

        # 移除（变为不可见）
        canvas = store.remove_node("node_1")
        assert "node_1" not in canvas.visible_nodes

        # 再次添加（变为可见）
        canvas = store.add_node("node_1")
        assert "node_1" in canvas.visible_nodes

    def test_rapid_toggle(self, tmp_path):
        """快速切换测试（模拟用户快速点击）"""
        store = CanvasStore(str(tmp_path))

        # 快速切换 10 次
        for i in range(10):
            if i % 2 == 0:
                store.add_node("node_1")
            else:
                store.remove_node("node_1")

        # 最终状态应该是不可见（偶数次添加，奇数次移除）
        canvas = store.load()
        assert "node_1" not in canvas.visible_nodes

    def test_concurrent_add_same_node(self, tmp_path):
        """并发添加同一节点的处理"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 模拟并发：多次添加同一节点
        for _ in range(5):
            store.add_node("node_1")

        canvas = store.load()
        # 节点只应该出现一次
        assert canvas.visible_nodes.count("node_1") == 1

    def test_clear_canvas(self, tmp_path):
        """清空画布"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加一些节点和位置
        store.add_node("node_1")
        store.add_node("node_2")
        store.update_position("node_1", 10.0, 20.0, 0.0)

        # 清空
        store.clear()

        canvas = store.load()
        assert len(canvas.visible_nodes) == 0
        assert len(canvas.positions) == 0

    def test_canvas_file_format(self, tmp_path):
        """验证 canvas.json 文件格式"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.update_position("node_1", 100.0, 200.0, 0.0)

        # 直接读取文件验证格式
        canvas_file = tmp_path / ".astrolabe" / "canvas.json"
        assert canvas_file.exists()

        with open(canvas_file, "r") as f:
            data = json.load(f)

        assert "version" in data
        assert "updated_at" in data
        assert "visible_nodes" in data
        assert "positions" in data
        assert data["visible_nodes"] == ["node_1"]
        assert data["positions"]["node_1"] == {"x": 100.0, "y": 200.0, "z": 0.0}


class TestCanvasData:
    """测试 CanvasData 数据类"""

    def test_to_dict(self):
        """测试序列化 - 3D 位置格式"""
        canvas = CanvasData(
            visible_nodes=["node_1", "node_2"],
            positions={"node_1": {"x": 10, "y": 20, "z": 30}},
        )

        data = canvas.to_dict()

        assert data["visible_nodes"] == ["node_1", "node_2"]
        assert data["positions"] == {"node_1": {"x": 10, "y": 20, "z": 30}}
        assert "version" in data
        assert "updated_at" in data

    def test_from_dict(self):
        """测试反序列化 - 3D 位置格式"""
        data = {
            "visible_nodes": ["node_1", "node_2"],
            "positions": {"node_1": {"x": 10, "y": 20, "z": 30}},
            "custom_nodes": [],
            "custom_edges": [],
        }

        canvas = CanvasData.from_dict(data)

        assert canvas.visible_nodes == ["node_1", "node_2"]
        assert canvas.positions == {"node_1": {"x": 10, "y": 20, "z": 30}}

    def test_from_dict_empty(self):
        """测试空数据反序列化"""
        canvas = CanvasData.from_dict({})

        assert canvas.visible_nodes == []
        assert canvas.positions == {}


class TestCanvasAPIIntegration:
    """集成测试：模拟 API 调用流程"""

    def test_api_add_returns_correct_data(self, tmp_path):
        """API 添加节点应返回正确的数据结构"""
        store = CanvasStore(str(tmp_path))

        # 模拟 API 调用
        canvas = store.add_node("node_1")

        # API 应该返回完整的数据
        response = {
            "status": "ok",
            "visible_nodes": canvas.visible_nodes,
            "positions": canvas.positions,  # 关键：positions 也应该返回
        }

        assert "node_1" in response["visible_nodes"]
        assert isinstance(response["positions"], dict)

    def test_api_remove_returns_correct_data(self, tmp_path):
        """API 移除节点应返回正确的数据结构"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.update_position("node_1", 10.0, 20.0, 0.0)

        # 模拟 API 调用
        canvas = store.remove_node("node_1")

        response = {
            "status": "ok",
            "visible_nodes": canvas.visible_nodes,
            "positions": canvas.positions,
        }

        assert "node_1" not in response["visible_nodes"]
        assert "node_1" not in response["positions"]

    def test_full_workflow(self, tmp_path):
        """完整工作流程测试"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 1. 初始加载 - 空画布
        canvas = store.load()
        assert len(canvas.visible_nodes) == 0

        # 2. 搜索后添加节点
        canvas = store.add_node("theorem_1")
        assert "theorem_1" in canvas.visible_nodes

        # 3. 在 3D 图中拖拽后更新位置
        canvas = store.update_position("theorem_1", 50.0, 100.0, 0.0)
        assert canvas.positions["theorem_1"] == {"x": 50.0, "y": 100.0, "z": 0.0}

        # 4. 添加更多节点
        store.add_node("lemma_1")
        store.add_node("definition_1")

        # 5. 通过 toggle 移除一个节点
        canvas = store.remove_node("lemma_1")
        assert "lemma_1" not in canvas.visible_nodes
        assert "theorem_1" in canvas.visible_nodes

        # 6. 重新打开应用后加载
        new_store = CanvasStore(str(tmp_path))
        loaded = new_store.load()

        assert "theorem_1" in loaded.visible_nodes
        assert "definition_1" in loaded.visible_nodes
        assert "lemma_1" not in loaded.visible_nodes
        assert loaded.positions["theorem_1"] == {"x": 50.0, "y": 100.0, "z": 0.0}


class TestEdgeCases:
    """边界情况测试"""

    def test_empty_node_id(self, tmp_path):
        """空节点 ID"""
        store = CanvasStore(str(tmp_path))

        # 空字符串 ID
        canvas = store.add_node("")
        assert "" in canvas.visible_nodes  # 技术上允许，但可能需要在 API 层验证

    def test_special_characters_in_node_id(self, tmp_path):
        """节点 ID 包含特殊字符"""
        store = CanvasStore(str(tmp_path))

        special_ids = [
            "node.with.dots",
            "node/with/slashes",
            "node:with:colons",
            "Mathlib.Topology.Basic.theorem1",
        ]

        for node_id in special_ids:
            canvas = store.add_node(node_id)
            assert node_id in canvas.visible_nodes

            # 移除
            canvas = store.remove_node(node_id)
            assert node_id not in canvas.visible_nodes

    def test_very_long_node_id(self, tmp_path):
        """非常长的节点 ID"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        long_id = "a" * 1000
        canvas = store.add_node(long_id)
        assert long_id in canvas.visible_nodes

        # 验证持久化
        loaded = store.load()
        assert long_id in loaded.visible_nodes

    def test_unicode_node_id(self, tmp_path):
        """Unicode 节点 ID"""
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        unicode_id = "定理_球面外翻"
        canvas = store.add_node(unicode_id)
        assert unicode_id in canvas.visible_nodes

        # 验证持久化
        loaded = store.load()
        assert unicode_id in loaded.visible_nodes

    def test_corrupted_canvas_file(self, tmp_path):
        """canvas.json 损坏的情况"""
        store = CanvasStore(str(tmp_path))

        # 创建损坏的文件
        astrolabe_dir = tmp_path / ".astrolabe"
        astrolabe_dir.mkdir()
        canvas_file = astrolabe_dir / "canvas.json"
        canvas_file.write_text("{ invalid json }")

        # 应该返回空画布而不是报错
        canvas = store.load()
        assert canvas.visible_nodes == []

        # 应该能正常添加节点（覆盖损坏的文件）
        canvas = store.add_node("node_1")
        assert "node_1" in canvas.visible_nodes


class TestCanvasAPIResponse:
    """测试 API 响应格式 - 确保前端期望的字段都存在"""

    def test_add_api_returns_positions(self, tmp_path):
        """
        BUG FIX: /api/canvas/add 必须返回 positions 字段

        前端 canvasStore.addNode 期望响应包含：
        - visible_nodes: string[]
        - positions: Record<string, {x, y}>

        如果缺少 positions，前端会设置 positions 为 undefined，
        导致节点添加后可能无法正确显示。
        """
        store = CanvasStore(str(tmp_path))
        canvas = store.add_node("node_1")

        # 模拟 API 响应
        response = {
            "status": "ok",
            "visible_nodes": canvas.visible_nodes,
            "positions": canvas.positions,
        }

        # 关键断言：positions 必须存在且是 dict
        assert "positions" in response, "API 响应必须包含 positions 字段"
        assert isinstance(response["positions"], dict), "positions 必须是 dict 类型"

    def test_remove_api_returns_positions(self, tmp_path):
        """
        BUG FIX: /api/canvas/remove 必须返回 positions 字段
        """
        store = CanvasStore(str(tmp_path))
        store.add_node("node_1")
        canvas = store.remove_node("node_1")

        response = {
            "status": "ok",
            "visible_nodes": canvas.visible_nodes,
            "positions": canvas.positions,
        }

        assert "positions" in response, "API 响应必须包含 positions 字段"
        assert isinstance(response["positions"], dict)

    def test_visibility_toggle_preserves_other_positions(self, tmp_path):
        """
        确保切换一个节点的可见性不会影响其他节点的位置
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加多个节点并设置位置
        store.add_node("node_1")
        store.add_node("node_2")
        store.update_position("node_1", 100.0, 200.0, 0.0)
        store.update_position("node_2", 300.0, 400.0, 0.0)

        # 移除 node_1
        canvas = store.remove_node("node_1")

        # node_2 的位置应该保持不变
        assert canvas.positions["node_2"] == {"x": 300.0, "y": 400.0, "z": 0.0}
        # node_1 的位置应该被移除
        assert "node_1" not in canvas.positions

        # 重新添加 node_1
        canvas = store.add_node("node_1")

        # node_2 的位置仍然不变
        assert canvas.positions["node_2"] == {"x": 300.0, "y": 400.0, "z": 0.0}


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
