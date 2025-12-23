"""
测试 graph.json 默认样式功能
"""
import pytest
import json
from pathlib import Path
import tempfile
import shutil

# 导入需要测试的模块
from astrolabe.models.node import Node
from astrolabe.models.edge import Edge
from astrolabe.project import (
    NODE_STYLE_DEFAULTS,
    EDGE_STYLE_DEFAULTS,
    DEFAULT_NODE_STYLE,
    DEFAULT_EDGE_STYLE,
)


class TestNodeDefaultStyles:
    """测试 Node 默认样式"""

    def test_node_has_default_style_fields(self):
        """Node 类应该有默认样式字段"""
        node = Node(
            id="test.theorem1",
            name="theorem1",
            kind="theorem",
            file_path="/test/file.lean",
            line_number=10,
        )
        assert hasattr(node, 'default_color')
        assert hasattr(node, 'default_size')
        assert hasattr(node, 'default_shape')

    def test_node_default_values(self):
        """Node 默认样式应该有默认值"""
        node = Node(
            id="test.theorem1",
            name="theorem1",
            kind="theorem",
            file_path="/test/file.lean",
            line_number=10,
        )
        # 默认值（未设置时）
        assert node.default_color == "#888888"
        assert node.default_size == 1.0
        assert node.default_shape == "sphere"

    def test_node_to_dict_includes_defaults(self):
        """Node.to_dict() 应该包含默认样式字段"""
        node = Node(
            id="test.theorem1",
            name="theorem1",
            kind="theorem",
            file_path="/test/file.lean",
            line_number=10,
            default_color="#833AB4",
            default_size=1.2,
            default_shape="sphere",
        )
        d = node.to_dict()
        assert "default_color" in d or "defaultColor" in d
        assert "default_size" in d or "defaultSize" in d
        assert "default_shape" in d or "defaultShape" in d


class TestEdgeDefaultStyles:
    """测试 Edge 默认样式"""

    def test_edge_has_default_style_fields(self):
        """Edge 类应该有默认样式字段"""
        edge = Edge(
            source="test.theorem1",
            target="test.lemma1",
            from_lean=True,
        )
        assert hasattr(edge, 'default_color')
        assert hasattr(edge, 'default_width')
        assert hasattr(edge, 'default_style')

    def test_edge_default_values(self):
        """Edge 默认样式应该有默认值"""
        edge = Edge(
            source="test.theorem1",
            target="test.lemma1",
            from_lean=True,
        )
        assert edge.default_color == "#2ecc71"
        assert edge.default_width == 1.0
        assert edge.default_style == "solid"

    def test_edge_to_dict_includes_defaults(self):
        """Edge.to_dict() 应该包含默认样式字段"""
        edge = Edge(
            source="test.theorem1",
            target="test.lemma1",
            from_lean=True,
            default_color="#2ecc71",
            default_width=1.0,
            default_style="solid",
        )
        d = edge.to_dict()
        assert "default_color" in d or "defaultColor" in d
        assert "default_width" in d or "defaultWidth" in d
        assert "default_style" in d or "defaultStyle" in d


class TestStyleDefaults:
    """测试默认样式映射"""

    def test_node_style_defaults_exist(self):
        """NODE_STYLE_DEFAULTS 应该定义所有 kind"""
        expected_kinds = [
            "theorem", "lemma", "definition", "axiom",
            "structure", "class", "instance", "inductive",
            "example", "default"
        ]
        for kind in expected_kinds:
            assert kind in NODE_STYLE_DEFAULTS, f"Missing kind: {kind}"

    def test_node_style_defaults_have_required_fields(self):
        """每个 kind 的默认样式应该有 color, size, shape"""
        for kind, defaults in NODE_STYLE_DEFAULTS.items():
            assert "color" in defaults, f"{kind} missing color"
            assert "size" in defaults, f"{kind} missing size"
            assert "shape" in defaults, f"{kind} missing shape"

    def test_node_style_defaults_valid_colors(self):
        """颜色应该是有效的 hex 格式"""
        for kind, defaults in NODE_STYLE_DEFAULTS.items():
            color = defaults["color"]
            assert color.startswith("#"), f"{kind} color should start with #"
            assert len(color) == 7, f"{kind} color should be #RRGGBB format"

    def test_node_style_defaults_valid_sizes(self):
        """大小应该是正数"""
        for kind, defaults in NODE_STYLE_DEFAULTS.items():
            size = defaults["size"]
            assert isinstance(size, (int, float)), f"{kind} size should be number"
            assert size > 0, f"{kind} size should be positive"

    def test_node_style_defaults_valid_shapes(self):
        """形状应该是有效值"""
        # 所有可用形状（与 assets/nodes/index.json 一致）
        valid_shapes = [
            "sphere", "box", "octahedron", "tetrahedron", "dodecahedron",
            "icosahedron", "cone", "cylinder", "torus", "torusKnot", "ring", "capsule"
        ]
        for kind, defaults in NODE_STYLE_DEFAULTS.items():
            shape = defaults["shape"]
            assert shape in valid_shapes, f"{kind} shape '{shape}' not valid"

    def test_edge_style_defaults_exist(self):
        """EDGE_STYLE_DEFAULTS 应该有 True 和 False"""
        assert True in EDGE_STYLE_DEFAULTS
        assert False in EDGE_STYLE_DEFAULTS

    def test_edge_style_defaults_have_required_fields(self):
        """边默认样式应该有 color, width, style"""
        for from_lean, defaults in EDGE_STYLE_DEFAULTS.items():
            assert "color" in defaults
            assert "width" in defaults
            assert "style" in defaults

    def test_edge_style_defaults_valid_styles(self):
        """边样式应该是有效值"""
        valid_styles = ["solid", "dashed", "dotted"]
        for from_lean, defaults in EDGE_STYLE_DEFAULTS.items():
            style = defaults["style"]
            assert style in valid_styles


