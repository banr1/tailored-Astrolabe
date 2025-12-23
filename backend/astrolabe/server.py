"""
Astrolabe API Server

FastAPI 服务器，提供：
- 项目数据 API
- 节点 meta 更新 API
- WebSocket 文件变化通知
"""

from typing import Optional, AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path
import asyncio
import json
import time

from fastapi import FastAPI, HTTPException, Query, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from watchfiles import awatch

from .project import Project
from .graph_cache import GraphCache
from .canvas import CanvasStore, CanvasData
from .status_storage import StatusStorage
from .lsp import LeanLSPClient


# 项目缓存
_projects: dict[str, Project] = {}

# LSP 客户端缓存
_lsp_clients: dict[str, LeanLSPClient] = {}

# WebSocket 连接（用于通知状态更新）
_status_websockets: dict[str, list[WebSocket]] = {}


def get_project(path: str) -> Project:
    """获取或创建 Project 实例"""
    if path not in _projects:
        _projects[path] = Project(path)
    return _projects[path]


def should_watch_file(change_type, file_path: str) -> bool:
    """检查是否应该监听该文件（.ilean, meta.json, .lean）"""
    # 监听 .ilean 文件（Lean 编译产物）、meta.json（用户自定义数据）、.lean 文件（源代码，用于 LSP）
    return (
        file_path.endswith(".ilean") or
        file_path.endswith("meta.json") or
        file_path.endswith(".lean")
    )


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理"""
    yield
    # 清理：停止所有文件监听
    for project in _projects.values():
        await project.stop_watching()
    # 清理：停止所有 LSP 客户端
    for client in _lsp_clients.values():
        await client.stop()


app = FastAPI(
    title="Astrolabe API",
    description="Lean 4 形式化项目依赖图可视化工具",
    version="0.1.5",
    lifespan=lifespan,
)

# CORS 配置（开发环境允许所有来源）
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ============================================
# Pydantic Models
# ============================================


class NodeMetaUpdate(BaseModel):
    """节点 meta 更新请求"""

    label: Optional[str] = None
    color: Optional[str] = None
    size: Optional[float] = None
    shape: Optional[str] = None
    effect: Optional[str] = None
    position: Optional[list[float]] = None
    pinned: Optional[bool] = None
    notes: Optional[str] = None
    tags: Optional[list[str]] = None


class EdgeMetaUpdate(BaseModel):
    """边 meta 更新请求"""

    width: Optional[float] = None
    color: Optional[str] = None
    style: Optional[str] = None  # solid, dashed, dotted, wavy
    effect: Optional[str] = None
    notes: Optional[str] = None


class ProjectLoadRequest(BaseModel):
    """项目加载请求"""

    path: str


class PositionsUpdateRequest(BaseModel):
    """节点位置更新请求"""

    path: str
    positions: dict[str, dict]  # {node_id: {x, y, z}} - 3D positions


class CanvasSaveRequest(BaseModel):
    """画布保存请求"""

    path: str
    visible_nodes: list[str] = []
    positions: dict[str, dict] = {}


class CanvasAddNodeRequest(BaseModel):
    """添加节点到画布"""

    path: str
    node_id: str


class CanvasAddNodesRequest(BaseModel):
    """批量添加节点到画布"""

    path: str
    node_ids: list[str]


class ViewportUpdateRequest(BaseModel):
    """视图状态更新请求"""

    path: str
    camera_position: Optional[list[float]] = None
    camera_target: Optional[list[float]] = None
    zoom: Optional[float] = None
    selected_node_id: Optional[str] = None
    selected_edge_id: Optional[str] = None


class MacrosUpdateRequest(BaseModel):
    """LaTeX 宏更新请求"""

    path: str
    macros: dict[str, str]  # { "\\RR": "\\mathbb{R}", ... }


class UserNodeRequest(BaseModel):
    """添加 User 节点的请求"""

    path: str
    node_id: Optional[str] = None  # 可选，不提供则自动生成 user-{timestamp}
    name: str
    kind: str = "custom"
    references: list[str] = []
    color: Optional[str] = None
    size: Optional[float] = None
    shape: Optional[str] = None
    effect: Optional[str] = None
    notes: Optional[str] = None


class UserNodeUpdateRequest(BaseModel):
    """更新 User 节点的请求"""

    path: str
    name: Optional[str] = None
    kind: Optional[str] = None
    references: Optional[list[str]] = None
    color: Optional[str] = None
    size: Optional[float] = None
    shape: Optional[str] = None
    effect: Optional[str] = None
    notes: Optional[str] = None
    visible: Optional[bool] = None


class UserEdgeRequest(BaseModel):
    """添加 User 边的请求"""

    path: str
    source: str
    target: str
    color: Optional[str] = None
    width: Optional[float] = None
    style: Optional[str] = None
    effect: Optional[str] = None
    notes: Optional[str] = None


# ============================================
# API Endpoints
# ============================================


@app.get("/api/health")
async def health():
    """健康检查"""
    return {"status": "ok", "version": "0.1.5"}


@app.post("/api/project/load")
async def load_project(request: ProjectLoadRequest):
    """
    加载项目

    1. 解析 Lean 文件
    2. 加载 .astrolabe/meta.json
    3. 返回完整项目数据
    """
    project = get_project(request.path)
    await project.load()
    return project.to_json()


@app.get("/api/project")
async def get_project_data(path: str = Query(..., description="项目路径")):
    """获取项目数据（需要先 load）"""
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")
    return _projects[path].to_json()


@app.get("/api/project/node/{node_id}")
async def get_node(node_id: str, path: str = Query(..., description="项目路径")):
    """获取单个节点完整信息"""
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    project = _projects[path]
    node = project.get_node(node_id)
    if not node:
        raise HTTPException(404, f"Node not found: {node_id}")

    return node.to_dict()


@app.get("/api/file")
async def read_file(
    path: str = Query(..., description="文件绝对路径"),
    line: int = Query(1, description="目标行号（1-indexed）"),
    context: int = Query(20, description="上下文行数"),
):
    """
    读取文件内容（带上下文）

    简单的文件读取 API，直接传入文件路径和行号。

    Returns:
        {
            "content": "文件内容",
            "startLine": 起始行号,
            "endLine": 结束行号,
            "totalLines": 文件总行数
        }
    """
    file_path = Path(path)

    if not file_path.exists():
        raise HTTPException(404, f"File not found: {path}")

    try:
        content = file_path.read_text(encoding="utf-8")
        lines = content.split("\n")
        total_lines = len(lines)

        # 计算上下文范围
        start_line = max(1, line - context)
        end_line = min(total_lines, line + context)

        # 提取内容
        selected_lines = lines[start_line - 1 : end_line]
        selected_content = "\n".join(selected_lines)

        return {
            "content": selected_content,
            "startLine": start_line,
            "endLine": end_line,
            "totalLines": total_lines,
        }

    except Exception as e:
        raise HTTPException(500, f"Failed to read file: {e}")


@app.patch("/api/project/node/{node_id}/meta")
async def update_node_meta(
    node_id: str,
    updates: NodeMetaUpdate,
    path: str = Query(..., description="项目路径"),
):
    """
    更新节点的 meta 属性（颜色、大小、notes 等）

    只更新非 None 的字段（空字符串和 -1 会传递，表示删除）
    """
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    project = _projects[path]

    # 只更新非 None 的字段（空字符串和 -1 也传递，表示删除）
    update_dict = {}
    for key, value in updates.model_dump().items():
        if value is not None:
            update_dict[key] = value

    project.update_node_meta(node_id, update_dict)

    return {"status": "ok", "nodeId": node_id, "updated": list(update_dict.keys())}


@app.delete("/api/project/node/{node_id}/meta")
async def delete_node_meta(
    node_id: str, path: str = Query(..., description="项目路径")
):
    """删除节点的所有 meta"""
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    project = _projects[path]
    project.delete_node_meta(node_id)

    return {"status": "ok", "nodeId": node_id}


@app.patch("/api/project/edge/{edge_id:path}/meta")
async def update_edge_meta(
    edge_id: str,
    updates: EdgeMetaUpdate,
    path: str = Query(..., description="项目路径"),
):
    """
    更新边的 meta 属性（颜色、宽度、效果、notes 等）

    edge_id 格式为 "source->target"
    只更新非 None 的字段（空字符串和 -1 会传递，表示删除）
    """
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    project = _projects[path]

    # 只更新非 None 的字段（空字符串和 -1 也传递，表示删除）
    update_dict = {}
    for key, value in updates.model_dump().items():
        if value is not None:
            update_dict[key] = value

    project.update_edge_meta(edge_id, update_dict)

    return {"status": "ok", "edgeId": edge_id, "updated": list(update_dict.keys())}


@app.delete("/api/project/edge/{edge_id:path}/meta")
async def delete_edge_meta(
    edge_id: str, path: str = Query(..., description="项目路径")
):
    """删除边的所有 meta"""
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    project = _projects[path]
    project.delete_edge_meta(edge_id)

    return {"status": "ok", "edgeId": edge_id}


@app.post("/api/project/positions")
async def save_positions(request: PositionsUpdateRequest):
    """
    保存节点 3D 位置到 canvas.json

    用于保存前端计算的 Force3D 布局或用户拖拽后的位置。
    位置以增量方式合并，只更新请求中包含的节点。

    Request body:
        {
            "path": "/path/to/project",
            "positions": {
                "node_id_1": {"x": 100, "y": 200, "z": 50},
                "node_id_2": {"x": 300, "y": 400, "z": -30}
            }
        }
    """
    # 位置现在统一存储在 canvas.json 中
    store = CanvasStore(request.path)
    canvas = store.update_positions(request.positions)

    return {
        "status": "ok",
        "updated": len(request.positions),
        "positions": canvas.positions,
    }


@app.post("/api/project/refresh")
async def refresh_project(path: str = Query(..., description="项目路径")):
    """刷新项目（重新解析 Lean 文件）"""
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    project = _projects[path]
    await project.load()

    return {"status": "ok", "path": path, "stats": project.get_stats()}


@app.get("/api/project/stats")
async def get_project_stats(path: str = Query(..., description="项目路径")):
    """获取项目统计信息"""
    if path not in _projects:
        raise HTTPException(404, f"Project not loaded: {path}")

    return _projects[path].get_stats()


# ============================================
# 搜索 API
# ============================================


@app.get("/api/project/search")
async def search_nodes(
    path: str = Query(..., description="项目路径"),
    q: str = Query("", description="搜索关键词（空则返回所有）"),
    limit: int = Query(50, description="最大返回数量"),
):
    """
    搜索节点（按名称模糊匹配）

    搜索规则：
    1. 空查询返回所有节点（按名称排序）
    2. 不区分大小写
    3. 同时匹配 name 和 id
    4. 按匹配度排序（完全匹配 > 前缀匹配 > 包含匹配）
    """
    if path not in _projects:
        # 尝试加载项目
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    results = []
    q_lower = q.strip().lower()

    for node in project.nodes.values():
        name_lower = node.name.lower()
        id_lower = node.id.lower()

        # 计算匹配分数
        if not q_lower:
            # 空查询：返回所有节点
            score = 0
        elif name_lower == q_lower or id_lower == q_lower:
            score = 100  # 完全匹配
        elif name_lower.startswith(q_lower) or id_lower.startswith(q_lower):
            score = 50  # 前缀匹配
        elif q_lower in name_lower or q_lower in id_lower:
            score = 10  # 包含匹配
        else:
            continue  # 不匹配

        results.append({
            "id": node.id,
            "name": node.name,
            "kind": node.kind,
            "filePath": node.file_path,
            "lineNumber": node.line_number,
            "status": node.status.value,
            "dependsOnCount": node.depends_on_count,
            "usedByCount": node.used_by_count,
            "depth": node.depth,
            "score": score,
        })

    # 按分数排序（空查询时按名称排序），取前 limit 个
    if q_lower:
        results.sort(key=lambda x: (-x["score"], x["name"]))
    else:
        results.sort(key=lambda x: x["name"])
    results = results[:limit]

    # 移除 score 字段
    for r in results:
        del r["score"]

    return {"results": results, "total": len(results)}


# ============================================
# 依赖查询 API
# ============================================


@app.get("/api/project/node/{node_id}/deps")
async def get_node_deps(
    node_id: str,
    path: str = Query(..., description="项目路径"),
):
    """
    获取节点的依赖关系

    Returns:
        depends_on: 该节点依赖的节点（上游）
        used_by: 依赖该节点的节点（下游）
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    if node_id not in project.nodes:
        raise HTTPException(404, f"Node not found: {node_id}")

    depends_on = []  # 该节点依赖的
    used_by = []     # 依赖该节点的

    for edge in project.edges:
        if edge.source == node_id:
            # 该节点依赖 target
            target_node = project.nodes.get(edge.target)
            if target_node:
                depends_on.append({
                    "id": target_node.id,
                    "name": target_node.name,
                    "kind": target_node.kind,
                })
        elif edge.target == node_id:
            # source 依赖该节点
            source_node = project.nodes.get(edge.source)
            if source_node:
                used_by.append({
                    "id": source_node.id,
                    "name": source_node.name,
                    "kind": source_node.kind,
                })

    return {
        "node_id": node_id,
        "depends_on": depends_on,
        "used_by": used_by,
    }


