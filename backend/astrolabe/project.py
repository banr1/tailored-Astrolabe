"""
Astrolabe Project

项目容器，管理节点、边、元数据
只使用 .ilean 解析，不再支持正则回退
"""

from typing import Callable, Awaitable, Optional
from pathlib import Path
import time
import json

from .models import Node, Edge
from .watcher import FileWatcher
from .unified_storage import UnifiedStorage
from .graph_cache import GraphCache
from .parsers import parse_project_from_cache
from .parsers.ilean_parser import (
    find_source_file,
    extract_full_declaration,
    detect_sorry,
    infer_kind,
)
from .models.node import ProofStatus


# === 从 assets/themes/default.json 加载默认样式 ===
def _load_theme_defaults():
    """加载默认主题配置"""
    # 后端在 backend/ 目录下，assets 在项目根目录
    theme_path = Path(__file__).parent.parent.parent / "assets" / "themes" / "default.json"

    node_defaults = {}
    edge_defaults = {}

    if theme_path.exists():
        try:
            with open(theme_path, "r", encoding="utf-8") as f:
                theme = json.load(f)

            # 解析 nodes 配置
            for kind, style in theme.get("nodes", {}).items():
                node_defaults[kind] = {
                    "color": style.get("color", "#888888"),
                    "size": style.get("size", 1.0),
                    "shape": style.get("shape", "sphere"),
                }

            # 解析 edges 配置
            for edge_type, style in theme.get("edges", {}).items():
                is_from_lean = edge_type == "from_lean"
                edge_defaults[is_from_lean] = {
                    "color": style.get("color", "#2ecc71"),
                    "width": style.get("width", 1.0),
                    "style": style.get("style", "solid"),
                }
        except Exception as e:
            print(f"[Theme] Failed to load theme: {e}")

    return node_defaults, edge_defaults

# 加载主题配置
NODE_STYLE_DEFAULTS, EDGE_STYLE_DEFAULTS = _load_theme_defaults()

# 如果主题加载失败，使用最小回退
if not EDGE_STYLE_DEFAULTS:
    EDGE_STYLE_DEFAULTS = {
        True: {"color": "#2ecc71", "width": 1.0, "style": "solid"},  # 绿色，与 proven 节点一致
        False: {"color": "#888888", "width": 0.8, "style": "dashed"},  # 灰色虚线，用于自定义边
    }

DEFAULT_NODE_STYLE = {"color": "#888888", "size": 1.0, "shape": "sphere"}
DEFAULT_EDGE_STYLE = {"color": "#2ecc71", "width": 1.0, "style": "solid"}  # 绿色


