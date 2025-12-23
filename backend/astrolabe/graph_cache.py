"""
Graph Cache

管理 .astrolabe/graph.json 的读写
缓存解析后的 nodes 和 edges，避免重复解析 .ilean
"""

import hashlib
import json
from datetime import datetime
from pathlib import Path
from typing import Optional

from .models import Node, Edge
from .models.node import NodeMeta, ProofStatus
from .status_storage import StatusStorage


CACHE_VERSION = "1.0"


class GraphCache:
    """管理 .astrolabe/graph.json 的读写"""

    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self.astrolabe_dir = self.project_path / ".astrolabe"
        self.cache_file = self.astrolabe_dir / "graph.json"

    def ensure_dir(self):
        """确保 .astrolabe 目录存在"""
        # 如果 .astrolabe 是文件（旧格式），需要迁移
        if self.astrolabe_dir.exists() and self.astrolabe_dir.is_file():
            # 备份旧文件
            old_config = self.astrolabe_dir.read_text(encoding="utf-8")
            self.astrolabe_dir.unlink()
            self.astrolabe_dir.mkdir(exist_ok=True)
            # 保存旧配置到 config.json
            config_file = self.astrolabe_dir / "config.json"
            config_file.write_text(old_config, encoding="utf-8")
            print(f"[GraphCache] Migrated old .astrolabe file to .astrolabe/config.json")
        else:
            self.astrolabe_dir.mkdir(exist_ok=True)

    def compute_ilean_hash(self) -> str:
        """
        计算所有项目 .ilean 文件的 hash

        只计算项目自己的 .ilean，排除依赖库
        """
        lake_build = self.project_path / ".lake" / "build" / "lib" / "lean"
        if not lake_build.exists():
            return ""

        # 获取项目名
        project_name = self._get_project_name()

        # 只扫描项目自己的 .ilean
        project_ilean_dir = lake_build / project_name
        if not project_ilean_dir.exists():
            # 回退：扫描非依赖目录
            excluded_dirs = {
                "Mathlib", "Batteries", "Aesop", "ProofWidgets", "Qq", "ImportGraph",
                "Lean", "Lake", "Init", "Std", "LeanSearchClient", "Plausible",
            }
            ilean_files = []
            for subdir in lake_build.iterdir():
                if subdir.is_dir() and subdir.name not in excluded_dirs:
                    ilean_files.extend(sorted(subdir.rglob("*.ilean")))
        else:
            ilean_files = sorted(project_ilean_dir.rglob("*.ilean"))

        if not ilean_files:
            return ""

        # 计算所有文件的修改时间和大小的 hash
        hasher = hashlib.md5()
        for ilean_file in ilean_files:
            stat = ilean_file.stat()
            hasher.update(f"{ilean_file}:{stat.st_mtime}:{stat.st_size}".encode())

        return hasher.hexdigest()

    def _get_project_name(self) -> str:
        """从 lakefile 获取项目名"""
        import re

        # 尝试 lakefile.lean
        lakefile_lean = self.project_path / "lakefile.lean"
        if lakefile_lean.exists():
            try:
                content = lakefile_lean.read_text(encoding="utf-8")
                match = re.search(r'lean_lib\s+(\w+)', content)
                if match:
                    return match.group(1)
                match = re.search(r'package\s+(\w+)', content)
                if match:
                    return match.group(1)
            except Exception:
                pass

        # 尝试 lakefile.toml
        lakefile_toml = self.project_path / "lakefile.toml"
        if lakefile_toml.exists():
            try:
                content = lakefile_toml.read_text(encoding="utf-8")
                match = re.search(r'\[\[lean_lib\]\][^\[]*name\s*=\s*["\'](\w+)["\']', content, re.DOTALL)
                if match:
                    return match.group(1)
                match = re.search(r'name\s*=\s*["\'](\w+)["\']', content)
                if match:
                    return match.group(1)
            except Exception:
                pass

        return self.project_path.name

    def is_valid(self) -> bool:
        """
        检查缓存是否有效

        - 文件存在
        - 版本匹配
        - ilean_hash 匹配
        """
        if not self.cache_file.exists():
            return False

        try:
            with open(self.cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 检查版本
            if data.get("version") != CACHE_VERSION:
                print(f"[GraphCache] Version mismatch: {data.get('version')} != {CACHE_VERSION}")
                return False

            # 检查 hash
            cached_hash = data.get("ilean_hash", "")
            current_hash = self.compute_ilean_hash()

            if cached_hash != current_hash:
                print(f"[GraphCache] Hash mismatch, cache outdated")
                return False

            return True

        except (json.JSONDecodeError, KeyError) as e:
            print(f"[GraphCache] Invalid cache file: {e}")
            return False

    def load(self) -> Optional[tuple[list[Node], list[Edge]]]:
        """
        从缓存加载 nodes 和 edges

        Returns:
            (nodes, edges) 或 None（如果缓存无效）
        """
        if not self.is_valid():
            return None

        try:
            with open(self.cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)

            # 不再从 status.json 加载状态
            # 所有节点状态默认为 unknown，由 LSP 实时更新
            # LSP 关闭时前端会清空状态，LSP 开启时会重新发送状态更新

            nodes = []
            for n in data.get("nodes", []):
                node_id = n["id"]
                # 默认状态为 unknown，等待 LSP 更新
                node = Node(
                    id=node_id,
                    name=n["name"],
                    kind=n["kind"],
                    file_path=n["file_path"],
                    line_number=n["line_number"],
                    status=ProofStatus.UNKNOWN,
                    references=n.get("references", []),
                    depends_on_count=n.get("depends_on_count", 0),
                    used_by_count=n.get("used_by_count", 0),
                    depth=n.get("depth", 0),
                    default_color=n.get("default_color", "#888888"),
                    default_size=n.get("default_size", 1.0),
                    default_shape=n.get("default_shape", "sphere"),
                )
                # 不从缓存加载 meta，meta 由 UnifiedStorage 管理
                nodes.append(node)

            edges = []
            for e in data.get("edges", []):
                edge = Edge(
                    source=e["source"],
                    target=e["target"],
                    from_lean=e.get("from_lean", True),
                    default_color=e.get("default_color", "#2ecc71"),
                    default_width=e.get("default_width", 1.0),
                    default_style=e.get("default_style", "solid"),
                )
                edges.append(edge)

            print(f"[GraphCache] Loaded {len(nodes)} nodes, {len(edges)} edges from cache")
            return nodes, edges

        except Exception as e:
            print(f"[GraphCache] Error loading cache: {e}")
            return None

    def save(self, nodes: list[Node], edges: list[Edge]):
        """
        保存 nodes 和 edges 到缓存

        注意：
        - 不保存 meta（由 UnifiedStorage 管理）
        - status.json 仅用于调试记录，加载时不使用（状态由 LSP 实时更新）
        - 不保存 content（前端使用 readFile API 获取源码）
        """
        self.ensure_dir()

        # 保存 graph.json（不含 status 和 content）
        data = {
            "version": CACHE_VERSION,
            "generated_at": datetime.utcnow().isoformat() + "Z",
            "ilean_hash": self.compute_ilean_hash(),
            "nodes": [
                {
                    "id": n.id,
                    "name": n.name,
                    "kind": n.kind,
                    "file_path": n.file_path,
                    "line_number": n.line_number,
                    # status 不在这里保存，改为 status.json
                    # content 不保存，前端使用 readFile API
                    "references": n.references,
                    "depends_on_count": n.depends_on_count,
                    "used_by_count": n.used_by_count,
                    "depth": n.depth,
                    "default_color": n.default_color,
                    "default_size": n.default_size,
                    "default_shape": n.default_shape,
                }
                for n in nodes
            ],
            "edges": [
                {
                    "source": e.source,
                    "target": e.target,
                    "from_lean": e.from_lean,
                    "default_color": e.default_color,
                    "default_width": e.default_width,
                    "default_style": e.default_style,
                }
                for e in edges
            ],
        }

        with open(self.cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        # 保存 status.json（仅用于调试，加载时不使用）
        status_map = {n.id: n.status.value for n in nodes}
        StatusStorage(str(self.project_path)).save(status_map)

        print(f"[GraphCache] Saved {len(nodes)} nodes, {len(edges)} edges to cache")

    def invalidate(self):
        """删除缓存文件"""
        if self.cache_file.exists():
            self.cache_file.unlink()
            print(f"[GraphCache] Cache invalidated")

    def update_positions(self, positions: dict[str, dict]):
        """
        更新节点位置（增量合并）

        Args:
            positions: {node_id: {x, y}}
        """
        if not positions:
            return

        self.ensure_dir()

        # 加载现有数据
        data = {}
        if self.cache_file.exists():
            try:
                with open(self.cache_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
            except (json.JSONDecodeError, IOError):
                data = {}

        # 确保有 positions 字段
        if "positions" not in data:
            data["positions"] = {}

        # 合并位置
        for node_id, pos in positions.items():
            data["positions"][node_id] = {
                "x": pos.get("x", 0),
                "y": pos.get("y", 0),
            }

        # 保存
        with open(self.cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        print(f"[GraphCache] Updated positions for {len(positions)} nodes")

    def get_positions(self) -> dict[str, dict]:
        """
        获取所有保存的位置

        Returns:
            {node_id: {x, y}}
        """
        if not self.cache_file.exists():
            return {}

        try:
            with open(self.cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data.get("positions", {})
        except (json.JSONDecodeError, IOError):
            return {}