# ============================================
# 画布 API
# ============================================


@app.get("/api/canvas")
async def get_canvas(path: str = Query(..., description="项目路径")):
    """加载画布状态"""
    store = CanvasStore(path)
    canvas = store.load()

    return {
        "visible_nodes": canvas.visible_nodes,
        "positions": canvas.positions,
    }


@app.post("/api/canvas")
async def save_canvas(request: CanvasSaveRequest):
    """保存画布状态"""
    store = CanvasStore(request.path)
    canvas = CanvasData(
        visible_nodes=request.visible_nodes,
        positions=request.positions,
    )
    store.save(canvas)

    return {"status": "ok", "nodes": len(canvas.visible_nodes)}


@app.post("/api/canvas/add")
async def add_to_canvas(request: CanvasAddNodeRequest):
    """添加节点到画布"""
    store = CanvasStore(request.path)
    canvas = store.add_node(request.node_id)

    return {
        "status": "ok",
        "visible_nodes": canvas.visible_nodes,
        "positions": canvas.positions,
    }


@app.post("/api/canvas/add-batch")
async def add_batch_to_canvas(request: CanvasAddNodesRequest):
    """批量添加节点到画布"""
    store = CanvasStore(request.path)
    canvas = store.add_nodes(request.node_ids)

    return {
        "status": "ok",
        "visible_nodes": canvas.visible_nodes,
        "positions": canvas.positions,
    }


