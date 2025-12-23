/**
 * Astrolabe API Client
 *
 * Python 后端 API 客户端
 * 后端运行在 http://127.0.0.1:8765
 */

import type { Node, Edge, NodeMeta, EdgeMeta, ProjectData } from "@/types/node";

const API_BASE = "http://127.0.0.1:8765";

// ============================================
// Tauri HTTP Client Wrapper
// ============================================

/**
 * Check if running in Tauri environment
 */
function isTauri(): boolean {
  return typeof window !== "undefined" && "__TAURI_INTERNALS__" in window;
}

// Cache for Tauri HTTP fetch function
let cachedTauriFetch: typeof fetch | null = null;
let tauriFetchInitialized = false;

/**
 * Initialize Tauri HTTP fetch (called once)
 */
async function initTauriFetch(): Promise<typeof fetch | null> {
  if (tauriFetchInitialized) {
    return cachedTauriFetch;
  }
  tauriFetchInitialized = true;

  if (!isTauri()) {
    return null;
  }

  try {
    const module = await import("@tauri-apps/plugin-http");
    cachedTauriFetch = module.fetch as typeof fetch;
    console.log("[API] Tauri HTTP plugin loaded successfully");
    return cachedTauriFetch;
  } catch (error) {
    console.warn("[API] Tauri HTTP plugin not available:", error);
    return null;
  }
}

/**
 * Custom fetch that uses Tauri HTTP plugin when available
 * This bypasses system proxy for localhost requests
 */
async function tauriFetch(
  input: string | URL,
  init?: RequestInit
): Promise<Response> {
  // Try to use Tauri HTTP if available
  const tauriHttp = await initTauriFetch();
  if (tauriHttp) {
    try {
      return await tauriHttp(input, init);
    } catch (error) {
      console.warn("[API] Tauri HTTP request failed, falling back to standard fetch:", error);
    }
  }

  // Fallback to standard fetch
  return fetch(input, init);
}

// ============================================
// API Response Types
// ============================================

interface ProjectStats {
  total_nodes: number;
  total_edges: number;
  by_kind: Record<string, number>;
  by_status: Record<string, number>;
}

interface ProjectResponse extends ProjectData {
  stats: ProjectStats;
}

interface UpdateMetaResponse {
  status: string;
  nodeId: string;
  updated: string[];
}

// ============================================
// API Functions
// ============================================

/**
 * 加载项目（解析 Lean 文件）
 */
export async function loadProject(path: string): Promise<ProjectResponse> {
  const res = await tauriFetch(`${API_BASE}/api/project/load`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to load project: ${res.status}`);
  }

  return res.json();
}

/**
 * 获取已加载的项目数据
 */
export async function getProject(path: string): Promise<ProjectResponse> {
  const res = await tauriFetch(
    `${API_BASE}/api/project?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to get project: ${res.status}`);
  }

  return res.json();
}

/**
 * 获取单个节点
 */
export async function getNode(path: string, nodeId: string): Promise<Node> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/node/${encodeURIComponent(nodeId)}?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to get node: ${res.status}`);
  }

  return res.json();
}

/**
 * 读取文件内容（带上下文）
 * 用于在前端显示 Lean 源码
 */
export interface FileContent {
  content: string;
  startLine: number;
  endLine: number;
  totalLines: number;
}

export async function readFile(
  filePath: string,
  line: number = 1,
  context: number = 20
): Promise<FileContent> {
  const res = await tauriFetch(
    `${API_BASE}/api/file?path=${encodeURIComponent(filePath)}&line=${line}&context=${context}`
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to read file: ${res.status}`);
  }

  return res.json();
}

/**
 * 读取完整文件内容（用于编辑器）
 */
export async function readFullFile(filePath: string): Promise<FileContent> {
  // 使用一个很大的 context 来获取完整文件
  const res = await tauriFetch(
    `${API_BASE}/api/file?path=${encodeURIComponent(filePath)}&line=1&context=100000`
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to read file: ${res.status}`);
  }

  return res.json();
}

/**
 * 更新节点 meta
 */
export async function updateNodeMeta(
  path: string,
  nodeId: string,
  meta: Partial<NodeMeta>
): Promise<UpdateMetaResponse> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/node/${encodeURIComponent(nodeId)}/meta?path=${encodeURIComponent(path)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(meta),
    }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to update meta: ${res.status}`);
  }

  return res.json();
}

/**
 * 删除节点 meta
 */
export async function deleteNodeMeta(
  path: string,
  nodeId: string
): Promise<{ status: string; nodeId: string }> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/node/${encodeURIComponent(nodeId)}/meta?path=${encodeURIComponent(path)}`,
    { method: "DELETE" }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to delete meta: ${res.status}`);
  }

  return res.json();
}

/**
 * 更新边 meta
 */
export async function updateEdgeMeta(
  path: string,
  edgeId: string,
  meta: Partial<EdgeMeta>
): Promise<{ status: string; edgeId: string; updated: string[] }> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/edge/${encodeURIComponent(edgeId)}/meta?path=${encodeURIComponent(path)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(meta),
    }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to update edge meta: ${res.status}`);
  }

  return res.json();
}

