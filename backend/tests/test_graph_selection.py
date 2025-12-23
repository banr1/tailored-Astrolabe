"""
测试图节点选择相关的场景

模拟 2D/3D 图中的节点选择行为：
- 节点选择不应该影响画布状态
- 快速切换选择不应该导致数据丢失
- 选择状态与画布可见性应该独立
"""

import pytest
from astrolabe.canvas import CanvasStore, CanvasData


class TestNodeSelectionScenarios:
    """测试节点选择场景 - 模拟前端 3D 图的行为"""

    def test_selection_does_not_modify_canvas(self, tmp_path):
        """
        节点选择不应该修改画布状态

        前端行为：点击节点只更新 selectedNodeId，
        不应该触发 canvas API 调用
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加一些节点
        store.add_node("theorem_1")
        store.add_node("lemma_1")
        store.add_node("definition_1")

        initial_canvas = store.load()
        initial_count = len(initial_canvas.visible_nodes)

        # 模拟选择操作 - 只是读取，不修改
        # 前端的 selectedNodeId 是纯前端状态
        for _ in range(10):
            # 模拟快速切换选择
            canvas = store.load()
            assert len(canvas.visible_nodes) == initial_count

        # 验证画布状态未变
        final_canvas = store.load()
        assert final_canvas.visible_nodes == initial_canvas.visible_nodes

    def test_selection_and_visibility_independent(self, tmp_path):
        """
        选择状态和可见性应该是独立的

        用户可以：
        - 选中一个可见节点
        - 取消选中但保持可见
        - 移除节点（同时清除选择）
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加节点
        store.add_node("node_1")
        store.add_node("node_2")

        # 选中 node_1 - 前端状态
        selected_node_id = "node_1"

        # 验证 node_1 在画布上
        canvas = store.load()
        assert selected_node_id in canvas.visible_nodes

        # 移除 node_1 - 这会影响画布，前端应该清除选择
        canvas = store.remove_node("node_1")
        assert "node_1" not in canvas.visible_nodes

        # 前端应该检测到并清除 selectedNodeId
        # 这是前端逻辑：if selectedNode?.id === removedNodeId: setSelectedNode(null)

    def test_rapid_add_remove_does_not_lose_nodes(self, tmp_path):
        """
        快速添加/移除操作不应该丢失节点

        模拟用户快速点击添加/移除按钮的场景
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 快速添加多个节点
        nodes_to_add = [f"node_{i}" for i in range(20)]
        for node_id in nodes_to_add:
            store.add_node(node_id)

        canvas = store.load()
        assert len(canvas.visible_nodes) == 20

        # 快速移除一半
        for i in range(10):
            store.remove_node(f"node_{i}")

        canvas = store.load()
        assert len(canvas.visible_nodes) == 10

        # 验证正确的节点被保留
        for i in range(10, 20):
            assert f"node_{i}" in canvas.visible_nodes

    def test_position_preserved_during_selection_changes(self, tmp_path):
        """
        选择变化时位置应该保持不变

        3D 图的力导向布局会持续更新位置，
        但选择操作不应该重置位置
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加节点
        store.add_node("node_1")
        store.add_node("node_2")

        # 设置位置（模拟力导向布局稳定后的 3D 位置）
        store.update_position("node_1", 100.0, 150.0, 0.0)
        store.update_position("node_2", 200.0, 250.0, 0.0)

        # 多次加载（模拟选择变化导致的重新渲染）
        for _ in range(5):
            canvas = store.load()
            assert canvas.positions["node_1"] == {"x": 100.0, "y": 150.0, "z": 0.0}
            assert canvas.positions["node_2"] == {"x": 200.0, "y": 250.0, "z": 0.0}

    def test_empty_selection_does_not_clear_canvas(self, tmp_path):
        """
        清空选择（点击空白处）不应该清空画布
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加节点
        store.add_node("node_1")
        store.add_node("node_2")

        # 模拟点击空白处 - 前端 onNodeClick(null)
        # 这只是清空 selectedNode，不影响画布

        canvas = store.load()
        assert len(canvas.visible_nodes) == 2


class TestGraphDataStability:
    """测试图数据的稳定性 - 防止不必要的重新渲染"""

    def test_load_returns_consistent_data(self, tmp_path):
        """
        连续加载应该返回一致的数据

        这对于前端的 useMemo 稳定性很重要
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        store.add_node("node_1")
        store.add_node("node_2")
        store.update_position("node_1", 50.0, 60.0, 0.0)

        # 连续加载多次
        results = [store.load() for _ in range(5)]

        # 所有结果应该一致
        for result in results:
            assert result.visible_nodes == results[0].visible_nodes
            assert result.positions == results[0].positions

    def test_node_order_preserved(self, tmp_path):
        """
        节点顺序应该保持一致

        这影响前端的 key 稳定性计算
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 按顺序添加
        store.add_node("a_node")
        store.add_node("b_node")
        store.add_node("c_node")

        canvas = store.load()

        # 重新加载后顺序应该一致
        canvas2 = store.load()
        assert canvas.visible_nodes == canvas2.visible_nodes


class TestEdgeCasesForGraph:
    """图渲染相关的边界情况"""

    def test_self_referencing_node(self, tmp_path):
        """
        自引用节点（边的 source 和 target 相同）

        这在 Lean 中可能出现（递归定理）
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 添加可能有自引用的节点
        store.add_node("recursive_theorem")

        canvas = store.load()
        assert "recursive_theorem" in canvas.visible_nodes

    def test_very_long_node_names(self, tmp_path):
        """
        超长节点名称

        Lean 的完全限定名可能很长
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        long_name = "Mathlib.Topology.MetricSpace.Basic.isOpen_ball_of_continuous"
        store.add_node(long_name)

        canvas = store.load()
        assert long_name in canvas.visible_nodes

    def test_special_characters_in_names(self, tmp_path):
        """
        节点名包含特殊字符

        Lean 支持 Unicode 标识符
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        special_names = [
            "theorem_α",
            "lemma_∀x",
            "def_→_arrow",
            "prop_∃_exists",
        ]

        for name in special_names:
            store.add_node(name)

        canvas = store.load()
        for name in special_names:
            assert name in canvas.visible_nodes


class TestConcurrentAccess:
    """并发访问测试 - 模拟前端快速操作"""

    def test_rapid_toggle_same_node(self, tmp_path):
        """
        快速切换同一节点的可见性

        模拟用户快速双击的场景
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 快速添加/移除同一节点
        for i in range(20):
            if i % 2 == 0:
                store.add_node("toggle_node")
            else:
                store.remove_node("toggle_node")

        # 最终状态：偶数次添加，奇数次移除
        # 0: add, 1: remove, ..., 18: add, 19: remove
        # 最终应该不在列表中
        canvas = store.load()
        assert "toggle_node" not in canvas.visible_nodes

    def test_multiple_nodes_interleaved_operations(self, tmp_path):
        """
        多个节点交错操作
        """
        (tmp_path / ".astrolabe").mkdir()
        store = CanvasStore(str(tmp_path))

        # 交错添加和移除
        store.add_node("node_1")
        store.add_node("node_2")
        store.remove_node("node_1")
        store.add_node("node_3")
        store.add_node("node_1")  # 重新添加
        store.remove_node("node_2")

        canvas = store.load()
        assert "node_1" in canvas.visible_nodes
        assert "node_2" not in canvas.visible_nodes
        assert "node_3" in canvas.visible_nodes


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
