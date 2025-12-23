"""
Status Separation Tests

测试 status 与 graph.json 分离的功能
这些测试在实现前应该全部失败

Status 分离设计：
- graph.json: 只包含节点的身份信息（id, name, kind, file_path, line_number, ...）
- status.json: 单独存储每个节点的证明状态 { nodeId: status }
"""

import json
import pytest
from pathlib import Path
import tempfile
import shutil

from astrolabe.project import Project
from astrolabe.graph_cache import GraphCache


# ============================================
# 测试夹具
# ============================================

@pytest.fixture
def sample_project_path():
    """创建一个临时的测试项目目录"""
    tmp_dir = tempfile.mkdtemp()
    astrolabe_dir = Path(tmp_dir) / ".astrolabe"
    astrolabe_dir.mkdir()

    yield tmp_dir

    # 清理
    shutil.rmtree(tmp_dir, ignore_errors=True)


@pytest.fixture
def project_with_data(sample_project_path):
    """创建一个有数据的项目"""
    astrolabe_dir = Path(sample_project_path) / ".astrolabe"

    # 创建 graph.json（不应该包含 status）
    graph_data = {
        "version": "1.0",
        "generated_at": "2026-01-02T00:00:00Z",
        "ilean_hash": "",  # 空字符串匹配无 .lake 目录的情况
        "nodes": [
            {
                "id": "Test.theorem1",
                "name": "theorem1",
                "kind": "theorem",
                "file_path": "/test/Test.lean",
                "line_number": 10,
                "content": "",
                "references": [],
                "depends_on_count": 0,
                "used_by_count": 0,
                "depth": 0,
                "default_color": "#A855F7",
                "default_size": 1.0,
                "default_shape": "sphere",
                # 注意：不应该有 status 字段
            },
            {
                "id": "Test.lemma1",
                "name": "lemma1",
                "kind": "lemma",
                "file_path": "/test/Test.lean",
                "line_number": 20,
                "content": "",
                "references": [],
                "depends_on_count": 0,
                "used_by_count": 0,
                "depth": 0,
                "default_color": "#6366F1",
                "default_size": 0.7,
                "default_shape": "tetrahedron",
            },
        ],
        "edges": [],
    }

    with open(astrolabe_dir / "graph.json", "w") as f:
        json.dump(graph_data, f)

    # 创建 status.json
    status_data = {
        "Test.theorem1": "proven",
        "Test.lemma1": "sorry",
    }

    with open(astrolabe_dir / "status.json", "w") as f:
        json.dump(status_data, f)

    return sample_project_path


# ============================================
# 测试 1：graph.json 不应该包含 status 字段
# ============================================

def test_graph_json_no_status(project_with_data):
    """
    graph.json 的节点不应该有 status 字段

    Status 应该单独存储在 status.json 中，
    这样 graph.json 只在 .ilean 变化时才需要更新，
    而 status.json 可以更频繁地更新（LSP 诊断变化时）
    """
    astrolabe_dir = Path(project_with_data) / ".astrolabe"
    graph_file = astrolabe_dir / "graph.json"

    with open(graph_file, "r") as f:
        graph_data = json.load(f)

    # 检查每个节点都没有 status 字段
    for node in graph_data.get("nodes", []):
        assert "status" not in node, (
            f"Node {node['id']} should not have status field in graph.json. "
            f"Status should be stored in status.json"
        )


# ============================================
# 测试 2：status.json 应该存在
# ============================================

def test_status_json_exists(project_with_data):
    """
    项目 .astrolabe/ 目录应该有 status.json

    当项目加载后，应该自动创建 status.json
    """
    astrolabe_dir = Path(project_with_data) / ".astrolabe"
    status_file = astrolabe_dir / "status.json"

    assert status_file.exists(), (
        "status.json should exist in .astrolabe/ directory. "
        "It should be created when project is loaded."
    )


# ============================================
# 测试 3：status.json 结构正确
# ============================================

def test_status_json_structure(project_with_data):
    """
    status.json 应该是 {nodeId: status} 格式

    例如:
    {
        "Module.Name.theorem1": "proven",
        "Module.Name.lemma1": "sorry"
    }
    """
    astrolabe_dir = Path(project_with_data) / ".astrolabe"
    status_file = astrolabe_dir / "status.json"

    with open(status_file, "r") as f:
        status_data = json.load(f)

    # 应该是字典
    assert isinstance(status_data, dict), "status.json should be a dict"

    # 每个值应该是字符串（status 值）
    for node_id, status in status_data.items():
        assert isinstance(node_id, str), f"Node ID should be string, got {type(node_id)}"
        assert isinstance(status, str), f"Status should be string, got {type(status)}"


# ============================================
# 测试 4：所有节点都有状态
# ============================================

