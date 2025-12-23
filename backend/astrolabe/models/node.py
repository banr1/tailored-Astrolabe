from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class ProofStatus(Enum):
    PROVEN = "proven"
    SORRY = "sorry"
    ERROR = "error"
    UNKNOWN = "unknown"


@dataclass
class NodeMeta:
    """用户通过 UI 编辑的属性，存在 .astrolabe/meta.json"""

    # 显示
    label: Optional[str] = None
    color: Optional[str] = None
    size: Optional[float] = None
    shape: Optional[str] = None
    effect: Optional[str] = None

    # 位置相关（pinned 仍保留，因为它是节点属性，不是位置数据）
    # 注意：实际位置数据存储在 canvas.json 中，不在 meta.json
    pinned: bool = False

    # 内容
    notes: Optional[str] = None
    tags: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        """只输出非空字段"""
        result = {}
        if self.label:
            result["label"] = self.label
        if self.color:
            result["color"] = self.color
        if self.size is not None:
            result["size"] = self.size
        if self.shape:
            result["shape"] = self.shape
        if self.effect:
            result["effect"] = self.effect
        if self.pinned:
            result["pinned"] = self.pinned
        if self.notes:
            result["notes"] = self.notes
        if self.tags:
            result["tags"] = self.tags
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "NodeMeta":
        """从 dict 创建 NodeMeta

        注意：为向后兼容，会忽略旧的 texStatement/texProof 字段
        """
        return cls(
            label=data.get("label"),
            color=data.get("color"),
            size=data.get("size"),
            shape=data.get("shape"),
            effect=data.get("effect"),
            pinned=data.get("pinned", False),
            notes=data.get("notes"),
            tags=data.get("tags", []),
        )


@dataclass
class Node:
    """
    Astrolabe 节点

    数据来源：
    - Lean 文件（通过 .ilean 解析）：id, name, kind, file_path, line_number, status, references
    - .astrolabe/meta.json（用户编辑）：meta

    注意：源码内容通过 readFile API 按需获取，不存储在节点中
    """

    # === 来自 Lean（真理源，只读）===
    id: str
    name: str
    kind: str  # theorem, def, lemma, structure...
    file_path: str
    line_number: int
    status: ProofStatus = ProofStatus.UNKNOWN
    references: list[str] = field(default_factory=list)

    # === 统计字段（计算得出）===
    depends_on_count: int = 0  # 该节点依赖了多少个节点
    used_by_count: int = 0     # 该节点被多少个节点引用
    depth: int = 0             # 依赖链深度（0=叶子节点）

    # === 默认样式（根据 kind 设置）===
    default_color: str = "#888888"
    default_size: float = 1.0
    default_shape: str = "sphere"

    # === 内部使用（不序列化）===
    _full_content: str = ""  # 完整内容，用于依赖分析和 sorry 检测

    # === 来自 .astrolabe/meta.json（用户可编辑）===
    meta: NodeMeta = field(default_factory=NodeMeta)

    def to_dict(self) -> dict:
        """序列化给前端"""
        result = {
            "id": self.id,
            "name": self.name,
            "kind": self.kind,
            "filePath": self.file_path,
            "lineNumber": self.line_number,
            "status": self.status.value,
            "references": self.references,
            "dependsOnCount": self.depends_on_count,
            "usedByCount": self.used_by_count,
            "depth": self.depth,
            "defaultColor": self.default_color,
            "defaultSize": self.default_size,
            "defaultShape": self.default_shape,
            "meta": self.meta.to_dict(),
        }
        return result