@app.post("/api/canvas/remove")
async def remove_from_canvas(request: CanvasAddNodeRequest):
    """从画布移除节点"""
    store = CanvasStore(request.path)
    canvas = store.remove_node(request.node_id)

    return {
        "status": "ok",
        "visible_nodes": canvas.visible_nodes,
        "positions": canvas.positions,
    }


@app.post("/api/canvas/positions")
async def update_canvas_positions(request: PositionsUpdateRequest):
    """更新画布节点 3D 位置"""
    store = CanvasStore(request.path)
    canvas = store.update_positions(request.positions)

    return {
        "status": "ok",
        "updated": len(request.positions),
        "positions": canvas.positions,
    }


@app.post("/api/canvas/clear")
async def clear_canvas(path: str = Query(..., description="项目路径")):
    """清空画布"""
    canvas_store = CanvasStore(path)
    canvas_store.clear()

    return {"status": "ok"}


@app.post("/api/meta/clear")
async def clear_meta(path: str = Query(..., description="Project path")):
    """
    Clear all metadata (node meta, edge meta, macros).
    This is a destructive operation.
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    if project.storage:
        project.storage.clear()

    return {"status": "ok"}


@app.post("/api/reset")
async def reset_project(path: str = Query(..., description="项目路径")):
    """
    Reset all project data.

    Deletes the entire .astrolabe directory, forcing a complete re-parse
    from .ilean files on next load. This will regenerate:
    - graph.json (node/edge structure)
    - status.json (proof statuses)
    - meta.json (user metadata)
    - canvas.json (UI state)

    This is useful for:
    - Migrating old format projects (status in graph.json) to new format
    - Fixing corrupted cache data
    - Starting fresh after major code changes
    """
    import shutil

    project_path = Path(path)
    astrolabe_dir = project_path / ".astrolabe"

    # Clear from in-memory cache
    if path in _projects:
        del _projects[path]

    # Delete .astrolabe directory
    if astrolabe_dir.exists():
        shutil.rmtree(astrolabe_dir)

    return {"status": "ok"}


@app.get("/api/canvas/viewport")
async def get_viewport(path: str = Query(..., description="项目路径")):
    """
    获取视图状态（镜头位置、选中节点等）

    Returns:
        {
            "camera_position": [x, y, z],
            "camera_target": [x, y, z],
            "zoom": 1.0,
            "selected_node_id": "node_id" | null
        }
    """
    store = CanvasStore(path)
    viewport = store.get_viewport()

    return viewport.to_dict()


@app.patch("/api/canvas/viewport")
async def update_viewport(request: ViewportUpdateRequest):
    """
    更新视图状态（增量合并）

    只更新非 None 的字段
    """
    store = CanvasStore(request.path)

    # 构建更新字典
    updates = {}
    if request.camera_position is not None:
        updates["camera_position"] = request.camera_position
    if request.camera_target is not None:
        updates["camera_target"] = request.camera_target
    if request.zoom is not None:
        updates["zoom"] = request.zoom
    if request.selected_node_id is not None:
        updates["selected_node_id"] = request.selected_node_id
    if request.selected_edge_id is not None:
        # 空字符串表示清除选中
        updates["selected_edge_id"] = request.selected_edge_id if request.selected_edge_id else None

    viewport = store.update_viewport(updates)

    return {"status": "ok", "viewport": viewport.to_dict()}


# ============================================
# Status API (节点状态分离存储)
# ============================================


@app.get("/api/project/status-data")
async def get_status_data(path: str = Query(..., description="项目路径")):
    """
    获取项目的节点状态数据

    状态与 graph.json 分离存储，可以独立更新

    Returns:
        { "Test.theorem1": "proven", "Test.lemma1": "sorry", ... }
    """
    storage = StatusStorage(path)
    return storage.load()


@app.patch("/api/project/status-data/{node_id}")
async def update_status(
    node_id: str,
    status: str = Query(..., description="新状态 (proven/sorry/error/unknown)"),
    path: str = Query(..., description="项目路径"),
):
    """
    更新单个节点的状态

    Args:
        node_id: 节点 ID
        status: 新状态 (proven/sorry/error/unknown)
        path: 项目路径
    """
    storage = StatusStorage(path)
    success = storage.update(node_id, status)

    if not success:
        raise HTTPException(400, f"Invalid status: {status}")

    return {"status": "ok", "nodeId": node_id, "newStatus": status}


# ============================================
# Macros API
# ============================================


@app.get("/api/project/macros")
async def get_macros(path: str = Query(..., description="项目路径")):
    """
    获取项目的自定义 LaTeX 宏

    Returns:
        { "macros": { "\\RR": "\\mathbb{R}", ... } }
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    return {"macros": project.get_macros()}


