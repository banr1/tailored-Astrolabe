"""
Unified Storage

统一的 Node/Edge 存储系统：
- graph_data: 来自 graph.json 的只读数据（Lean 解析生成）
- meta_path: meta.json 的路径（用户数据，可读写）

API 设计原则：
- Lean 节点/边的身份信息（name, kind, file_path 等）来自 graph_data，不可修改
- Lean 节点/边的样式覆盖（color, size, notes 等）存在 meta.json
- User 节点/边的完整数据存在 meta.json
- 边的 type: "reference"（Lean）或 "custom"（User）
"""

import json
from pathlib import Path
from typing import Optional


class UnifiedStorage:
    """统一的 Node/Edge 存储管理器"""

    def __init__(self, graph_data: dict, meta_path: Path):
        """
        初始化存储管理器

        Args:
            graph_data: graph.json 的内容（只读，Lean 解析数据）
            meta_path: meta.json 的路径（可读写，用户数据）
        """
        self._graph_data = graph_data
        self._meta_path = meta_path
        self._meta = self._load_meta()

        # 建立 Lean 节点/边的索引，方便查询
        self._lean_node_ids = {n["id"] for n in graph_data.get("nodes", [])}
        self._lean_edge_ids = {
            f"{e['source']}->{e['target']}" for e in graph_data.get("edges", [])
        }

        # 建立 Lean 节点的字典索引，方便快速查找
        self._lean_nodes_by_id = {n["id"]: n for n in graph_data.get("nodes", [])}
        self._lean_edges_by_id = {
            f"{e['source']}->{e['target']}": e for e in graph_data.get("edges", [])
        }

    def _load_meta(self) -> dict:
        """加载 meta.json"""
        if self._meta_path.exists():
            return json.loads(self._meta_path.read_text(encoding="utf-8"))
        return {"nodes": {}, "edges": {}, "macros": {}}

    def _save_meta(self):
        """保存 meta.json"""
        self._meta_path.parent.mkdir(parents=True, exist_ok=True)
        self._meta_path.write_text(
            json.dumps(self._meta, indent=2, ensure_ascii=False), encoding="utf-8"
        )

    # =========================================
    # Node 操作（只改 meta.json）
    # =========================================

    def add_user_node(
        self,
        node_id: str,
        name: str,
        kind: str = "custom",
        references: list[str] = None,
        **kwargs,
    ) -> dict:
        """
        添加 User 节点

        Args:
            node_id: 节点 ID（格式：user-xxx）
            name: 节点名称（必填）
            kind: 节点类型（默认 custom）
            references: 依赖列表
            **kwargs: 其他属性（notes, color 等）

        Returns:
            创建的节点数据

        Raises:
            ValueError: 如果 name 或 kind 为空
        """
        if not name:
            raise ValueError("name is required for user node")
        if not kind:
            raise ValueError("kind is required for user node")

        node_data = {
            "name": name,
            "kind": kind,
            "references": references if references is not None else [],
        }

        # 添加其他可选属性
        for key, value in kwargs.items():
            if value is not None:
                node_data[key] = value

        self._meta["nodes"][node_id] = node_data
        self._save_meta()

        return {"id": node_id, **node_data}

    # Lean 节点的身份字段，不应该存在 meta 中
    _LEAN_IDENTITY_FIELDS = {"name", "kind", "file_path", "line_number", "status", "content", "references", "depends_on_count", "used_by_count", "depth"}

    def _should_delete(self, value) -> bool:
        """检查值是否表示删除（空字符串或 -1）"""
        if value == "" or value == -1:
            return True
        return False

    def update_node_meta(self, node_id: str, **kwargs) -> bool:
        """
        更新节点的 meta 属性

        对于 Lean 节点：只存储样式覆盖属性（color, size, notes 等）
        对于 User 节点：可以更新所有属性（包括 name）

        特殊值：
        - 空字符串 "" 或 -1 表示删除该属性

        Args:
            node_id: 节点 ID
            **kwargs: 要更新的属性

        Returns:
            是否成功
        """
        if node_id not in self._meta["nodes"]:
            self._meta["nodes"][node_id] = {}

        # 对于 Lean 节点，过滤掉身份字段
        if self.is_lean_node(node_id):
            for key, value in kwargs.items():
                if key not in self._LEAN_IDENTITY_FIELDS:
                    if self._should_delete(value):
                        # 删除该属性
                        self._meta["nodes"][node_id].pop(key, None)
                    elif value is not None:
                        self._meta["nodes"][node_id][key] = value
        else:
            # User 节点可以更新所有字段
            for key, value in kwargs.items():
                if self._should_delete(value):
                    # 删除该属性
                    self._meta["nodes"][node_id].pop(key, None)
                elif value is not None:
                    self._meta["nodes"][node_id][key] = value

        # 如果节点 meta 变为空，删除整个节点条目
        if not self._meta["nodes"][node_id]:
            del self._meta["nodes"][node_id]

        self._save_meta()
        return True

    def delete_node(self, node_id: str) -> bool:
        """
        删除节点

        对于 User 节点：真正删除，同时级联删除相关边
        对于 Lean 节点：只清除 meta 覆盖属性

        Args:
            node_id: 节点 ID

        Returns:
            是否成功
        """
        if self.is_user_node(node_id):
            # User 节点：真正删除
            if node_id in self._meta["nodes"]:
                del self._meta["nodes"][node_id]

            # 级联删除相关边（source 或 target 是该节点的边）
            edges_to_delete = []
            for edge_id, edge_data in self._meta.get("edges", {}).items():
                source = edge_data.get("source")
                target = edge_data.get("target")
                # 如果没有 source/target 字段，从 edge_id 解析
                if source is None or target is None:
                    parts = edge_id.split("->")
                    if len(parts) == 2:
                        source, target = parts
                if source == node_id or target == node_id:
                    edges_to_delete.append(edge_id)

            for edge_id in edges_to_delete:
                del self._meta["edges"][edge_id]

            # 更新其他 User 节点的 references（移除对该节点的引用）
            for other_node_id, other_node_data in self._meta.get("nodes", {}).items():
                if self.is_user_node(other_node_id):
                    refs = other_node_data.get("references", [])
                    if node_id in refs:
                        refs.remove(node_id)
        else:
            # Lean 节点：只清除 meta
            if node_id in self._meta["nodes"]:
                del self._meta["nodes"][node_id]

        self._save_meta()
        return True

    def get_node_meta(self, node_id: str) -> Optional[dict]:
        """
        获取节点的 meta 数据（只返回 meta.json 中存储的部分）

        Args:
            node_id: 节点 ID

        Returns:
            meta 数据，不存在返回 None
        """
        return self._meta.get("nodes", {}).get(node_id)

    def get_all_user_nodes(self) -> list[dict]:
        """
        获取所有 User 节点（user- 开头）

        Returns:
            User 节点列表
        """
        result = []
        for node_id, node_data in self._meta.get("nodes", {}).items():
            if self.is_user_node(node_id):
                result.append({"id": node_id, **node_data})
        return result

    # =========================================
    # Edge 操作（只改 meta.json）
    # =========================================

    def add_user_edge(
        self,
        source: str,
        target: str,
        **kwargs,
    ) -> dict:
        """
        添加 User 边

        同时更新 source 节点的 references（如果是 User 节点）

        Args:
            source: 源节点 ID
            target: 目标节点 ID
            **kwargs: 其他属性（notes, color, width 等）

        Returns:
            创建的边数据（包含 id, source, target, type="custom"）
        """
        edge_id = f"{source}->{target}"

        edge_data = {
            "source": source,
            "target": target,
            "type": "custom",
        }

        # 添加其他可选属性
        for key, value in kwargs.items():
            if value is not None:
                edge_data[key] = value

        self._meta["edges"][edge_id] = edge_data

        # 如果 source 是 User 节点，更新其 references
        if self.is_user_node(source) and source in self._meta.get("nodes", {}):
            refs = self._meta["nodes"][source].get("references", [])
            if target not in refs:
                refs.append(target)
                self._meta["nodes"][source]["references"] = refs

        self._save_meta()
        return {"id": edge_id, **edge_data}

    def update_edge_meta(self, edge_id: str, **kwargs) -> bool:
        """
        更新边的 meta 属性

        特殊值：
        - 空字符串 "" 或 -1 表示删除该属性

        Args:
            edge_id: 边 ID（格式：source->target）
            **kwargs: 要更新的属性（color, width, style, effect, notes）

        Returns:
            是否成功
        """
        if edge_id not in self._meta["edges"]:
            self._meta["edges"][edge_id] = {}

        for key, value in kwargs.items():
            if self._should_delete(value):
                # 删除该属性
                self._meta["edges"][edge_id].pop(key, None)
            elif value is not None:
                self._meta["edges"][edge_id][key] = value

        # 如果边 meta 变为空（只剩 source/target/type），考虑是否保留
        # 对于 custom 边，保留 source/target/type
        # 对于 Lean 边，如果 meta 为空则删除整个条目
        edge_data = self._meta["edges"].get(edge_id, {})
        # 检查是否只剩基础字段
        meta_keys = set(edge_data.keys()) - {"source", "target", "type"}
        if not meta_keys and edge_id in self._lean_edge_ids:
            # Lean 边且没有任何样式覆盖，删除条目
            del self._meta["edges"][edge_id]

        self._save_meta()
        return True

    def delete_edge(self, edge_id: str) -> bool:
        """
        删除边

        只能删除 User 边（type=custom），Lean 边不能删除

        同时更新 source 节点的 references（如果是 User 节点）

        Args:
            edge_id: 边 ID

        Returns:
            是否成功

        Raises:
            ValueError: 如果尝试删除 Lean 边
        """
        # 检查是否是 Lean 边（且不是被覆盖为 custom 的）
        if self.is_lean_edge(edge_id):
            edge_meta = self._meta.get("edges", {}).get(edge_id, {})
            if edge_meta.get("type") != "custom":
                raise ValueError("Cannot delete Lean edge")

        # 解析 source 和 target
        parts = edge_id.split("->")
        if len(parts) == 2:
            source, target = parts

            # 如果 source 是 User 节点，更新其 references
            if self.is_user_node(source) and source in self._meta.get("nodes", {}):
                refs = self._meta["nodes"][source].get("references", [])
                if target in refs:
                    refs.remove(target)

        # 删除边
        if edge_id in self._meta["edges"]:
            del self._meta["edges"][edge_id]

        self._save_meta()
        return True

    def get_edge_meta(self, edge_id: str) -> Optional[dict]:
        """
        获取边的 meta 数据

        Args:
            edge_id: 边 ID

        Returns:
            meta 数据，不存在返回 None
        """
        return self._meta.get("edges", {}).get(edge_id)

    def get_all_user_edges(self) -> list[dict]:
        """
        获取所有 User 边（type=custom）

        Returns:
            User 边列表
        """
        result = []
        for edge_id, edge_data in self._meta.get("edges", {}).items():
            if edge_data.get("type") == "custom":
                result.append({"id": edge_id, **edge_data})
        return result

    # =========================================
    # 合并查询（graph.json + meta.json）
    # =========================================

    def get_all_nodes(self) -> list[dict]:
        """
        获取所有节点（Lean + User，合并 meta）

        Returns:
            合并后的所有节点列表
        """
        result = []

        # 添加 Lean 节点（合并 meta）
        for lean_node in self._graph_data.get("nodes", []):
            node_id = lean_node["id"]
            merged = lean_node.copy()
            meta_data = self._meta.get("nodes", {}).get(node_id, {})
            merged.update(meta_data)
            result.append(merged)

        # 添加 User 节点
        for node_id, node_data in self._meta.get("nodes", {}).items():
            if self.is_user_node(node_id):
                result.append({"id": node_id, **node_data})

        return result

    def get_all_edges(self) -> list[dict]:
        """
        获取所有边（Lean + User，合并 meta）

        Returns:
            合并后的所有边列表
        """
        result = []

        # 添加 Lean 边（合并 meta）
        for lean_edge in self._graph_data.get("edges", []):
            edge_id = f"{lean_edge['source']}->{lean_edge['target']}"
            merged = {
                "id": edge_id,
                "source": lean_edge["source"],
                "target": lean_edge["target"],
                "type": "reference",  # Lean 边默认是 reference 类型
            }
            meta_data = self._meta.get("edges", {}).get(edge_id, {})
            merged.update(meta_data)
            result.append(merged)

        # 添加 User 边（不在 Lean 边集合中的）
        for edge_id, edge_data in self._meta.get("edges", {}).items():
            if edge_id not in self._lean_edge_ids:
                result.append({"id": edge_id, **edge_data})

        return result

    def get_node(self, node_id: str) -> Optional[dict]:
        """
        获取单个节点（合并 graph_data 和 meta）

        Args:
            node_id: 节点 ID

        Returns:
            合并后的节点数据，不存在返回 None
        """
        # 检查是否是 Lean 节点
        if node_id in self._lean_nodes_by_id:
            # 合并 Lean 数据和 meta
            lean_data = self._lean_nodes_by_id[node_id].copy()
            meta_data = self._meta.get("nodes", {}).get(node_id, {})
            lean_data.update(meta_data)
            return lean_data

        # 检查是否是 User 节点
        if node_id in self._meta.get("nodes", {}):
            node_data = self._meta["nodes"][node_id].copy()
            return {"id": node_id, **node_data}

        return None

    def get_edge(self, edge_id: str) -> Optional[dict]:
        """
        获取单条边（合并 graph_data 和 meta）

        Args:
            edge_id: 边 ID

        Returns:
            合并后的边数据，不存在返回 None
        """
        # 检查是否是 Lean 边
        if edge_id in self._lean_edges_by_id:
            lean_edge = self._lean_edges_by_id[edge_id]
            merged = {
                "id": edge_id,
                "source": lean_edge["source"],
                "target": lean_edge["target"],
                "type": "reference",  # Lean 边默认是 reference 类型
            }
            meta_data = self._meta.get("edges", {}).get(edge_id, {})
            merged.update(meta_data)
            return merged

        # 检查是否是 User 边
        if edge_id in self._meta.get("edges", {}):
            edge_data = self._meta["edges"][edge_id].copy()
            return {"id": edge_id, **edge_data}

        return None

    # =========================================
    # 辅助方法
    # =========================================

    def is_user_node(self, node_id: str) -> bool:
        """判断是否是 User 节点（user- 开头）"""
        return node_id.startswith("user-")

    def is_lean_node(self, node_id: str) -> bool:
        """判断是否是 Lean 节点（在 graph_data 中存在）"""
        return node_id in self._lean_node_ids

    def is_user_edge(self, edge_id: str) -> bool:
        """判断是否是 User 边（type=custom 或不在 Lean 边集合中）"""
        # 如果不在 Lean 边集合中，肯定是 User 边
        if edge_id not in self._lean_edge_ids:
            return True
        # 如果在 Lean 边集合中，检查 meta 中是否被标记为 custom
        meta = self._meta.get("edges", {}).get(edge_id, {})
        return meta.get("type") == "custom"

    def is_lean_edge(self, edge_id: str) -> bool:
        """判断是否是 Lean 边（在 graph_data 中存在）"""
        return edge_id in self._lean_edge_ids

    # =========================================
    # Macros 操作
    # =========================================

    def get_macros(self) -> dict[str, str]:
        """
        获取所有 macros

        Returns:
            macros 字典 {name: definition}
        """
        return self._meta.get("macros", {}).copy()

    def set_macros(self, macros: dict[str, str]):
        """
        设置所有 macros（完全替换）

        Args:
            macros: 新的 macros 字典
        """
        self._meta["macros"] = macros.copy()
        self._save_meta()

    def update_macros(self, updates: dict[str, str | None]):
        """
        增量更新 macros

        Args:
            updates: 要更新的 macros，值为 None 表示删除
        """
        if "macros" not in self._meta:
            self._meta["macros"] = {}

        for key, value in updates.items():
            if value is None:
                # 删除
                self._meta["macros"].pop(key, None)
            else:
                # 更新或添加
                self._meta["macros"][key] = value

        self._save_meta()

    def clear(self):
        """
        清空所有 meta 数据（nodes, edges, macros）

        注意：这不会影响 graph_data（Lean 解析数据）
        """
        self._meta = {"nodes": {}, "edges": {}, "macros": {}}
        self._save_meta()