/**
 * 删除边 meta
 */
export async function deleteEdgeMeta(
  path: string,
  edgeId: string
): Promise<{ status: string; edgeId: string }> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/edge/${encodeURIComponent(edgeId)}/meta?path=${encodeURIComponent(path)}`,
    { method: "DELETE" }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to delete edge meta: ${res.status}`);
  }

  return res.json();
}

/**
 * 刷新项目（重新解析）
 */
export async function refreshProject(
  path: string
): Promise<{ status: string; path: string; stats: ProjectStats }> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/refresh?path=${encodeURIComponent(path)}`,
    { method: "POST" }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to refresh project: ${res.status}`);
  }

  return res.json();
}

/**
 * 获取项目统计
 */
export async function getProjectStats(path: string): Promise<ProjectStats> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/stats?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to get stats: ${res.status}`);
  }

  return res.json();
}

/**
 * 健康检查
 */
export async function healthCheck(): Promise<{ status: string; version: string }> {
  const res = await tauriFetch(`${API_BASE}/api/health`);

  if (!res.ok) {
    throw new Error(`Backend not available: ${res.status}`);
  }

  return res.json();
}

/**
 * 检查项目状态
 */
export interface ProjectStatus {
  exists: boolean;
  hasLakefile: boolean;
  hasLakeCache: boolean;
  usesMathlib: boolean;
  leanFileCount: number;
  needsInit: boolean;
  notSupported: boolean;  // 非 Lean 4 Lake 项目
  message: string;
}

export async function checkProjectStatus(path: string): Promise<ProjectStatus> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/status?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    // 如果 API 不存在，返回默认状态
    return {
      exists: true,
      hasLakefile: false,
      hasLakeCache: false,
      usesMathlib: false,
      leanFileCount: 0,
      needsInit: false,
      notSupported: true,
      message: "Unable to check project status",
    };
  }

  return res.json();
}

/**
 * 项目初始化事件类型
 */
export type InitEvent =
  | { type: "start"; usesMathlib: boolean }
  | { type: "step"; step: string; status: "running" | "completed" | "failed" | "timeout"; returncode?: number }
  | { type: "output"; line: string }
  | { type: "warning"; message: string }
  | { type: "error"; message: string }
  | { type: "suggestion"; message: string; commands: string[] }
  | { type: "done"; success: boolean };

/**
 * 初始化项目（SSE 流式）
 * 返回 EventSource 供监听
 */
export function initProject(
  path: string,
  onEvent: (event: InitEvent) => void,
  onError?: (error: Error) => void
): () => void {
  const url = `${API_BASE}/api/project/init?path=${encodeURIComponent(path)}`;

  // 使用 fetch + ReadableStream 因为 EventSource 不支持 POST
  const controller = new AbortController();

  tauriFetch(url, {
    method: "POST",
    signal: controller.signal,
  })
    .then(async (response) => {
      if (!response.ok) {
        throw new Error(`Init failed: ${response.status}`);
      }

      const reader = response.body?.getReader();
      if (!reader) {
        throw new Error("No response body");
      }

      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });

        // 解析 SSE 事件
        const lines = buffer.split("\n");
        buffer = lines.pop() || "";

        for (const line of lines) {
          if (line.startsWith("data: ")) {
            try {
              const data = JSON.parse(line.slice(6));
              onEvent(data as InitEvent);
            } catch {
              // 忽略解析错误
            }
          }
        }
      }
    })
    .catch((error) => {
      if (error.name !== "AbortError") {
        onError?.(error);
      }
    });

  // 返回取消函数
  return () => controller.abort();
}

/**
 * 取消正在运行的初始化
 */
export async function cancelInit(path: string): Promise<{
  status: "cancelled" | "not_found";
  killed?: string[];
  suggestion?: { message: string; commands: string[] };
}> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/init/cancel?path=${encodeURIComponent(path)}`,
    { method: "POST" }
  );

  if (!res.ok) {
    throw new Error(`Failed to cancel: ${res.status}`);
  }

  return res.json();
}

// ============================================
// Viewport API (镜头状态持久化)
// ============================================

export interface ViewportData {
  camera_position: [number, number, number];
  camera_target: [number, number, number];
  zoom: number;
  selected_node_id?: string;
  selected_edge_id?: string;
}

/**
 * 获取视图状态
 */
export async function getViewport(path: string): Promise<ViewportData> {
  const res = await tauriFetch(
    `${API_BASE}/api/canvas/viewport?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    // 如果没有保存过，返回默认值
    return {
      camera_position: [0, 0, 20],
      camera_target: [0, 0, 0],
      zoom: 1.0,
    };
  }

  return res.json();
}

/**
 * 更新视图状态（增量合并）
 */
export async function updateViewport(
  path: string,
  updates: Partial<ViewportData>
): Promise<{ status: string; viewport: ViewportData }> {
  const res = await tauriFetch(`${API_BASE}/api/canvas/viewport`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, ...updates }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to update viewport: ${res.status}`);
  }

  return res.json();
}