def test_all_nodes_have_status(project_with_data):
    """
    graph.json 中的每个节点在 status.json 中都有对应状态
    """
    astrolabe_dir = Path(project_with_data) / ".astrolabe"

    with open(astrolabe_dir / "graph.json", "r") as f:
        graph_data = json.load(f)

    with open(astrolabe_dir / "status.json", "r") as f:
        status_data = json.load(f)

    # 每个节点都应该有状态
    for node in graph_data.get("nodes", []):
        node_id = node["id"]
        assert node_id in status_data, (
            f"Node {node_id} should have status in status.json"
        )


# ============================================
# 测试 5：status 值合法
# ============================================

def test_status_values_valid(project_with_data):
    """
    status 值只能是 proven/sorry/error/unknown
    """
    valid_statuses = {"proven", "sorry", "error", "unknown"}

    astrolabe_dir = Path(project_with_data) / ".astrolabe"
    status_file = astrolabe_dir / "status.json"

    with open(status_file, "r") as f:
        status_data = json.load(f)

    for node_id, status in status_data.items():
        assert status in valid_statuses, (
            f"Invalid status '{status}' for node {node_id}. "
            f"Valid values are: {valid_statuses}"
        )


# ============================================
# 测试 6：GraphCache.save() 不保存 status
# ============================================

def test_graph_cache_save_no_status(sample_project_path):
    """
    GraphCache.save() 应该不保存 status 字段

    当保存缓存时，节点的 status 不应该写入 graph.json
    """
    from astrolabe.models import Node, Edge
    from astrolabe.models.node import ProofStatus

    cache = GraphCache(sample_project_path)

    # 创建一个有 status 的节点
    node = Node(
        id="Test.theorem1",
        name="theorem1",
        kind="theorem",
        file_path="/test/Test.lean",
        line_number=10,
        status=ProofStatus.PROVEN,  # 有 status
    )

    # 保存到缓存
    cache.save([node], [])

    # 读取 graph.json，检查没有 status
    with open(cache.cache_file, "r") as f:
        data = json.load(f)

    for n in data.get("nodes", []):
        assert "status" not in n, (
            f"GraphCache.save() should not write status to graph.json"
        )


# ============================================
# 测试 7：Project.load() 合并 status
# ============================================

def test_graph_cache_load_returns_unknown_status(project_with_data):
    """
    GraphCache.load() 不再从 status.json 加载状态

    所有节点状态默认为 unknown，由 LSP 实时更新。
    这样 LSP 关闭时，前端不显示状态环。
    """
    cache = GraphCache(project_with_data)
    result = cache.load()

    assert result is not None, "GraphCache.load() should return data"
    nodes, edges = result

    # 转换为字典方便查找
    nodes_by_id = {n.id: n for n in nodes}

    # 所有节点状态都应该是 unknown（等待 LSP 更新）
    theorem1 = nodes_by_id.get("Test.theorem1")
    assert theorem1 is not None, "theorem1 should be loaded"
    assert theorem1.status.value == "unknown", (
        f"theorem1 status should be 'unknown', got '{theorem1.status.value}'"
    )

    lemma1 = nodes_by_id.get("Test.lemma1")
    assert lemma1 is not None, "lemma1 should be loaded"
    assert lemma1.status.value == "unknown", (
        f"lemma1 status should be 'unknown', got '{lemma1.status.value}'"
    )


# ============================================
# 测试 8：单独更新 status 不影响 graph.json
# ============================================

def test_update_status_independent(project_with_data):
    """
    更新 status.json 不应该修改 graph.json

    这是分离的核心价值：status 可以频繁更新，
    而 graph.json 只在结构变化时更新
    """
    astrolabe_dir = Path(project_with_data) / ".astrolabe"
    graph_file = astrolabe_dir / "graph.json"
    status_file = astrolabe_dir / "status.json"

    # 记录 graph.json 的原始修改时间
    original_mtime = graph_file.stat().st_mtime

    # 更新 status.json
    with open(status_file, "r") as f:
        status_data = json.load(f)

    status_data["Test.theorem1"] = "sorry"  # 改变 status

    with open(status_file, "w") as f:
        json.dump(status_data, f)

    # graph.json 应该没有被修改
    new_mtime = graph_file.stat().st_mtime
    assert new_mtime == original_mtime, (
        "graph.json should not be modified when status.json is updated"
    )


# ============================================
# 测试 9：API 返回合并后的数据
# ============================================

@pytest.mark.asyncio
async def test_api_returns_merged_status(project_with_data):
    """
    Project.to_json() 应该返回包含 status 的完整节点数据

    前端不需要知道 status 是单独存储的
    """
    project = Project(project_with_data)
    await project.load()

    result = project.to_json()

    # 检查返回的节点有 status
    for node in result.get("nodes", []):
        assert "status" in node, (
            f"API response should include status for node {node['id']}"
        )
        assert node["status"] in ["proven", "sorry", "error", "unknown"], (
            f"Invalid status in API response: {node['status']}"
        )
