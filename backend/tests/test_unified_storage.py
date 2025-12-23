"""
Unified Storage Tests

测试统一的 Node/Edge 存储系统：
- graph.json: 只读，Lean 解析生成
- meta.json: 可读写，用户数据
- UnifiedStorage 合并两者提供统一视图
"""

import pytest
import json
import tempfile
import shutil
from pathlib import Path

from astrolabe.unified_storage import UnifiedStorage


# ============================================
# Mock 数据
# ============================================

MOCK_GRAPH_DATA = {
    "version": "1.0",
    "ilean_hash": "test_hash",
    "nodes": [
        {
            "id": "Mathlib.Algebra.Field.Basic.div_add_div",
            "name": "div_add_div",
            "kind": "theorem",
            "file_path": "Mathlib/Algebra/Field/Basic.lean",
            "line_number": 123,
            "content": "theorem div_add_div...",
            "status": "proven",
            "references": ["Mathlib.Algebra.Ring.add_comm"],
            "depends_on_count": 1,
            "used_by_count": 5,
            "depth": 3
        },
        {
            "id": "Mathlib.Algebra.Ring.add_comm",
            "name": "add_comm",
            "kind": "theorem",
            "file_path": "Mathlib/Algebra/Ring/Basic.lean",
            "line_number": 45,
            "content": "theorem add_comm...",
            "status": "proven",
            "references": [],
            "depends_on_count": 0,
            "used_by_count": 10,
            "depth": 1
        }
    ],
    "edges": [
        {
            "source": "Mathlib.Algebra.Field.Basic.div_add_div",
            "target": "Mathlib.Algebra.Ring.add_comm"
        }
    ]
}


# ============================================
# Fixtures
# ============================================

@pytest.fixture
def temp_dir():
    """创建临时目录"""
    temp = tempfile.mkdtemp()
    astrolabe_dir = Path(temp) / ".astrolabe"
    astrolabe_dir.mkdir()
    yield temp
    shutil.rmtree(temp)


@pytest.fixture
def meta_path(temp_dir):
    """返回 meta.json 路径"""
    return Path(temp_dir) / ".astrolabe" / "meta.json"


@pytest.fixture
def storage(meta_path):
    """创建带有 mock graph 数据的 UnifiedStorage"""
    return UnifiedStorage(graph_data=MOCK_GRAPH_DATA, meta_path=meta_path)


@pytest.fixture
def storage_with_user_data(meta_path):
    """创建带有 mock graph 数据和预设 user 数据的 UnifiedStorage"""
    # 预设一些 user 数据
    initial_meta = {
        "nodes": {
            "user-1234567890": {
                "name": "Existing User Node",
                "kind": "custom",
                "references": [],
                "notes": "existing"
            }
        },
        "edges": {},
        "macros": {}
    }
    with open(meta_path, "w") as f:
        json.dump(initial_meta, f)

    return UnifiedStorage(graph_data=MOCK_GRAPH_DATA, meta_path=meta_path)


# ============================================
# 1. Node 操作测试
# ============================================

