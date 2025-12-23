"""
Status Storage

管理 .astrolabe/status.json 的读写
将节点状态（proven/sorry/error/unknown）与 graph.json 分离存储

设计目标：
- status.json 可以频繁更新（LSP 诊断变化时）
- graph.json 只在结构变化时更新（.ilean 变化时）
"""

import json
from pathlib import Path
from typing import Optional
from datetime import datetime

from .models.node import ProofStatus


class StatusStorage:
    """管理 .astrolabe/status.json 的读写"""

    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self.astrolabe_dir = self.project_path / ".astrolabe"
        self.status_file = self.astrolabe_dir / "status.json"

    def ensure_dir(self):
        """确保 .astrolabe 目录存在"""
        self.astrolabe_dir.mkdir(exist_ok=True)

    def load(self) -> dict[str, str]:
        """
        加载 status.json

        Returns:
            {node_id: status} 格式的字典
            status 值为 "proven" | "sorry" | "error" | "unknown"
        """
        if not self.status_file.exists():
            return {}

        try:
            with open(self.status_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            return data
        except (json.JSONDecodeError, IOError) as e:
            print(f"[StatusStorage] Error loading status.json: {e}")
            return {}

    def save(self, status_map: dict[str, str]):
        """
        保存 status.json

        Args:
            status_map: {node_id: status} 格式的字典
        """
        self.ensure_dir()

        with open(self.status_file, "w", encoding="utf-8") as f:
            json.dump(status_map, f, indent=2, ensure_ascii=False)

        print(f"[StatusStorage] Saved {len(status_map)} node statuses")

    def update(self, node_id: str, status: str) -> bool:
        """
        更新单个节点的状态

        Args:
            node_id: 节点 ID
            status: 新状态 ("proven" | "sorry" | "error" | "unknown")

        Returns:
            是否成功
        """
        valid_statuses = {"proven", "sorry", "error", "unknown"}
        if status not in valid_statuses:
            print(f"[StatusStorage] Invalid status: {status}")
            return False

        status_map = self.load()
        status_map[node_id] = status
        self.save(status_map)
        return True

    def update_batch(self, updates: dict[str, str]):
        """
        批量更新节点状态

        Args:
            updates: {node_id: status} 格式的更新
        """
        status_map = self.load()
        status_map.update(updates)
        self.save(status_map)

    def get(self, node_id: str) -> str:
        """
        获取单个节点的状态

        Args:
            node_id: 节点 ID

        Returns:
            状态值，不存在返回 "unknown"
        """
        status_map = self.load()
        return status_map.get(node_id, "unknown")

    def remove(self, node_id: str) -> bool:
        """
        移除节点的状态记录

        Args:
            node_id: 节点 ID

        Returns:
            是否成功（节点是否存在）
        """
        status_map = self.load()
        if node_id in status_map:
            del status_map[node_id]
            self.save(status_map)
            return True
        return False

    def clear(self):
        """清空所有状态"""
        self.save({})

    def sync_with_nodes(self, node_ids: set[str]):
        """
        与节点列表同步（移除不存在的节点的状态）

        Args:
            node_ids: 当前存在的节点 ID 集合
        """
        status_map = self.load()
        # 移除不在 node_ids 中的状态
        removed = []
        for node_id in list(status_map.keys()):
            if node_id not in node_ids:
                del status_map[node_id]
                removed.append(node_id)

        if removed:
            self.save(status_map)
            print(f"[StatusStorage] Removed {len(removed)} stale statuses")


# 便捷函数
def load_status(project_path: str) -> dict[str, str]:
    """加载项目的 status.json"""
    return StatusStorage(project_path).load()


def save_status(project_path: str, status_map: dict[str, str]):
    """保存项目的 status.json"""
    StatusStorage(project_path).save(status_map)


def update_node_status(project_path: str, node_id: str, status: str) -> bool:
    """更新单个节点的状态"""
    return StatusStorage(project_path).update(node_id, status)