// ============================================
// Status API (节点状态分离存储)
// ============================================

export type StatusData = Record<string, string>;

/**
 * 获取项目的节点状态数据
 *
 * 状态与 graph.json 分离存储，可以独立更新
 *
 * Returns:
 *   { "Test.theorem1": "proven", "Test.lemma1": "sorry", ... }
 */
export async function loadStatus(path: string): Promise<StatusData> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/status-data?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    // 如果没有状态数据，返回空对象
    return {};
  }

  return res.json();
}

/**
 * 更新单个节点的状态
 */
export async function updateNodeStatus(
  path: string,
  nodeId: string,
  status: string
): Promise<{ status: string; nodeId: string; newStatus: string }> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/status-data/${encodeURIComponent(nodeId)}?path=${encodeURIComponent(path)}&status=${encodeURIComponent(status)}`,
    { method: "PATCH" }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to update status: ${res.status}`);
  }

  return res.json();
}

// ============================================
// Macros API (自定义 LaTeX 宏)
// ============================================

export type MacrosData = Record<string, string>;

/**
 * 获取项目的自定义 LaTeX 宏
 */
export async function getMacros(path: string): Promise<MacrosData> {
  const res = await tauriFetch(
    `${API_BASE}/api/project/macros?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    // 如果没有宏，返回空对象
    return {};
  }

  const data = await res.json();
  return data.macros || {};
}

/**
 * 更新项目的自定义 LaTeX 宏（完全替换）
 */
export async function updateMacros(
  path: string,
  macros: MacrosData
): Promise<{ status: string; macros: MacrosData }> {
  const res = await tauriFetch(`${API_BASE}/api/project/macros`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, macros }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to update macros: ${res.status}`);
  }

  return res.json();
}

// ============================================
// LSP API (Language Server Protocol)
// ============================================

export interface LSPStatus {
  running: boolean;
  projectPath?: string;
}

/**
 * 启动 LSP 服务
 */
export async function startLSP(path: string): Promise<{ status: string; message: string }> {
  const res = await tauriFetch(`${API_BASE}/api/lsp/start`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to start LSP: ${res.status}`);
  }

  return res.json();
}

/**
 * 停止 LSP 服务
 */
export async function stopLSP(path: string): Promise<{ status: string; message?: string }> {
  const res = await tauriFetch(
    `${API_BASE}/api/lsp/stop?path=${encodeURIComponent(path)}`,
    { method: "POST" }
  );

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to stop LSP: ${res.status}`);
  }

  return res.json();
}

/**
 * 获取 LSP 状态
 */
export async function getLSPStatus(path: string): Promise<LSPStatus> {
  const res = await tauriFetch(
    `${API_BASE}/api/lsp/status?path=${encodeURIComponent(path)}`
  );

  if (!res.ok) {
    return { running: false };
  }

  return res.json();
}

/**
 * 通知 LSP 打开文件
 */
export async function lspOpenFile(
  path: string,
  filePath: string
): Promise<{ status: string }> {
  const res = await tauriFetch(`${API_BASE}/api/lsp/open`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, file_path: filePath }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to open file in LSP: ${res.status}`);
  }

  return res.json();
}

/**
 * 通知 LSP 文件内容变更
 */
export async function lspChangeFile(
  path: string,
  filePath: string,
  content: string
): Promise<{ status: string }> {
  const res = await tauriFetch(`${API_BASE}/api/lsp/change`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, file_path: filePath, content }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to notify LSP of file change: ${res.status}`);
  }

  return res.json();
}

/**
 * 保存文件到磁盘并通知 LSP
 */
export async function lspSaveFile(
  path: string,
  filePath: string,
  content: string
): Promise<{ status: string }> {
  const res = await tauriFetch(`${API_BASE}/api/lsp/save`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ path, file_path: filePath, content }),
  });

  if (!res.ok) {
    const error = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(error.detail || `Failed to save file: ${res.status}`);
  }

  return res.json();
}

// ============================================
// Legacy API object (for backward compatibility)
// ============================================

export const api = {
  getProject: loadProject,
  refreshFile: async (_projectPath: string, _filePath: string) => {
    // TODO: 实现单文件刷新
    console.warn("refreshFile not implemented");
  },
  subscribeToFileChanges: (
    _projectPath: string,
    _callback: (filePath: string) => void
  ) => {
    // TODO: WebSocket 订阅
    console.warn("subscribeToFileChanges not implemented");
    return () => {};
  },
  saveState: async (_projectPath: string, _state: unknown) => {
    // TODO: 保存状态
    console.warn("saveState not implemented");
  },
  loadState: async (_projectPath: string) => {
    // TODO: 加载状态
    console.warn("loadState not implemented");
    return null;
  },
};