class TestNodeOperations:
    """Node 操作测试"""

    def test_add_user_node_creates_entry_in_meta(self, storage, meta_path):
        """添加 User 节点，检查 meta.json 中有这个节点"""
        node_id = "user-my-theorem"

        result = storage.add_user_node(
            node_id=node_id,
            name="My Future Theorem",
            kind="custom",
            notes="This is a planned theorem",
        )

        # 检查返回值
        assert result["id"] == node_id
        assert result["name"] == "My Future Theorem"
        assert result["kind"] == "custom"
        assert result["notes"] == "This is a planned theorem"

        # 检查 meta.json 文件
        with open(meta_path, "r") as f:
            data = json.load(f)

        assert node_id in data["nodes"]
        assert data["nodes"][node_id]["name"] == "My Future Theorem"
        assert data["nodes"][node_id]["kind"] == "custom"
        assert data["nodes"][node_id]["notes"] == "This is a planned theorem"

    def test_add_user_node_requires_name_and_kind(self, storage):
        """添加 User 节点必须有 name 和 kind"""
        with pytest.raises(ValueError, match="name"):
            storage.add_user_node(node_id="user-test", name="", kind="custom")

        with pytest.raises(ValueError, match="kind"):
            storage.add_user_node(node_id="user-test", name="Test", kind="")

    def test_add_user_node_with_references(self, storage, meta_path):
        """添加 User 节点可以带 references"""
        node_id = "user-with-refs"
        refs = ["Mathlib.Algebra.Field.Basic.div_add_div"]

        storage.add_user_node(
            node_id=node_id,
            name="Node With Refs",
            kind="custom",
            references=refs,
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert data["nodes"][node_id]["references"] == refs

    def test_update_lean_node_meta_only_stores_style_fields(self, storage, meta_path):
        """更新 Lean 节点的 meta，只存覆盖属性"""
        node_id = "Mathlib.Algebra.Field.Basic.div_add_div"

        storage.update_node_meta(
            node_id,
            color="#ff0000",
            size=2.0,
            notes="Important theorem",
            pinned=True,
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert node_id in data["nodes"]
        assert data["nodes"][node_id]["color"] == "#ff0000"
        assert data["nodes"][node_id]["size"] == 2.0
        assert data["nodes"][node_id]["notes"] == "Important theorem"
        assert data["nodes"][node_id]["pinned"] == True

    def test_update_lean_node_meta_does_not_store_name_kind(self, storage, meta_path):
        """更新 Lean 节点的 meta，不存 name, kind, file_path 等"""
        node_id = "Mathlib.Algebra.Field.Basic.div_add_div"

        # 即使传入 name 和 kind，也不应该保存
        storage.update_node_meta(
            node_id,
            name="hacked_name",  # 不应保存
            kind="hacked_kind",  # 不应保存
            file_path="hacked",  # 不应保存
            color="#ff0000",     # 应该保存
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert "name" not in data["nodes"][node_id]
        assert "kind" not in data["nodes"][node_id]
        assert "file_path" not in data["nodes"][node_id]
        assert data["nodes"][node_id]["color"] == "#ff0000"

    def test_update_user_node_meta(self, storage_with_user_data, meta_path):
        """更新 User 节点的 meta（包括 name）"""
        node_id = "user-1234567890"

        storage_with_user_data.update_node_meta(
            node_id,
            name="Updated Name",
            notes="Updated notes",
            color="#00ff00",
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert data["nodes"][node_id]["name"] == "Updated Name"
        assert data["nodes"][node_id]["notes"] == "Updated notes"
        assert data["nodes"][node_id]["color"] == "#00ff00"

    def test_delete_user_node_removes_from_meta(self, storage, meta_path):
        """删除 User 节点"""
        node_id = "user-to-delete"
        storage.add_user_node(node_id, name="To Delete", kind="custom")

        # 确认存在
        with open(meta_path, "r") as f:
            assert node_id in json.load(f)["nodes"]

        # 删除
        result = storage.delete_node(node_id)
        assert result == True

        # 确认删除
        with open(meta_path, "r") as f:
            assert node_id not in json.load(f)["nodes"]

    def test_delete_user_node_cascades_to_edges(self, storage, meta_path):
        """删除 User 节点时，相关的边也被删除"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        edge_id = "user-a->user-b"

        # 确认边存在
        with open(meta_path, "r") as f:
            assert edge_id in json.load(f)["edges"]

        # 删除节点 A
        storage.delete_node("user-a")

        # 边应该也被删除
        with open(meta_path, "r") as f:
            assert edge_id not in json.load(f)["edges"]

    def test_delete_lean_node_only_clears_meta(self, storage, meta_path):
        """删除 Lean 节点只清除 meta，不真删除"""
        node_id = "Mathlib.Algebra.Field.Basic.div_add_div"

        # 先添加一些 meta
        storage.update_node_meta(node_id, color="#ff0000", notes="test")

        # 确认 meta 存在
        with open(meta_path, "r") as f:
            assert node_id in json.load(f)["nodes"]

        # 删除
        result = storage.delete_node(node_id)
        assert result == True

        # meta 应该被清除
        with open(meta_path, "r") as f:
            data = json.load(f)
            assert node_id not in data["nodes"]

        # 但通过 get_node 仍应返回 Lean 数据
        node = storage.get_node(node_id)
        assert node is not None
        assert node["name"] == "div_add_div"

    def test_get_node_meta_returns_none_for_unknown(self, storage):
        """获取不存在节点的 meta 返回 None"""
        result = storage.get_node_meta("nonexistent-node")
        assert result is None

    def test_get_all_user_nodes_filters_by_prefix(self, storage):
        """获取所有 User 节点（user- 开头）"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_node("user-c", name="C", kind="custom")

        user_nodes = storage.get_all_user_nodes()

        assert len(user_nodes) == 3
        ids = [n["id"] for n in user_nodes]
        assert all(id.startswith("user-") for id in ids)


# ============================================
# 2. Edge 操作测试
# ============================================

class TestEdgeOperations:
    """Edge 操作测试"""

    def test_add_user_edge_creates_entry_in_meta(self, storage, meta_path):
        """添加 User 边，检查 meta.json"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")

        result = storage.add_user_edge("user-a", "user-b", notes="A depends on B")

        assert result["id"] == "user-a->user-b"
        assert result["source"] == "user-a"
        assert result["target"] == "user-b"

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert "user-a->user-b" in data["edges"]

    def test_add_user_edge_sets_type_custom(self, storage, meta_path):
        """添加 User 边时 type 应该是 custom"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")

        storage.add_user_edge("user-a", "user-b")

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert data["edges"]["user-a->user-b"]["type"] == "custom"

    def test_add_user_edge_updates_source_references(self, storage, meta_path):
        """添加 User 边时，更新 source 节点的 references"""
        storage.add_user_node("user-a", name="A", kind="custom", references=[])
        storage.add_user_node("user-b", name="B", kind="custom")

        storage.add_user_edge("user-a", "user-b")

        with open(meta_path, "r") as f:
            data = json.load(f)

        # user-a 的 references 应该包含 user-b
        assert "user-b" in data["nodes"]["user-a"]["references"]

    def test_update_lean_edge_meta(self, storage, meta_path):
        """更新 Lean 边的 meta"""
        edge_id = "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm"

        storage.update_edge_meta(
            edge_id,
            color="#ff00ff",
            width=3.0,
            style="dashed",
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert edge_id in data["edges"]
        assert data["edges"][edge_id]["color"] == "#ff00ff"
        assert data["edges"][edge_id]["width"] == 3.0
        assert data["edges"][edge_id]["style"] == "dashed"

    def test_update_user_edge_meta(self, storage, meta_path):
        """更新 User 边的 meta"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        edge_id = "user-a->user-b"
        storage.update_edge_meta(
            edge_id,
            color="#00ff00",
            width=2.0,
            notes="Updated",
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert data["edges"][edge_id]["color"] == "#00ff00"
        assert data["edges"][edge_id]["width"] == 2.0
        assert data["edges"][edge_id]["notes"] == "Updated"

    def test_delete_user_edge_removes_from_meta(self, storage, meta_path):
        """删除 User 边"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        edge_id = "user-a->user-b"

        # 确认存在
        with open(meta_path, "r") as f:
            assert edge_id in json.load(f)["edges"]

        # 删除
        result = storage.delete_edge(edge_id)
        assert result == True

        # 确认删除
        with open(meta_path, "r") as f:
            assert edge_id not in json.load(f)["edges"]

    def test_delete_user_edge_updates_source_references(self, storage, meta_path):
        """删除 User 边时，更新 source 节点的 references"""
        storage.add_user_node("user-a", name="A", kind="custom", references=[])
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        # 确认 references 包含 user-b
        with open(meta_path, "r") as f:
            assert "user-b" in json.load(f)["nodes"]["user-a"]["references"]

        # 删除边
        storage.delete_edge("user-a->user-b")

        # references 不应再包含 user-b
        with open(meta_path, "r") as f:
            assert "user-b" not in json.load(f)["nodes"]["user-a"]["references"]

    def test_delete_lean_edge_raises_error(self, storage):
        """删除 Lean 边应该抛出错误"""
        edge_id = "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm"

        with pytest.raises(ValueError, match="Cannot delete Lean edge"):
            storage.delete_edge(edge_id)

    def test_get_edge_meta_returns_none_for_unknown(self, storage):
        """获取不存在边的 meta 返回 None"""
        result = storage.get_edge_meta("nonexistent->edge")
        assert result is None

    def test_get_all_user_edges_filters_by_type(self, storage):
        """获取所有 User 边（type=custom）"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_node("user-c", name="C", kind="custom")

        storage.add_user_edge("user-a", "user-b")
        storage.add_user_edge("user-b", "user-c")

        user_edges = storage.get_all_user_edges()

        assert len(user_edges) == 2
        assert all(e.get("type") == "custom" for e in user_edges)


# ============================================
# 3. 级联操作测试
# ============================================

class TestCascadeOperations:
    """级联操作测试"""

    def test_delete_node_deletes_outgoing_edges(self, storage, meta_path):
        """删除节点时，以该节点为 source 的边都删除"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_node("user-c", name="C", kind="custom")

        storage.add_user_edge("user-a", "user-b")
        storage.add_user_edge("user-a", "user-c")

        storage.delete_node("user-a")

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert "user-a->user-b" not in data["edges"]
        assert "user-a->user-c" not in data["edges"]

    def test_delete_node_deletes_incoming_edges(self, storage, meta_path):
        """删除节点时，以该节点为 target 的边都删除"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_node("user-c", name="C", kind="custom")

        storage.add_user_edge("user-b", "user-a")
        storage.add_user_edge("user-c", "user-a")

        storage.delete_node("user-a")

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert "user-b->user-a" not in data["edges"]
        assert "user-c->user-a" not in data["edges"]

    def test_delete_node_updates_other_nodes_references(self, storage, meta_path):
        """删除节点时，其他节点的 references 中的引用也要移除"""
        storage.add_user_node("user-a", name="A", kind="custom", references=[])
        storage.add_user_node("user-b", name="B", kind="custom", references=[])
        storage.add_user_node("user-c", name="C", kind="custom", references=[])

        # B 和 C 都依赖 A
        storage.add_user_edge("user-b", "user-a")
        storage.add_user_edge("user-c", "user-a")

        # 确认 B 和 C 的 references 包含 user-a
        with open(meta_path, "r") as f:
            data = json.load(f)
            assert "user-a" in data["nodes"]["user-b"]["references"]
            assert "user-a" in data["nodes"]["user-c"]["references"]

        # 删除 A
        storage.delete_node("user-a")

        # B 和 C 的 references 不应再包含 user-a
        with open(meta_path, "r") as f:
            data = json.load(f)
            assert "user-a" not in data["nodes"]["user-b"]["references"]
            assert "user-a" not in data["nodes"]["user-c"]["references"]


# ============================================
# 4. 数据合并测试
# ============================================

class TestDataMerge:
    """测试 graph.json 和 meta.json 的合并"""

    def test_get_all_nodes_includes_lean_nodes(self, storage):
        """get_all_nodes 包含 Lean 节点"""
        nodes = storage.get_all_nodes()
        ids = [n["id"] for n in nodes]

        assert "Mathlib.Algebra.Field.Basic.div_add_div" in ids
        assert "Mathlib.Algebra.Ring.add_comm" in ids

    def test_get_all_nodes_includes_user_nodes(self, storage):
        """get_all_nodes 包含 User 节点"""
        storage.add_user_node("user-test", name="Test", kind="custom")

        nodes = storage.get_all_nodes()
        ids = [n["id"] for n in nodes]

        assert "user-test" in ids

    def test_get_all_nodes_merges_lean_with_meta(self, storage):
        """get_all_nodes 合并 Lean 数据和 meta"""
        node_id = "Mathlib.Algebra.Field.Basic.div_add_div"
        storage.update_node_meta(node_id, color="#ff0000", notes="Custom note")

        nodes = storage.get_all_nodes()
        node = next(n for n in nodes if n["id"] == node_id)

        # 来自 Lean
        assert node["name"] == "div_add_div"
        assert node["kind"] == "theorem"
        assert node["file_path"] == "Mathlib/Algebra/Field/Basic.lean"

        # 来自 meta
        assert node["color"] == "#ff0000"
        assert node["notes"] == "Custom note"

    def test_get_all_edges_includes_lean_edges(self, storage):
        """get_all_edges 包含 Lean 边"""
        edges = storage.get_all_edges()
        ids = [e["id"] for e in edges]

        assert "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm" in ids

    def test_get_all_edges_includes_user_edges(self, storage):
        """get_all_edges 包含 User 边"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        edges = storage.get_all_edges()
        ids = [e["id"] for e in edges]

        assert "user-a->user-b" in ids

    def test_get_all_edges_merges_lean_with_meta(self, storage):
        """get_all_edges 合并 Lean 数据和 meta"""
        edge_id = "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm"
        storage.update_edge_meta(edge_id, color="#ff0000", width=3.0)

        edges = storage.get_all_edges()
        edge = next(e for e in edges if e["id"] == edge_id)

        # 来自 Lean
        assert edge["source"] == "Mathlib.Algebra.Field.Basic.div_add_div"
        assert edge["target"] == "Mathlib.Algebra.Ring.add_comm"

        # 来自 meta
        assert edge["color"] == "#ff0000"
        assert edge["width"] == 3.0

    def test_get_node_returns_merged_lean_node(self, storage):
        """get_node 返回合并的 Lean 节点"""
        node_id = "Mathlib.Algebra.Field.Basic.div_add_div"
        storage.update_node_meta(node_id, color="#ff0000")

        node = storage.get_node(node_id)

        assert node["id"] == node_id
        assert node["name"] == "div_add_div"  # 来自 Lean
        assert node["color"] == "#ff0000"     # 来自 meta

    def test_get_node_returns_user_node(self, storage):
        """get_node 返回 User 节点"""
        storage.add_user_node("user-test", name="Test", kind="custom", notes="My note")

        node = storage.get_node("user-test")

        assert node["id"] == "user-test"
        assert node["name"] == "Test"
        assert node["kind"] == "custom"
        assert node["notes"] == "My note"

    def test_get_node_returns_none_for_unknown(self, storage):
        """get_node 对不存在的节点返回 None"""
        node = storage.get_node("nonexistent-node")
        assert node is None

    def test_get_edge_returns_merged_lean_edge(self, storage):
        """get_edge 返回合并的 Lean 边"""
        edge_id = "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm"
        storage.update_edge_meta(edge_id, color="#ff0000")

        edge = storage.get_edge(edge_id)

        assert edge["id"] == edge_id
        assert edge["source"] == "Mathlib.Algebra.Field.Basic.div_add_div"
        assert edge["color"] == "#ff0000"

    def test_get_edge_returns_user_edge(self, storage):
        """get_edge 返回 User 边"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b", notes="Test edge")

        edge = storage.get_edge("user-a->user-b")

        assert edge["id"] == "user-a->user-b"
        assert edge["source"] == "user-a"
        assert edge["target"] == "user-b"
        assert edge["type"] == "custom"
        assert edge["notes"] == "Test edge"


# ============================================
# 5. 辅助方法测试
# ============================================

class TestHelperMethods:
    """辅助方法测试"""

    def test_is_user_node_true_for_user_prefix(self, storage):
        """user- 开头的是 User 节点"""
        assert storage.is_user_node("user-12345") == True
        assert storage.is_user_node("user-my-theorem") == True

    def test_is_user_node_false_for_lean_node(self, storage):
        """Lean 节点不是 User 节点"""
        assert storage.is_user_node("Mathlib.Algebra.Field.Basic.div_add_div") == False

    def test_is_lean_node_true_for_module_prefix(self, storage):
        """模块名格式的是 Lean 节点"""
        assert storage.is_lean_node("Mathlib.Algebra.Field.Basic.div_add_div") == True

    def test_is_user_edge_true_for_custom_type(self, storage, meta_path):
        """type=custom 的是 User 边"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        assert storage.is_user_edge("user-a->user-b") == True

    def test_is_lean_edge_true_for_reference_type(self, storage):
        """Lean 边是 reference 类型"""
        edge_id = "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm"
        assert storage.is_lean_edge(edge_id) == True


# ============================================
# 6. 数据结构验证测试
# ============================================

class TestDataStructureValidation:
    """数据结构验证测试"""

    def test_user_node_structure_has_required_fields(self, storage, meta_path):
        """User 节点必须有 name, kind, references"""
        storage.add_user_node(
            "user-test",
            name="Test",
            kind="custom",
            references=["some-ref"],
        )

        with open(meta_path, "r") as f:
            data = json.load(f)

        node = data["nodes"]["user-test"]
        assert "name" in node
        assert "kind" in node
        assert "references" in node

    def test_lean_node_meta_excludes_identity_fields(self, storage, meta_path):
        """Lean 节点 meta 不存 name, kind, file_path 等身份字段"""
        node_id = "Mathlib.Algebra.Field.Basic.div_add_div"
        storage.update_node_meta(node_id, color="#ff0000", notes="test")

        with open(meta_path, "r") as f:
            data = json.load(f)

        node_meta = data["nodes"][node_id]
        assert "name" not in node_meta
        assert "kind" not in node_meta
        assert "file_path" not in node_meta
        assert "line_number" not in node_meta
        assert "status" not in node_meta
        assert "content" not in node_meta

    def test_edge_id_format_is_source_arrow_target(self, storage):
        """边 ID 格式是 source->target"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")

        result = storage.add_user_edge("user-a", "user-b")

        assert result["id"] == "user-a->user-b"
        assert "->" in result["id"]

    def test_user_edge_type_is_custom(self, storage, meta_path):
        """User 边的 type 是 custom"""
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        with open(meta_path, "r") as f:
            data = json.load(f)

        assert data["edges"]["user-a->user-b"]["type"] == "custom"

    def test_lean_edge_type_is_reference(self, storage):
        """Lean 边的 type 是 reference（从 graph.json）"""
        edge_id = "Mathlib.Algebra.Field.Basic.div_add_div->Mathlib.Algebra.Ring.add_comm"
        edge = storage.get_edge(edge_id)

        # Lean 边默认 type 是 reference
        assert edge.get("type") == "reference"


# ============================================
# 7. 混合场景测试
# ============================================

class TestMixedScenarios:
    """User 节点和 Lean 节点混合使用"""

    def test_user_edge_to_lean_node(self, storage, meta_path):
        """User 边可以连接到 Lean 节点"""
        storage.add_user_node("user-my-theorem", name="My Theorem", kind="custom")

        lean_node_id = "Mathlib.Algebra.Field.Basic.div_add_div"
        storage.add_user_edge("user-my-theorem", lean_node_id)

        edge = storage.get_edge(f"user-my-theorem->{lean_node_id}")
        assert edge is not None
        assert edge["type"] == "custom"

    def test_user_node_references_lean_node(self, storage, meta_path):
        """User 节点的 references 可以包含 Lean 节点"""
        lean_node_id = "Mathlib.Algebra.Field.Basic.div_add_div"

        storage.add_user_node(
            "user-my-theorem",
            name="My Theorem",
            kind="custom",
            references=[lean_node_id],
        )

        node = storage.get_node("user-my-theorem")
        assert lean_node_id in node["references"]

    def test_delete_user_node_with_edge_to_lean_node(self, storage, meta_path):
        """删除有边连接到 Lean 节点的 User 节点"""
        storage.add_user_node("user-my-theorem", name="My Theorem", kind="custom")
        lean_node_id = "Mathlib.Algebra.Field.Basic.div_add_div"
        storage.add_user_edge("user-my-theorem", lean_node_id)

        edge_id = f"user-my-theorem->{lean_node_id}"

        # 删除 User 节点
        storage.delete_node("user-my-theorem")

        # 节点和边都应被删除
        assert storage.get_node("user-my-theorem") is None
        assert storage.get_edge(edge_id) is None

        # Lean 节点不受影响
        assert storage.get_node(lean_node_id) is not None

    def test_count_nodes_and_edges(self, storage):
        """统计节点和边的数量"""
        # 初始状态：2 个 Lean 节点，1 条 Lean 边
        assert len(storage.get_all_nodes()) == 2
        assert len(storage.get_all_edges()) == 1

        # 添加 User 数据
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_node("user-b", name="B", kind="custom")
        storage.add_user_edge("user-a", "user-b")

        # 现在：4 个节点，2 条边
        assert len(storage.get_all_nodes()) == 4
        assert len(storage.get_all_edges()) == 2

        # 只有 User 节点/边
        assert len(storage.get_all_user_nodes()) == 2
        assert len(storage.get_all_user_edges()) == 1


# ============================================
# 8. Macros 操作测试
# ============================================

class TestMacrosOperations:
    """Macros 操作测试"""

    def test_get_macros_empty(self, storage):
        """初始 macros 为空"""
        macros = storage.get_macros()
        assert macros == {}

    def test_set_macros(self, storage, meta_path):
        """设置 macros（完全替换）"""
        storage.set_macros({"alpha": "\\alpha", "beta": "\\beta"})

        macros = storage.get_macros()
        assert macros == {"alpha": "\\alpha", "beta": "\\beta"}

        # 验证持久化
        with open(meta_path, "r") as f:
            data = json.load(f)
        assert data["macros"] == {"alpha": "\\alpha", "beta": "\\beta"}

    def test_set_macros_replaces_existing(self, storage):
        """set_macros 替换而非合并"""
        storage.set_macros({"alpha": "\\alpha"})
        storage.set_macros({"beta": "\\beta"})

        macros = storage.get_macros()
        assert macros == {"beta": "\\beta"}
        assert "alpha" not in macros

    def test_update_macros_add(self, storage, meta_path):
        """增量添加 macros"""
        storage.set_macros({"alpha": "\\alpha"})
        storage.update_macros({"beta": "\\beta"})

        macros = storage.get_macros()
        assert macros == {"alpha": "\\alpha", "beta": "\\beta"}

    def test_update_macros_modify(self, storage):
        """增量修改 macros"""
        storage.set_macros({"alpha": "\\alpha"})
        storage.update_macros({"alpha": "\\Alpha"})

        macros = storage.get_macros()
        assert macros == {"alpha": "\\Alpha"}

    def test_update_macros_delete(self, storage, meta_path):
        """使用 None 删除 macros"""
        storage.set_macros({"alpha": "\\alpha", "beta": "\\beta"})
        storage.update_macros({"alpha": None})

        macros = storage.get_macros()
        assert macros == {"beta": "\\beta"}
        assert "alpha" not in macros

    def test_get_macros_returns_copy(self, storage):
        """get_macros 返回副本，修改不影响原数据"""
        storage.set_macros({"alpha": "\\alpha"})

        macros = storage.get_macros()
        macros["gamma"] = "\\gamma"

        # 原数据不受影响
        assert storage.get_macros() == {"alpha": "\\alpha"}


# ============================================
# 9. Clear 操作测试
# ============================================

class TestClearOperation:
    """Clear 操作测试"""

    def test_clear_removes_all_data(self, storage, meta_path):
        """clear 清空所有 meta 数据"""
        # 添加各种数据
        storage.add_user_node("user-a", name="A", kind="custom")
        storage.add_user_edge("user-a", "Mathlib.Algebra.Field.Basic.div_add_div")
        storage.set_macros({"alpha": "\\alpha"})
        storage.update_node_meta("Mathlib.Algebra.Field.Basic.div_add_div", color="#ff0000")

        # 清空
        storage.clear()

        # 验证
        with open(meta_path, "r") as f:
            data = json.load(f)

        assert data["nodes"] == {}
        assert data["edges"] == {}
        assert data["macros"] == {}

    def test_clear_preserves_lean_data(self, storage):
        """clear 不影响 Lean 数据（graph_data）"""
        storage.clear()

        # Lean 节点仍然存在
        nodes = storage.get_all_nodes()
        assert len(nodes) == 2  # 2 个 Lean 节点

        # Lean 边仍然存在
        edges = storage.get_all_edges()
        assert len(edges) == 1  # 1 条 Lean 边