@app.put("/api/project/macros")
async def update_macros(request: MacrosUpdateRequest):
    """
    更新项目的自定义 LaTeX 宏（完全替换）

    Request body:
        {
            "path": "/path/to/project",
            "macros": { "\\RR": "\\mathbb{R}", ... }
        }
    """
    if request.path not in _projects:
        project = get_project(request.path)
        await project.load()
    else:
        project = _projects[request.path]

    project.set_macros(request.macros)

    return {"status": "ok", "macros": project.get_macros()}


# ============================================
# User Node/Edge API (使用 UnifiedStorage)
# ============================================


@app.post("/api/project/user-node")
async def add_user_node(request: UserNodeRequest):
    """
    添加 User 节点

    User 节点是用户自定义的虚拟节点，不对应任何 Lean 代码。
    ID 格式为 user-{timestamp}，可以自定义。
    """
    if request.path not in _projects:
        project = get_project(request.path)
        await project.load()
    else:
        project = _projects[request.path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    # 生成 node_id
    node_id = request.node_id or f"user-{int(time.time() * 1000)}"

    # 收集可选参数
    kwargs = {}
    if request.color is not None:
        kwargs["color"] = request.color
    if request.size is not None:
        kwargs["size"] = request.size
    if request.shape is not None:
        kwargs["shape"] = request.shape
    if request.effect is not None:
        kwargs["effect"] = request.effect
    if request.notes is not None:
        kwargs["notes"] = request.notes

    node_data = project.storage.add_user_node(
        node_id=node_id,
        name=request.name,
        kind=request.kind,
        references=request.references,
        **kwargs,
    )

    return {"status": "ok", "node": node_data}


@app.get("/api/project/user-nodes")
async def get_user_nodes(path: str = Query(..., description="项目路径")):
    """
    获取所有 User 节点
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    nodes = project.storage.get_all_user_nodes()
    return {"status": "ok", "nodes": nodes}


@app.patch("/api/project/user-node/{node_id}")
async def update_user_node(
    node_id: str,
    request: UserNodeUpdateRequest,
):
    """
    更新 User 节点

    只能更新 user- 前缀的节点
    """
    if request.path not in _projects:
        project = get_project(request.path)
        await project.load()
    else:
        project = _projects[request.path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    if not project.storage.is_user_node(node_id):
        raise HTTPException(status_code=400, detail=f"Not a user node: {node_id}")

    # 收集非 None 的更新字段
    updates = {}
    for key, value in request.model_dump().items():
        if key != "path" and value is not None:
            updates[key] = value

    project.storage.update_node_meta(node_id, **updates)

    # 返回更新后的节点
    node_data = project.storage.get_node(node_id)
    return {"status": "ok", "node": node_data}


@app.delete("/api/project/user-node/{node_id}")
async def delete_user_node(
    node_id: str,
    path: str = Query(..., description="项目路径"),
):
    """
    删除 User 节点

    会级联删除相关的边和其他节点的 references
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    if not project.storage.is_user_node(node_id):
        raise HTTPException(status_code=400, detail=f"Not a user node: {node_id}")

    project.storage.delete_node(node_id)

    return {"status": "ok", "nodeId": node_id}


@app.post("/api/project/user-edge")
async def add_user_edge(request: UserEdgeRequest):
    """
    添加 User 边

    User 边可以连接任意两个节点（Lean 节点或 User 节点）
    """
    if request.path not in _projects:
        project = get_project(request.path)
        await project.load()
    else:
        project = _projects[request.path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    # 收集可选参数
    kwargs = {}
    if request.color is not None:
        kwargs["color"] = request.color
    if request.width is not None:
        kwargs["width"] = request.width
    if request.style is not None:
        kwargs["style"] = request.style
    if request.effect is not None:
        kwargs["effect"] = request.effect
    if request.notes is not None:
        kwargs["notes"] = request.notes

    edge_data = project.storage.add_user_edge(
        source=request.source,
        target=request.target,
        **kwargs,
    )

    return {"status": "ok", "edge": edge_data}


@app.get("/api/project/user-edges")
async def get_user_edges(path: str = Query(..., description="项目路径")):
    """
    获取所有 User 边
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    edges = project.storage.get_all_user_edges()
    return {"status": "ok", "edges": edges}


@app.delete("/api/project/user-edge/{edge_id:path}")
async def delete_user_edge(
    edge_id: str,
    path: str = Query(..., description="项目路径"),
):
    """
    删除 User 边

    只能删除 User 边（type=custom），不能删除 Lean 边
    """
    if path not in _projects:
        project = get_project(path)
        await project.load()
    else:
        project = _projects[path]

    if not project.storage:
        raise HTTPException(status_code=500, detail="Storage not initialized")

    if not project.storage.is_user_edge(edge_id):
        raise HTTPException(status_code=400, detail=f"Not a user edge: {edge_id}")

    try:
        project.storage.delete_edge(edge_id)
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))

    return {"status": "ok", "edgeId": edge_id}


@app.get("/api/project/status")
async def check_project_status(path: str = Query(..., description="项目路径")):
    """
    检查项目状态

    返回：
    - exists: 项目目录是否存在
    - hasLakefile: 是否有 lakefile.lean
    - hasLakeCache: 是否有 .lake/build 缓存
    - usesMathlib: 是否依赖 Mathlib
    - leanFileCount: .lean 文件数量
    - needsInit: 是否需要初始化（有 lakefile 但无缓存）
    - message: 状态消息
    """
    project_path = Path(path)

    if not project_path.exists():
        return {
            "exists": False,
            "hasLakefile": False,
            "hasLakeCache": False,
            "usesMathlib": False,
            "leanFileCount": 0,
            "needsInit": False,
            "notSupported": True,
            "message": "Project directory does not exist"
        }

    # 检查 lakefile.lean 或 lakefile.toml
    lakefile_lean = project_path / "lakefile.lean"
    lakefile_toml = project_path / "lakefile.toml"
    has_lakefile = lakefile_lean.exists() or lakefile_toml.exists()
    lakefile = lakefile_lean if lakefile_lean.exists() else lakefile_toml

    # 检查是否依赖 Mathlib（同时检查 lake-manifest.json）
    uses_mathlib = False
    if has_lakefile:
        try:
            lakefile_content = lakefile.read_text(encoding="utf-8")
            uses_mathlib = "mathlib" in lakefile_content.lower()
        except Exception:
            pass
    # 也检查 lake-manifest.json
    if not uses_mathlib:
        manifest = project_path / "lake-manifest.json"
        if manifest.exists():
            try:
                manifest_content = manifest.read_text(encoding="utf-8")
                uses_mathlib = "mathlib" in manifest_content.lower()
            except Exception:
                pass

    # 检查 .lake/build 缓存
    lake_build = project_path / ".lake" / "build"
    has_cache = lake_build.exists()

    # 统计 .lean 文件数量
    lean_files = list(project_path.rglob("*.lean"))
    # 排除 .lake 目录
    lean_files = [f for f in lean_files if ".lake" not in str(f)]
    lean_count = len(lean_files)

    # 判断是否需要初始化
    needs_init = has_lakefile and not has_cache
    # 非 Lean 4 Lake 项目不支持
    not_supported = not has_lakefile

    # Generate message
    if not has_lakefile:
        message = "This is not a Lean 4 Lake project. Please ensure the project contains lakefile.lean or lakefile.toml."
    elif needs_init:
        if uses_mathlib:
            message = f"No .ilean cache found. Found {lean_count} .lean files. Please run 'lake exe cache get' and 'lake build' first."
        else:
            message = f"No .ilean cache found. Found {lean_count} .lean files. Please run 'lake build' first."
    elif lean_count == 0:
        message = "No .lean files found in this project."
    else:
        message = f"Ready. Found {lean_count} .lean files with compiled cache."

    return {
        "exists": True,
        "hasLakefile": has_lakefile,
        "hasLakeCache": has_cache,
        "usesMathlib": uses_mathlib,
        "leanFileCount": lean_count,
        "needsInit": needs_init,
        "notSupported": not_supported,
        "message": message
    }


# ============================================
# 项目初始化
# ============================================

# 超时配置
CACHE_GET_TIMEOUT = 600  # cache get 最多 10 分钟
BUILD_TIMEOUT = 120  # build 最多 2 分钟
BUILD_WARNING_TIME = 30  # build 超过 30 秒发出警告

# 危险输出模式（可能导致长时间编译）
DANGER_PATTERNS = [
    "building mathlib",
    "compiling mathlib",
    "building leanprover",
    "lake update",
]

# 运行中的进程（用于取消）
import time
_running_processes: dict[str, asyncio.subprocess.Process] = {}


async def _run_command_with_output(
    cmd: list[str],
    cwd: str,
    step_name: str,
    timeout: int = 600,
    warning_time: int = None,
    process_key: str = None,
) -> AsyncGenerator[str, None]:
    """运行命令并流式输出，支持超时和取消"""
    process = await asyncio.create_subprocess_exec(
        *cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
    )

    # 保存进程引用以支持取消
    if process_key:
        _running_processes[process_key] = process

    yield f"data: {json.dumps({'type': 'step', 'step': step_name, 'status': 'running'})}\n\n"

    start_time = time.time()
    warning_sent = False
    danger_warning_sent = False
    compile_count = 0

    try:
        while True:
            elapsed = time.time() - start_time

            # 超时检测
            if elapsed > timeout:
                process.kill()
                await process.wait()
                yield f"data: {json.dumps({'type': 'step', 'step': step_name, 'status': 'timeout'})}\n\n"
                yield f"data: {json.dumps({'type': 'error', 'message': f'{step_name} 超时（{timeout}秒），已终止'})}\n\n"
                # 返回恢复建议
                yield f"data: {json.dumps({'type': 'suggestion', 'message': '建议：删除 .lake 目录后重试', 'commands': [f'rm -rf {cwd}/.lake', f'cd {cwd} && lake exe cache get', f'cd {cwd} && lake build']})}\n\n"
                return

            # 时间警告检测
            if warning_time and elapsed > warning_time and not warning_sent:
                warning_sent = True
                yield f"data: {json.dumps({'type': 'warning', 'message': '编译时间较长，可能在重新编译依赖...'})}\n\n"

            # 读取输出（带超时）
            try:
                line = await asyncio.wait_for(process.stdout.readline(), timeout=1.0)
                if not line:
                    break
                decoded = line.decode("utf-8", errors="replace").rstrip()
                yield f"data: {json.dumps({'type': 'output', 'line': decoded})}\n\n"

                # 危险模式检测
                decoded_lower = decoded.lower()
                if not danger_warning_sent:
                    for pattern in DANGER_PATTERNS:
                        if pattern in decoded_lower:
                            danger_warning_sent = True
                            yield f"data: {json.dumps({'type': 'warning', 'message': f'检测到 {pattern}，可能需要很长时间。建议取消并检查依赖版本。'})}\n\n"
                            break

                # 编译计数检测
                if "compiling" in decoded_lower or "building" in decoded_lower:
                    compile_count += 1
                    if compile_count == 50 and not danger_warning_sent:
                        danger_warning_sent = True
                        yield f"data: {json.dumps({'type': 'warning', 'message': '大量编译输出，可能在重新编译依赖库...'})}\n\n"

            except asyncio.TimeoutError:
                # 没有输出，继续循环检查超时
                continue

        await process.wait()

        if process.returncode == 0:
            yield f"data: {json.dumps({'type': 'step', 'step': step_name, 'status': 'completed'})}\n\n"
        else:
            yield f"data: {json.dumps({'type': 'step', 'step': step_name, 'status': 'failed', 'returncode': process.returncode})}\n\n"
            yield f"data: {json.dumps({'type': 'error', 'message': f'{step_name} failed with code {process.returncode}'})}\n\n"
            # 失败时也返回恢复建议
            yield f"data: {json.dumps({'type': 'suggestion', 'message': '建议：检查错误信息，或尝试删除 .lake 目录后重试', 'commands': [f'rm -rf {cwd}/.lake', f'cd {cwd} && lake exe cache get', f'cd {cwd} && lake build']})}\n\n"
    finally:
        if process_key and process_key in _running_processes:
            del _running_processes[process_key]


async def _init_project_generator(path: str) -> AsyncGenerator[str, None]:
    """项目初始化生成器"""
    project_path = Path(path)
    process_key = f"init:{path}"

    # 检查 lakefile（支持 .lean 和 .toml）
    lakefile_lean = project_path / "lakefile.lean"
    lakefile_toml = project_path / "lakefile.toml"

    if not lakefile_lean.exists() and not lakefile_toml.exists():
        yield f"data: {json.dumps({'type': 'error', 'message': 'No lakefile.lean or lakefile.toml found'})}\n\n"
        return

    # 检查是否用 Mathlib
    uses_mathlib = False
    try:
        if lakefile_lean.exists():
            content = lakefile_lean.read_text(encoding="utf-8")
        else:
            content = lakefile_toml.read_text(encoding="utf-8")
        uses_mathlib = "mathlib" in content.lower()
    except Exception:
        pass

    yield f"data: {json.dumps({'type': 'start', 'usesMathlib': uses_mathlib})}\n\n"

    # 如果用 Mathlib，先下载缓存
    if uses_mathlib:
        async for msg in _run_command_with_output(
            ["lake", "exe", "cache", "get"],
            str(project_path),
            "cache_get",
            timeout=CACHE_GET_TIMEOUT,
            process_key=f"{process_key}:cache",
        ):
            yield msg
            if '"status": "failed"' in msg or '"status": "timeout"' in msg:
                return

    # 运行 lake build
    async for msg in _run_command_with_output(
        ["lake", "build"],
        str(project_path),
        "build",
        timeout=BUILD_TIMEOUT,
        warning_time=BUILD_WARNING_TIME,
        process_key=f"{process_key}:build",
    ):
        yield msg
        if '"status": "failed"' in msg or '"status": "timeout"' in msg:
            return

    yield f"data: {json.dumps({'type': 'done', 'success': True})}\n\n"


@app.post("/api/project/init")
async def init_project(path: str = Query(..., description="项目路径")):
    """
    初始化项目（SSE 流式返回进度）

    1. 如果依赖 Mathlib，运行 lake exe cache get
    2. 运行 lake build
    3. 返回进度事件

    事件类型：
    - start: 开始初始化 {usesMathlib}
    - step: 步骤状态 {step, status: running|completed|failed}
    - output: 命令输出 {line}
    - error: 错误 {message}
    - done: 完成 {success}
    """
    return StreamingResponse(
        _init_project_generator(path),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",  # 禁用 nginx 缓冲
        }
    )


@app.post("/api/project/init/cancel")
async def cancel_init(path: str = Query(..., description="项目路径")):
    """
    取消正在运行的项目初始化

    会终止相关的 lake 进程，并返回恢复建议
    """
    process_key = f"init:{path}"
    killed = []

    # 查找并终止相关进程
    for key in list(_running_processes.keys()):
        if key.startswith(process_key):
            proc = _running_processes[key]
            try:
                proc.kill()
                killed.append(key)
            except Exception:
                pass

    if killed:
        return {
            "status": "cancelled",
            "killed": killed,
            "suggestion": {
                "message": "已取消。如果遇到问题，建议删除 .lake 目录后重试",
                "commands": [
                    f"rm -rf {path}/.lake",
                    f"cd {path} && lake exe cache get",
                    f"cd {path} && lake build"
                ]
            }
        }
    else:
        return {"status": "not_found", "message": "No running init process found"}


# ============================================
# LSP API (实时状态更新)
# ============================================


class LSPStartRequest(BaseModel):
    """LSP 启动请求"""
    path: str


@app.post("/api/lsp/start")
async def start_lsp(request: LSPStartRequest):
    """
    启动 LSP 客户端

    启动 lake serve 进程，监听诊断信息，实时更新节点状态。
    """
    path = request.path

    # 检查是否已存在
    if path in _lsp_clients:
        return {"status": "already_running", "path": path}

    # 创建 LSP 客户端
    client = LeanLSPClient()

    # 设置诊断回调
    def on_diagnostics(node_id: str, status: str, message: str):
        # 更新 status.json
        storage = StatusStorage(path)
        storage.update(node_id, status)
        print(f"[LSP] Status updated: {node_id} -> {status}")

        # 通知 WebSocket 连接
        if path in _status_websockets:
            for ws in _status_websockets[path]:
                asyncio.create_task(ws.send_json({
                    "type": "status_update",
                    "nodeId": node_id,
                    "status": status,
                    "message": message,
                }))

    client.on_diagnostics = on_diagnostics

    # 设置原始诊断回调（用于前端 Monaco Editor 显示）
    def on_raw_diagnostics(file_path: str, diagnostics: list):
        # 转换诊断格式
        diag_list = []
        for d in diagnostics:
            severity_map = {1: "error", 2: "warning", 3: "info", 4: "hint"}
            diag_list.append({
                "startLine": d.range_start_line,
                "startColumn": d.range_start_char,
                "endLine": d.range_end_line,
                "endColumn": d.range_end_char,
                "message": d.message,
                "severity": severity_map.get(d.severity, "error"),
            })

        # 通知 WebSocket 连接
        if path in _status_websockets:
            for ws in _status_websockets[path]:
                asyncio.create_task(ws.send_json({
                    "type": "diagnostics_update",
                    "filePath": file_path,
                    "diagnostics": diag_list,
                }))

    client.on_raw_diagnostics = on_raw_diagnostics

    # 启动
    success = await client.start(path)
    if not success:
        raise HTTPException(500, f"Failed to start LSP for {path}")

    _lsp_clients[path] = client

    # 自动打开项目中的所有 .lean 文件
    # 这会触发 LSP 诊断，更新节点状态
    lean_files = list(Path(path).rglob("*.lean"))
    # 排除 .lake 目录
    lean_files = [f for f in lean_files if ".lake" not in str(f)]

    opened_count = 0
    opened_files = []
    for lean_file in lean_files:
        try:
            await client.send_did_open(str(lean_file))
            opened_count += 1
            opened_files.append(str(lean_file))
        except Exception as e:
            print(f"[LSP] Failed to open {lean_file}: {e}")

    print(f"[LSP] Auto-opened {opened_count} .lean files")

    # 发送初始诊断状态（空诊断）给前端
    # 这样即使 Lean LSP 不主动发送诊断（因为文件已编译），前端也知道这些文件已被处理
    # 前端收到空诊断后，可以显示绿色对号（假设没有错误）
    if path in _status_websockets:
        for file_path in opened_files:
            for ws in _status_websockets[path]:
                try:
                    await ws.send_json({
                        "type": "diagnostics_update",
                        "filePath": file_path,
                        "diagnostics": [],  # 初始状态：无诊断 = 无错误
                    })
                except Exception as e:
                    print(f"[LSP] Failed to send initial diagnostics for {file_path}: {e}")
        print(f"[LSP] Sent initial empty diagnostics for {len(opened_files)} files")

    return {"status": "started", "path": path, "filesOpened": opened_count}


@app.post("/api/lsp/stop")
async def stop_lsp(path: str = Query(..., description="项目路径")):
    """
    停止 LSP 客户端

    停止后会广播 lsp_stopped 消息，通知前端清空：
    - 节点状态环（设为 unknown）
    - Monaco 诊断标记
    """
    if path not in _lsp_clients:
        return {"status": "not_running", "path": path}

    client = _lsp_clients.pop(path)
    await client.stop()

    # 广播 lsp_stopped 消息，通知前端清空状态
    print(f"[LSP] Broadcasting lsp_stopped. Available paths: {list(_status_websockets.keys())}")
    if path in _status_websockets:
        ws_count = len(_status_websockets[path])
        print(f"[LSP] Sending lsp_stopped to {ws_count} WebSocket(s) for path: {path}")
        for ws in _status_websockets[path]:
            try:
                await ws.send_json({
                    "type": "lsp_stopped",
                    "path": path,
                })
                print(f"[LSP] Sent lsp_stopped successfully")
            except Exception as e:
                print(f"[LSP] Failed to send lsp_stopped to WebSocket: {e}")
    else:
        print(f"[LSP] No WebSocket connections for path: {path}")

    print(f"[LSP] Stopped for {path}")
    return {"status": "stopped", "path": path}


@app.get("/api/lsp/status")
async def get_lsp_status(path: str = Query(..., description="项目路径")):
    """
    获取 LSP 客户端状态
    """
    if path in _lsp_clients:
        return {"running": True, "path": path}
    return {"running": False, "path": path}


@app.post("/api/lsp/open")
async def lsp_open_file(
    path: str = Query(..., description="项目路径"),
    file_path: str = Query(..., description="文件路径"),
):
    """
    通知 LSP 打开文件（触发诊断）
    """
    if path not in _lsp_clients:
        raise HTTPException(400, f"LSP not running for {path}")

    client = _lsp_clients[path]
    await client.send_did_open(file_path)

    return {"status": "ok", "file": file_path}


class FileChangeRequest(BaseModel):
    """文件变更请求"""
    path: str  # 项目路径
    file_path: str  # 文件路径
    content: str  # 新内容


@app.post("/api/lsp/change")
async def lsp_change_file(request: FileChangeRequest):
    """
    通知 LSP 文件内容变更（触发实时诊断）
    """
    if request.path not in _lsp_clients:
        raise HTTPException(400, f"LSP not running for {request.path}")

    client = _lsp_clients[request.path]
    await client.send_did_change(request.file_path, request.content)

    return {"status": "ok", "file": request.file_path}


@app.post("/api/lsp/save")
async def lsp_save_file(request: FileChangeRequest):
    """
    保存文件到磁盘并通知 LSP
    """
    from pathlib import Path

    # 写入文件
    file_path = Path(request.file_path)
    if not file_path.is_absolute():
        file_path = Path(request.path) / request.file_path

    try:
        file_path.write_text(request.content, encoding="utf-8")
    except Exception as e:
        raise HTTPException(500, f"Failed to save file: {e}")

    # 如果 LSP 正在运行，发送 didSave 通知
    if request.path in _lsp_clients:
        client = _lsp_clients[request.path]
        await client.send_did_save(request.file_path)

    return {"status": "ok", "file": request.file_path}


@app.websocket("/ws/status")
async def watch_status(websocket: WebSocket, path: str = Query(...)):
    """
    监听状态更新

    当 LSP 收到诊断信息更新节点状态时，通过此 WebSocket 通知前端
    """
    await websocket.accept()
    print(f"[WebSocket] Status client connected: {path}")

    # 注册连接
    if path not in _status_websockets:
        _status_websockets[path] = []
    _status_websockets[path].append(websocket)

    try:
        # 发送连接成功消息
        await websocket.send_json({
            "type": "connected",
            "path": path,
        })

        # 保持连接
        while True:
            # 等待客户端消息（心跳）
            try:
                await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
            except asyncio.TimeoutError:
                # 发送心跳
                await websocket.send_json({"type": "ping"})

    except WebSocketDisconnect:
        print(f"[WebSocket] Status client disconnected: {path}")
    except Exception as e:
        print(f"[WebSocket] Status error: {e}")
    finally:
        # 移除连接
        if path in _status_websockets and websocket in _status_websockets[path]:
            _status_websockets[path].remove(websocket)


# ============================================
# WebSocket 文件监听
# ============================================


@app.websocket("/ws/watch")
async def watch_project(websocket: WebSocket, path: str = Query(...)):
    """
    监听文件变化，通知前端刷新

    监听两类文件：
    1. .ilean 文件变化 → 重新解析项目，发送 refresh 消息
    2. meta.json 变化 → 只重新加载 meta，发送 meta_refresh 消息
    """
    await websocket.accept()
    print(f"[WebSocket] Client connected, watching: {path}")

    try:
        # 发送连接成功消息
        await websocket.send_json({
            "type": "connected",
            "path": path,
        })

        # 用 watchfiles 监听目录
        async for changes in awatch(path, watch_filter=should_watch_file):
            changed_files = [str(c[1]) for c in changes]
            print(f"[WebSocket] Files changed: {changed_files}")

            # 区分变化类型
            ilean_changed = any(f.endswith(".ilean") for f in changed_files)
            meta_changed = any(f.endswith("meta.json") for f in changed_files)
            lean_changed = [f for f in changed_files if f.endswith(".lean")]

            # .lean 文件变化：通知 LSP 客户端（实时状态更新）
            if lean_changed and path in _lsp_clients:
                client = _lsp_clients[path]
                for lean_file in lean_changed:
                    try:
                        # 读取文件内容并通知 LSP
                        content = Path(lean_file).read_text(encoding="utf-8")
                        await client.send_did_change(lean_file, content)
                        print(f"[WebSocket] LSP notified: {Path(lean_file).name}")
                    except Exception as e:
                        print(f"[WebSocket] LSP notify error: {e}")

            if ilean_changed:
                # .ilean 变化：重新加载整个项目
                if path in _projects:
                    try:
                        await _projects[path].load()
                        print(f"[WebSocket] Project reloaded (ilean changed)")
                    except Exception as e:
                        print(f"[WebSocket] Reload error: {e}")

                # 通知前端刷新
                await websocket.send_json({
                    "type": "refresh",
                    "files": changed_files,
                    "stats": _projects[path].get_stats() if path in _projects else None,
                })

            elif meta_changed:
                # meta.json 变化：只重新加载 meta 数据
                if path in _projects:
                    try:
                        _projects[path].reload_meta()
                        print(f"[WebSocket] Meta reloaded")
                    except Exception as e:
                        print(f"[WebSocket] Meta reload error: {e}")

                # 通知前端 meta 变化
                await websocket.send_json({
                    "type": "meta_refresh",
                    "files": changed_files,
                })

    except WebSocketDisconnect:
        print(f"[WebSocket] Client disconnected: {path}")
    except Exception as e:
        print(f"[WebSocket] Error: {e}")
        try:
            await websocket.send_json({
                "type": "error",
                "message": str(e),
            })
        except:
            pass


# ============================================
# 运行入口
# ============================================

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8765)
