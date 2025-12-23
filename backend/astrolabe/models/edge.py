from dataclasses import dataclass, field
from typing import Optional


@dataclass
class EdgeMeta:
    """
    用户通过 UI 编辑的边属性，存在 .astrolabe/meta.json 的 edges 命名空间
    """

    width: Optional[float] = None
    color: Optional[str] = None
    style: Optional[str] = None  # solid, dashed, dotted, wavy
    effect: Optional[str] = None
    notes: Optional[str] = None

    def to_dict(self) -> dict:
        """只输出非空字段"""
        result = {}
        if self.width is not None:
            result["width"] = self.width
        if self.color:
            result["color"] = self.color
        if self.style:
            result["style"] = self.style
        if self.effect:
            result["effect"] = self.effect
        if self.notes:
            result["notes"] = self.notes
        return result

    @classmethod
    def from_dict(cls, data: dict) -> "EdgeMeta":
        """从 dict 创建 EdgeMeta"""
        return cls(
            width=data.get("width"),
            color=data.get("color"),
            style=data.get("style"),
            effect=data.get("effect"),
            notes=data.get("notes"),
        )


@dataclass
class Edge:
    """
    Astrolabe 边

    表示节点之间的依赖关系（全部来自 Lean LSP 分析）
    """

    source: str
    target: str
    from_lean: bool = True
    visible: bool = True

    # === 默认样式（根据 from_lean 设置）===
    # 绿色，与 proven 节点的绿色环保持一致，表示代码中真实存在的依赖
    default_color: str = "#2ecc71"
    default_width: float = 1.0
    default_style: str = "solid"  # solid, dashed, dotted

    # 来自 .astrolabe/meta.json（用户可编辑）
    meta: EdgeMeta = field(default_factory=EdgeMeta)

    @property
    def id(self) -> str:
        return f"{self.source}->{self.target}"

    def to_dict(self) -> dict:
        """序列化给前端"""
        return {
            "id": self.id,
            "source": self.source,
            "target": self.target,
            "fromLean": self.from_lean,
            "visible": self.visible,
            "defaultColor": self.default_color,
            "defaultWidth": self.default_width,
            "defaultStyle": self.default_style,
            "meta": self.meta.to_dict(),
        }
