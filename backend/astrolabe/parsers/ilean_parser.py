"""
Lean 4 .ilean Cache Parser

从 .lake/build/lib/lean/*.ilean 文件读取声明信息。
.ilean 是 Lean 编译生成的 JSON 索引文件，包含：
- directImports: 直接依赖的模块
- module: 模块名
- references: 所有声明的定义和使用位置

这比正则表达式解析更快、更准确。
"""

import json
import re
import logging
from pathlib import Path
from typing import Optional

from ..models.node import Node, NodeMeta, ProofStatus

logger = logging.getLogger(__name__)

# sorry 检测正则：匹配独立的 sorry 关键字，排除注释
SORRY_PATTERN = re.compile(r'\bsorry\b')
# 行注释
LINE_COMMENT = re.compile(r'--.*$', re.MULTILINE)
# 块注释
BLOCK_COMMENT = re.compile(r'/-.*?-/', re.DOTALL)


def parse_ilean_file(
    ilean_path: Path,
    project_root: Path,
    lazy_content: bool = False
) -> tuple[list[Node], list[str], dict]:
    """
    解析单个 .ilean 文件

    Args:
        ilean_path: .ilean 文件路径
        project_root: 项目根目录（用于定位源文件）
        lazy_content: 如果为 True，不读取源码内容（延迟加载）

    Returns:
        (nodes, imports, usage_map)
        - nodes: 节点列表
        - imports: 导入的模块列表
        - usage_map: {decl_full_name: [used_by_locations...]} 用于构建边
    """
    try:
        with open(ilean_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
    except (json.JSONDecodeError, FileNotFoundError) as e:
        print(f"[ilean] Error reading {ilean_path}: {e}")
        return [], [], {}

    module_name = data.get("module", "")
    direct_imports = data.get("directImports", [])
    references = data.get("references", {})

    # 提取 imports（只取模块名）
    imports = []
    for imp in direct_imports:
        if isinstance(imp, list) and len(imp) > 0:
            imports.append(imp[0])
        elif isinstance(imp, str):
            imports.append(imp)

    # 找到对应的 .lean 源文件
    source_file = find_source_file(module_name, project_root)

    # 从 references 中提取本模块定义的声明和使用信息
    nodes = []
    local_definitions = {}  # name -> definition info
    usage_map = {}  # full_name -> [(使用位置行号, 使用者声明名), ...]

    for ref_key, ref_data in references.items():
        # 解析 ref_key 获取声明信息
        # 格式: {"c":{"m":"Module.Name","n":"decl_name"}}
        try:
            ref_info = json.loads(ref_key)
            if "c" not in ref_info:
                continue

            decl_module = ref_info["c"].get("m", "")
            decl_name = ref_info["c"].get("n", "")
            full_name = f"{decl_module}.{decl_name}"

            definition = ref_data.get("definition")
            usages = ref_data.get("usages", [])

            # 如果是本模块的声明，记录节点信息
            if definition is not None and decl_module == module_name:
                local_definitions[decl_name] = {
                    "definition": definition,
                    "usages": usages,
                    "full_name": full_name,
                }

            # 记录使用信息（用于构建边）
            # usages 格式: [[line, col, ...], ...]
            # 有些 usage 包含使用者信息: [line, col, end_line, end_col, user_name, ...]
            if usages:
                usage_map[full_name] = []
                for usage in usages:
                    if len(usage) >= 5:
                        # 包含使用者名称
                        user_name = usage[4]
                        usage_map[full_name].append({
                            "line": usage[0],
                            "user": user_name,
                            "user_module": module_name,
                        })
                    elif len(usage) >= 2:
                        # 只有位置，需要后续推断
                        usage_map[full_name].append({
                            "line": usage[0],
                            "user": None,
                            "user_module": module_name,
                        })

        except json.JSONDecodeError:
            continue

    # 读取源文件内容（用于获取声明体和检测 sorry）
    # 如果 lazy_content=True，跳过源码读取
    source_content = ""
    source_lines = []

    if not lazy_content and source_file and source_file.exists():
        try:
            source_content = source_file.read_text(encoding="utf-8")
            source_lines = source_content.split("\n")
        except Exception:
            pass

    # 创建节点
    for name, info in local_definitions.items():
        definition = info["definition"]

        # definition 格式: [line, col, end_line, end_col, ...] 或 [line, col, end_line, end_col]
        # 注意：这只是名字的位置范围，不是整个声明
        if len(definition) >= 4:
            line_start = definition[0]  # 0-indexed
        else:
            continue

        if lazy_content:
            # 延迟加载模式：不读取内容，状态设为 unknown
            content = ""
            has_sorry = False
            kind = "unknown"  # 稍后通过 API 获取时再推断
        else:
            # 从行首开始提取整个声明（直到下一个顶层声明或文件结尾）
            content = extract_full_declaration(source_lines, line_start)
            # 检测 sorry（排除注释）
            has_sorry = detect_sorry(content)
            # 推断声明类型
            kind = infer_kind(content)

        node = Node(
            id=info["full_name"],
            name=name,
            kind=kind,
            file_path=str(source_file) if source_file else "",
            line_number=line_start + 1,  # 转为 1-indexed
            status=ProofStatus.SORRY if has_sorry else (ProofStatus.UNKNOWN if lazy_content else ProofStatus.PROVEN),
            references=[],  # 稍后从 usages 构建
            _full_content=content if content else "",  # 内部使用，用于依赖分析
        )
        nodes.append(node)

    return nodes, imports, usage_map


def find_source_file(module_name: str, project_root: Path) -> Optional[Path]:
    """
    根据模块名找到对应的 .lean 源文件

    例如: RamanujanNagell.Basic -> RamanujanNagell/Basic.lean
    """
    if not module_name:
        return None

    # 模块名转路径
    relative_path = module_name.replace(".", "/") + ".lean"

    # 尝试几个可能的位置
    candidates = [
        project_root / relative_path,
        project_root / "src" / relative_path,
    ]

    for candidate in candidates:
        if candidate.exists():
            return candidate

    return None


def extract_content(lines: list[str], line_start: int, col_start: int,
                   line_end: int, col_end: int) -> str:
    """
    从源码行中提取指定范围的内容

    注意：行号从 0 开始（ilean 格式）
    """
    if not lines:
        return ""

    # 确保行号在范围内
    if line_start >= len(lines) or line_end >= len(lines):
        return ""

    if line_start == line_end:
        return lines[line_start][col_start:col_end]

    result = []
    for i in range(line_start, min(line_end + 1, len(lines))):
        if i == line_start:
            result.append(lines[i][col_start:])
        elif i == line_end:
            result.append(lines[i][:col_end])
        else:
            result.append(lines[i])

    return "\n".join(result)


# 顶层声明关键字
DECL_KEYWORDS = {
    "theorem", "lemma", "def", "definition", "structure", "class",
    "instance", "axiom", "abbrev", "example", "inductive", "opaque"
}


def detect_sorry(content: str) -> bool:
    """
    检测内容中是否有 sorry（排除注释中的）

    Args:
        content: Lean 代码内容

    Returns:
        True 如果有 sorry
    """
    if not content:
        return False

    # 移除注释
    content_clean = BLOCK_COMMENT.sub("", content)
    content_clean = LINE_COMMENT.sub("", content_clean)

    # 检测 sorry
    return bool(SORRY_PATTERN.search(content_clean))


def find_declaration_start(lines: list[str], line_hint: int) -> int:
    """
    从 .ilean 提供的行号向上搜索，找到声明关键字所在的实际行

    .ilean 提供的 definition 位置可能是声明内部的某个位置，
    需要向上搜索找到 theorem/lemma/def 等关键字所在的行

    Args:
        lines: 源文件所有行
        line_hint: .ilean 提供的行号（0-indexed）

    Returns:
        声明关键字所在的行号（0-indexed）
    """
    if not lines or line_hint >= len(lines):
        return line_hint

    # 从 line_hint 向上搜索，最多 10 行
    search_start = max(0, line_hint - 10)
    for i in range(line_hint, search_start - 1, -1):
        line = lines[i]
        stripped = line.lstrip()
        first_word = stripped.split()[0] if stripped.split() else ""
        if first_word in DECL_KEYWORDS:
            return i

    # 如果没找到，返回原始行号
    return line_hint


def extract_full_declaration(lines: list[str], line_start: int) -> str:
    """
    从起始行提取完整声明内容

    首先向上搜索找到声明关键字，然后从那里开始提取，
    一直到遇到下一个顶层声明或文件结尾

    Args:
        lines: 源文件所有行
        line_start: 起始行号（0-indexed），来自 .ilean

    Returns:
        完整声明内容
    """
    if not lines or line_start >= len(lines):
        return ""

    # 向上搜索找到声明关键字的实际位置
    actual_start = find_declaration_start(lines, line_start)

    result = []

    for i in range(actual_start, len(lines)):
        line = lines[i]

        # 跳过起始行之后，如果遇到新的顶层声明就停止
        if i > actual_start:
            stripped = line.lstrip()
            first_word = stripped.split()[0] if stripped.split() else ""
            if first_word in DECL_KEYWORDS:
                break

        result.append(line)

    return "\n".join(result).strip()


def infer_kind(content: str) -> str:
    """从内容推断声明类型"""
    content_lower = content.strip().lower()

    if content_lower.startswith("theorem"):
        return "theorem"
    elif content_lower.startswith("lemma"):
        return "lemma"
    elif content_lower.startswith("def ") or content_lower.startswith("definition"):
        return "definition"
    elif content_lower.startswith("structure"):
        return "structure"
    elif content_lower.startswith("class"):
        return "class"
    elif content_lower.startswith("instance"):
        return "instance"
    elif content_lower.startswith("axiom"):
        return "axiom"
    elif content_lower.startswith("inductive"):
        return "inductive"
    elif content_lower.startswith("abbrev"):
        return "definition"
    elif content_lower.startswith("example"):
        return "example"
    elif content_lower.startswith("opaque"):
        return "opaque"
    else:
        return "definition"


def get_project_name(project_root: Path) -> str:
    """
    从 lakefile.lean 或 lakefile.toml 获取项目名称

    Args:
        project_root: 项目根目录

    Returns:
        项目名称（Lake 包名）
    """
    # 尝试从 lakefile.lean 读取
    lakefile_lean = project_root / "lakefile.lean"
    if lakefile_lean.exists():
        try:
            content = lakefile_lean.read_text(encoding="utf-8")
            # 匹配 lean_lib 或 lean_exe 定义的名称
            # 例如: lean_lib StrongPNT 或 @[default_target] lean_lib StrongPNT
            import re
            match = re.search(r'lean_lib\s+(\w+)', content)
            if match:
                return match.group(1)
            # 或者 package 名称
            match = re.search(r'package\s+(\w+)', content)
            if match:
                return match.group(1)
        except Exception:
            pass

    # 尝试从 lakefile.toml 读取
    lakefile_toml = project_root / "lakefile.toml"
    if lakefile_toml.exists():
        try:
            content = lakefile_toml.read_text(encoding="utf-8")
            import re
            # 匹配 [[lean_lib]] name = "..." 或 name = "..."
            match = re.search(r'\[\[lean_lib\]\][^\[]*name\s*=\s*["\'](\w+)["\']', content, re.DOTALL)
            if match:
                return match.group(1)
            # 或者 [package] name = "..."
            match = re.search(r'\[package\][^\[]*name\s*=\s*["\'](\w+)["\']', content, re.DOTALL)
            if match:
                return match.group(1)
        except Exception:
            pass

    # 回退：使用目录名
    return project_root.name


def parse_project_from_cache(
    project_root: Path,
    lazy_content: bool = False
) -> tuple[list[Node], list]:
    """
    从 .lake/build 缓存解析整个项目

    只扫描项目自己的 .ilean 文件，排除依赖库：
    - .lake/packages/*  排除
    - .lake/build/lib/lean/Mathlib/  排除
    - 只扫描 .lake/build/lib/lean/{项目名}/

    Args:
        project_root: 项目根目录
        lazy_content: 如果为 True，不读取源码内容（延迟加载）

    Returns:
        (nodes, edges)
        - nodes: 所有声明节点
        - edges: Edge 对象列表
    """
    from ..models import Edge  # 避免循环导入

    lake_build = project_root / ".lake" / "build" / "lib" / "lean"

    if not lake_build.exists():
        print(f"[ilean] No build cache found at {lake_build}")
        return [], []

    # 获取项目名称
    project_name = get_project_name(project_root)
    print(f"[ilean] Project name: {project_name}")

    # 只扫描项目自己的 .ilean 文件
    project_ilean_dir = lake_build / project_name

    if not project_ilean_dir.exists():
        # 如果没有找到项目目录，尝试直接在 lake_build 下查找与项目名匹配的 .ilean
        print(f"[ilean] Project dir not found at {project_ilean_dir}, searching in {lake_build}")
        # 列出 lake_build 下的所有目录，排除已知的依赖库
        excluded_dirs = {
            "Mathlib", "Batteries", "Aesop", "ProofWidgets", "Qq", "ImportGraph",
            "Lean", "Lake", "Init", "Std", "LeanSearchClient", "Plausible",
            "PrimeNumberTheoremAnd", "EulerProducts", "NumberTheory"
        }
        ilean_files = []
        for subdir in lake_build.iterdir():
            if subdir.is_dir() and subdir.name not in excluded_dirs:
                ilean_files.extend(subdir.rglob("*.ilean"))
                print(f"[ilean] Including directory: {subdir.name}")
    else:
        ilean_files = list(project_ilean_dir.rglob("*.ilean"))

    print(f"[ilean] Found {len(ilean_files)} project .ilean files (excluding dependencies)")

    # 只显示主要声明类型，排除辅助定义以提高性能
    # 包含所有 Lean 4 主要声明类型
    MAIN_KINDS = {
        "theorem", "lemma", "axiom", "definition",
        "structure", "class", "instance", "inductive", "example"
    }

    all_nodes = []
    all_usage_maps = {}  # 合并所有文件的 usage_map
    node_by_name = {}  # full_name -> node
    node_by_line = {}  # (module, line) -> node  用于从行号推断使用者

    for ilean_file in ilean_files:
        nodes, imports, usage_map = parse_ilean_file(ilean_file, project_root, lazy_content=lazy_content)

        # 获取模块名
        relative = ilean_file.relative_to(lake_build)
        if len(relative.parts) > 1:
            module_name = ".".join(p.replace(".ilean", "") for p in relative.parts)
        else:
            module_name = relative.stem

        # 过滤：只保留 theorem 和 lemma
        filtered_nodes = [n for n in nodes if n.kind in MAIN_KINDS]

        for node in filtered_nodes:
            all_nodes.append(node)
            node_by_name[node.id] = node
            # 记录行号到节点的映射
            node_by_line[(module_name, node.line_number)] = node

        # 合并 usage_map
        for target_name, usages in usage_map.items():
            if target_name not in all_usage_maps:
                all_usage_maps[target_name] = []
            all_usage_maps[target_name].extend(usages)

        print(f"[ilean] Parsed {ilean_file.name}: {len(filtered_nodes)}/{len(nodes)} theorems/lemmas")

    # 构建边（从 usage_map）
    # usage_map 记录了每个声明被哪些位置使用
    # 我们需要找出使用位置属于哪个声明，从而构建 source -> target 的边
    edges = []
    seen_edges = set()  # 去重

    # 构建行号范围索引：每个节点覆盖从它的行到下一个节点的行
    # 用于从使用行号推断使用者
    node_ranges = {}  # module -> [(start_line, end_line, node_id), ...]
    for node in all_nodes:
        # 从 node.id 提取模块名
        parts = node.id.rsplit(".", 1)
        if len(parts) == 2:
            mod = parts[0]
        else:
            mod = ""

        if mod not in node_ranges:
            node_ranges[mod] = []
        node_ranges[mod].append((node.line_number, node.id))

    # 按行号排序并计算范围
    for mod in node_ranges:
        node_ranges[mod].sort(key=lambda x: x[0])

    def find_node_at_line(module: str, line: int) -> Optional[str]:
        """根据行号找到所属的节点"""
        if module not in node_ranges:
            return None
        ranges = node_ranges[module]
        # 二分查找或线性查找
        for i, (start_line, node_id) in enumerate(ranges):
            # 如果在这个节点之后，下一个节点之前
            if line >= start_line:
                if i + 1 < len(ranges):
                    if line < ranges[i + 1][0]:
                        return node_id
                else:
                    return node_id
        return None

    # 从 usage_map 构建边
    for target_id, usages in all_usage_maps.items():
        # 只处理本项目的声明
        if target_id not in node_by_name:
            continue

        for usage in usages:
            user_module = usage.get("user_module", "")
            user_name = usage.get("user")
            usage_line = usage.get("line", 0) + 1  # 转为 1-indexed

            if user_name:
                # 有明确的使用者名称
                source_id = f"{user_module}.{user_name}"
            else:
                # 从行号推断使用者
                source_id = find_node_at_line(user_module, usage_line)

            if source_id and source_id in node_by_name:
                # source 使用了 target，所以边是 source -> target
                edge_key = (source_id, target_id)
                if edge_key not in seen_edges and source_id != target_id:
                    seen_edges.add(edge_key)
                    edges.append(Edge(
                        source=source_id,
                        target=target_id,
                        from_lean=True,
                    ))

    print(f"[ilean] Built {len(edges)} edges from cache")

    return all_nodes, edges