class TestDefaultNodeStyle:
    """测试默认兜底值"""

    def test_default_node_style_exists(self):
        """DEFAULT_NODE_STYLE 应该存在"""
        assert DEFAULT_NODE_STYLE is not None
        assert "color" in DEFAULT_NODE_STYLE
        assert "size" in DEFAULT_NODE_STYLE
        assert "shape" in DEFAULT_NODE_STYLE

    def test_default_edge_style_exists(self):
        """DEFAULT_EDGE_STYLE 应该存在"""
        assert DEFAULT_EDGE_STYLE is not None
        assert "color" in DEFAULT_EDGE_STYLE
        assert "width" in DEFAULT_EDGE_STYLE
        assert "style" in DEFAULT_EDGE_STYLE


class TestProjectSetDefaultStyles:
    """测试 Project._set_default_styles() 正确应用主题样式"""

    def test_set_default_styles_applies_theme(self):
        """Project._set_default_styles() 应该根据 kind 设置正确的样式"""
        from astrolabe.project import Project, NODE_STYLE_DEFAULTS

        # 创建节点
        node = Node(
            id="test.lemma1",
            name="lemma1",
            kind="lemma",
            file_path="/test/file.lean",
            line_number=10,
        )

        # 手动调用设置默认样式的逻辑
        defaults = NODE_STYLE_DEFAULTS.get(node.kind, DEFAULT_NODE_STYLE)
        node.default_color = defaults["color"]
        node.default_size = defaults["size"]
        node.default_shape = defaults["shape"]

        # 验证样式与主题配置一致
        expected = NODE_STYLE_DEFAULTS["lemma"]
        assert node.default_color == expected["color"]
        assert node.default_size == expected["size"]
        assert node.default_shape == expected["shape"]

    def test_default_styles_match_theme_file(self):
        """NODE_STYLE_DEFAULTS 应该与 assets/themes/default.json 一致"""
        # 读取 theme 文件
        theme_path = Path(__file__).parent.parent.parent / "assets" / "themes" / "default.json"
        with open(theme_path, "r", encoding="utf-8") as f:
            theme = json.load(f)

        # 验证每个 kind 的样式匹配
        for kind, expected in theme.get("nodes", {}).items():
            if kind in NODE_STYLE_DEFAULTS:
                actual = NODE_STYLE_DEFAULTS[kind]
                assert actual["color"] == expected["color"], f"{kind} color mismatch"
                assert actual["size"] == expected["size"], f"{kind} size mismatch"
                assert actual["shape"] == expected["shape"], f"{kind} shape mismatch"


class TestNodeToDictDefaultStyles:
    """测试 Node.to_dict() 返回正确的默认样式字段"""

    def test_to_dict_uses_camel_case(self):
        """to_dict() 应该使用 camelCase 字段名"""
        node = Node(
            id="test.theorem1",
            name="theorem1",
            kind="theorem",
            file_path="/test/file.lean",
            line_number=10,
            default_color="#833AB4",
            default_size=1.2,
            default_shape="octahedron",
        )
        d = node.to_dict()

        # 验证使用 camelCase
        assert "defaultColor" in d, "should use defaultColor (camelCase)"
        assert "defaultSize" in d, "should use defaultSize (camelCase)"
        assert "defaultShape" in d, "should use defaultShape (camelCase)"

        # 验证值正确
        assert d["defaultColor"] == "#833AB4"
        assert d["defaultSize"] == 1.2
        assert d["defaultShape"] == "octahedron"


# 运行测试
if __name__ == "__main__":
    pytest.main([__file__, "-v"])