class Project:
    """Astrolabe 项目容器"""

    def __init__(self, path: str):
        self.path = path
        self.project_path = Path(path)
        self.nodes: dict[str, Node] = {}
        self.edges: list[Edge] = []
        self.storage: Optional[UnifiedStorage] = None  # 统一存储
        self.graph_cache = GraphCache(path)
        self._watcher: Optional[FileWatcher] = None

    async def load(self, skip_edges: bool = False):
        """
        加载项目

        加载优先级：
        1. .astrolabe/graph.json 缓存（最快）
        2. .lake/build/*.ilean 缓存（快）

        如果 .ilean 不存在，提示用户运行 `lake build`

        Args:
            skip_edges: 如果为 True，跳过边构建（大项目可以先显示节点）
        """
        start_time = time.time()

        # 清空现有数据
        self.nodes.clear()
        self.edges.clear()

        project_path = Path(self.path)
        loaded = False

        # 1. 尝试从 graph.json 缓存加载
        cached = self.graph_cache.load()
        if cached:
            nodes, edges = cached
            for node in nodes:
                self.nodes[node.id] = node
            self.edges = edges
            loaded = True
            elapsed = time.time() - start_time
            print(f"[Project] Loaded from graph.json cache in {elapsed:.2f}s")

        # 2. 尝试从 .ilean 缓存加载
        need_save_cache = False  # 标记是否需要保存到 graph.json
        if not loaded:
            cache_path = project_path / ".lake" / "build" / "lib"
            if cache_path.exists():
                try:
                    print(f"[Project] Loading from .ilean cache...")
                    await self._load_from_cache()
                    if self.nodes:
                        loaded = True
                        need_save_cache = True  # 需要保存，但等统计计算完成后再保存
                        elapsed = time.time() - start_time
                        print(f"[Project] Loaded {len(self.nodes)} nodes from .ilean in {elapsed:.2f}s")
                    else:
                        print(f"[Project] .ilean returned no nodes")
                except Exception as e:
                    print(f"[Project] .ilean parsing failed: {e}")
            else:
                print(f"[Project] .lake/build/lib not found. Please run 'lake build' first.")

        # 3. 如果仍未加载，提示用户
        if not loaded:
            print(f"[Project] No data loaded. Please run 'lake build' in {self.path}")

        # 4. 计算节点统计数据（依赖数、被引用数、深度）
        self._compute_node_stats()

        # 5. 设置默认样式
        self._set_default_styles()

        # 6. 保存到 graph.json 缓存（统计数据和默认样式计算完成后）
        if need_save_cache:
            self.graph_cache.save(
                list(self.nodes.values()),
                self.edges
            )

        # 7. 创建 UnifiedStorage 实例
        # 构建 graph_data（Lean 节点和边的只读数据）
        graph_data = {
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [{"source": e.source, "target": e.target} for e in self.edges],
        }
        meta_path = self.project_path / ".astrolabe" / "meta.json"
        self.storage = UnifiedStorage(graph_data, meta_path)

        # 8. 合并 meta 到节点（使用 storage）
        from .models.node import NodeMeta
        for node_id, node in self.nodes.items():
            meta_data = self.storage.get_node_meta(node_id)
            if meta_data:
                node.meta = NodeMeta.from_dict(meta_data)
            else:
                node.meta = NodeMeta()

        # 9. 合并 meta 到边（使用 storage）
        from .models.edge import EdgeMeta
        for edge in self.edges:
            meta_data = self.storage.get_edge_meta(edge.id)
            if meta_data:
                edge.meta = EdgeMeta.from_dict(meta_data)
            else:
                edge.meta = EdgeMeta()

    async def _load_from_cache(self):
        """从 .lake/build 缓存加载（快速）"""
        project_path = Path(self.path)

        nodes, edges = parse_project_from_cache(project_path)

        for node in nodes:
            if node.id in self.nodes:
                # ID 冲突，添加文件后缀区分
                node.id = f"{node.id}@{Path(node.file_path).stem}"
            self.nodes[node.id] = node

        # 保存从缓存构建的边
        self.edges = edges

        print(f"[Project] Loaded {len(nodes)} declarations, {len(edges)} edges from cache")

    def _compute_node_stats(self):
        """
        计算节点统计数据：依赖数、被引用数、深度

        深度计算规则：
        - depth 0 = 不依赖任何其他节点（叶子节点）
        - depth N = max(所有依赖节点的 depth) + 1
        """
        # 重置所有统计
        for node in self.nodes.values():
            node.depends_on_count = 0
            node.used_by_count = 0
            node.depth = 0

        # 构建依赖关系图
        # depends_on[A] = [B, C] 表示 A 依赖 B 和 C
        depends_on: dict[str, list[str]] = {nid: [] for nid in self.nodes}

        for edge in self.edges:
            # edge.source 依赖 edge.target
            if edge.source in self.nodes and edge.target in self.nodes:
                depends_on[edge.source].append(edge.target)
                self.nodes[edge.source].depends_on_count += 1
                self.nodes[edge.target].used_by_count += 1

        # 计算深度（使用记忆化递归）
        computed_depth: dict[str, int] = {}

        def compute_depth(node_id: str, visited: set[str]) -> int:
            """递归计算节点深度，处理循环依赖"""
            if node_id in computed_depth:
                return computed_depth[node_id]

            # 检测循环依赖
            if node_id in visited:
                return 0

            visited.add(node_id)

            deps = depends_on.get(node_id, [])
            if not deps:
                # 叶子节点
                computed_depth[node_id] = 0
            else:
                # 深度 = max(依赖节点深度) + 1
                max_dep_depth = max(compute_depth(dep, visited.copy()) for dep in deps)
                computed_depth[node_id] = max_dep_depth + 1

            return computed_depth[node_id]

        # 计算所有节点的深度
        for node_id in self.nodes:
            self.nodes[node_id].depth = compute_depth(node_id, set())

        # 输出统计
        max_depth = max((n.depth for n in self.nodes.values()), default=0)
        max_used_by = max((n.used_by_count for n in self.nodes.values()), default=0)
        print(f"[Project] Stats computed: max_depth={max_depth}, max_used_by={max_used_by}")

    def _set_default_styles(self):
        """为所有 node 和 edge 设置默认样式"""
        # Node 默认样式（根据 kind）
        for node in self.nodes.values():
            defaults = NODE_STYLE_DEFAULTS.get(node.kind, DEFAULT_NODE_STYLE)
            node.default_color = defaults["color"]
            node.default_size = defaults["size"]
            node.default_shape = defaults["shape"]

        # Edge 默认样式（根据 from_lean）
        for edge in self.edges:
            defaults = EDGE_STYLE_DEFAULTS.get(edge.from_lean, DEFAULT_EDGE_STYLE)
            edge.default_color = defaults["color"]
            edge.default_width = defaults["width"]
            edge.default_style = defaults["style"]

    async def watch(self, callback: Callable[[str], Awaitable[None]]):
        """
        监听项目文件变化
        当 .ilean 文件被修改时，调用 callback(file_path)
        """
        self._watcher = FileWatcher(self.path)
        await self._watcher.start(callback)

    async def stop_watching(self):
        """停止文件监听"""
        if self._watcher:
            await self._watcher.stop()
            self._watcher = None

    async def refresh(self, file_path: str):
        """
        .ilean 文件变化后，重新加载整个项目

        简化版：直接重新加载，因为 .ilean 变化意味着编译完成
        """
        print(f"[Project] .ilean changed: {file_path}, reloading...")
        await self.load()

    def reload_meta(self):
        """
        重新加载 meta.json 并更新节点/边的 meta 数据

        用于外部修改 meta.json 后（如 Claude Code）同步到内存
        """
        print(f"[Project] Reloading meta.json...")

        # 重新创建 UnifiedStorage（重新加载 meta.json）
        graph_data = {
            "nodes": [n.to_dict() for n in self.nodes.values()],
            "edges": [{"source": e.source, "target": e.target} for e in self.edges],
        }
        meta_path = self.project_path / ".astrolabe" / "meta.json"
        self.storage = UnifiedStorage(graph_data, meta_path)

        # 更新节点 meta（使用 storage）
        from .models.node import NodeMeta
        for node_id, node in self.nodes.items():
            meta_data = self.storage.get_node_meta(node_id)
            if meta_data:
                node.meta = NodeMeta.from_dict(meta_data)
            else:
                node.meta = NodeMeta()

        # 更新边 meta（使用 storage）
        from .models.edge import EdgeMeta
        for edge in self.edges:
            meta_data = self.storage.get_edge_meta(edge.id)
            if meta_data:
                edge.meta = EdgeMeta.from_dict(meta_data)
            else:
                edge.meta = EdgeMeta()

    def get_macros(self) -> dict[str, str]:
        """获取自定义 LaTeX 宏"""
        if self.storage:
            return self.storage.get_macros()
        return {}

    def set_macros(self, macros: dict[str, str]):
        """设置自定义 LaTeX 宏"""
        if self.storage:
            self.storage.set_macros(macros)

    def update_node_meta(self, node_id: str, updates: dict):
        """
        更新节点 meta（供 API 调用）

        Args:
            node_id: 节点 ID
            updates: 要更新的字段 {"color": "#fff", "notes": "..."}
        """
        if self.storage:
            self.storage.update_node_meta(node_id, **updates)

            # 更新内存中的节点 meta
            if node_id in self.nodes:
                from .models.node import NodeMeta
                meta_data = self.storage.get_node_meta(node_id)
                if meta_data:
                    self.nodes[node_id].meta = NodeMeta.from_dict(meta_data)
                else:
                    self.nodes[node_id].meta = NodeMeta()

    def delete_node_meta(self, node_id: str):
        """删除节点的所有 meta"""
        if self.storage:
            self.storage.delete_node(node_id)

        if node_id in self.nodes:
            from .models.node import NodeMeta
            self.nodes[node_id].meta = NodeMeta()

    def update_edge_meta(self, edge_id: str, updates: dict):
        """
        更新边 meta（供 API 调用）

        Args:
            edge_id: 边 ID，格式 "source->target"
            updates: 要更新的字段 {"color": "#fff", "width": 2}
        """
        if self.storage:
            self.storage.update_edge_meta(edge_id, **updates)

            # 更新内存中的边 meta
            from .models.edge import EdgeMeta
            for edge in self.edges:
                if edge.id == edge_id:
                    meta_data = self.storage.get_edge_meta(edge_id)
                    if meta_data:
                        edge.meta = EdgeMeta.from_dict(meta_data)
                    else:
                        edge.meta = EdgeMeta()
                    break

    def delete_edge_meta(self, edge_id: str):
        """删除边的所有 meta"""
        # 只能清除 Lean 边的 meta，不能删除 Lean 边本身
        # 对于 User 边，可以完全删除
        if self.storage:
            # 先检查是否是 User 边
            if self.storage.is_user_edge(edge_id):
                try:
                    self.storage.delete_edge(edge_id)
                except ValueError:
                    pass  # Lean 边不能删除
            else:
                # Lean 边只清除 meta，用空更新覆盖
                pass  # UnifiedStorage 没有直接清除 Lean 边 meta 的方法

        # 重置内存中的边 meta
        from .models.edge import EdgeMeta
        for edge in self.edges:
            if edge.id == edge_id:
                edge.meta = EdgeMeta()
                break

    def get_node(self, node_id: str) -> Optional[Node]:
        """获取单个节点"""
        return self.nodes.get(node_id)

    def get_stats(self) -> dict:
        """获取项目统计信息"""
        kind_counts = {}
        status_counts = {}

        for node in self.nodes.values():
            kind_counts[node.kind] = kind_counts.get(node.kind, 0) + 1
            status_counts[node.status.value] = (
                status_counts.get(node.status.value, 0) + 1
            )

        return {
            "total_nodes": len(self.nodes),
            "total_edges": len(self.edges),
            "by_kind": kind_counts,
            "by_status": status_counts,
        }

    def to_json(self) -> dict:
        """序列化整个项目给前端"""
        # 注意：节点位置数据存储在 canvas.json 中，不在 graph.json
        # 前端通过 /api/canvas 单独加载位置

        nodes_json = []
        for n in self.nodes.values():
            node_dict = n.to_dict()
            nodes_json.append(node_dict)

        return {
            "path": self.path,
            "nodes": nodes_json,
            "edges": [e.to_dict() for e in self.edges],
            "stats": self.get_stats(),
            "macros": self.get_macros(),
        }
