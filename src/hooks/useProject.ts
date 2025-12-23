/**
 * useProject Hook
 *
 * 从 Python 后端获取项目数据并管理状态
 * 支持检测项目是否需要初始化
 */

import { useState, useEffect, useCallback } from "react";
import type { Node, Edge, NodeMeta } from "@/types/node";
import { loadProject, updateNodeMeta, checkProjectStatus, type ProjectStatus } from "@/lib/api";

// ============================================
// Types
// ============================================

interface ProjectStats {
  total_nodes: number;
  total_edges: number;
  by_kind: Record<string, number>;
  by_status: Record<string, number>;
}

interface UseProjectResult {
  // 数据
  nodes: Node[];
  edges: Edge[];
  stats: ProjectStats | null;

  // 状态
  loading: boolean;
  error: string | null;

  // 初始化状态
  projectStatus: ProjectStatus | null;
  needsInit: boolean;

  // 操作
  reload: () => Promise<void>;
  updateMeta: (nodeId: string, meta: Partial<NodeMeta>) => Promise<void>;
  recheckStatus: () => Promise<ProjectStatus | null | undefined>;
}

// ============================================
// Hook
// ============================================

export function useProject(projectPath: string | null): UseProjectResult {
  const [nodes, setNodes] = useState<Node[]>([]);
  const [edges, setEdges] = useState<Edge[]>([]);
  const [stats, setStats] = useState<ProjectStats | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [projectStatus, setProjectStatus] = useState<ProjectStatus | null>(null);

  // 检查项目状态
  const checkStatus = useCallback(async () => {
    if (!projectPath) return;

    try {
      const status = await checkProjectStatus(projectPath);
      setProjectStatus(status);
      return status;
    } catch (e) {
      console.error("[useProject] Check status failed:", e);
      return null;
    }
  }, [projectPath]);

  // 加载项目
  const load = useCallback(async () => {
    if (!projectPath) return;

    setLoading(true);
    setError(null);

    try {
      // 先检查状态
      const status = await checkStatus();

      // 如果需要初始化，不加载项目（让用户先初始化）
      if (status?.needsInit) {
        console.log("[useProject] Project needs initialization");
        setLoading(false);
        return;
      }

      // 加载项目
      const data = await loadProject(projectPath);

      setNodes(data.nodes);
      setEdges(data.edges);
      setStats(data.stats);
    } catch (e) {
      const message = e instanceof Error ? e.message : "Unknown error";
      setError(message);
      console.error("[useProject] Load failed:", message);
    } finally {
      setLoading(false);
    }
  }, [projectPath, checkStatus]);

  // 首次加载
  useEffect(() => {
    load();
  }, [load]);

  // 更新节点 meta
  const updateMeta = useCallback(
    async (nodeId: string, meta: Partial<NodeMeta>) => {
      if (!projectPath) return;

      try {
        await updateNodeMeta(projectPath, nodeId, meta);

        // 乐观更新本地状态
        setNodes((prev) =>
          prev.map((n) =>
            n.id === nodeId ? { ...n, meta: { ...n.meta, ...meta } } : n
          )
        );
      } catch (e) {
        const message = e instanceof Error ? e.message : "Unknown error";
        console.error("[useProject] Update meta failed:", message);
        throw e;
      }
    },
    [projectPath]
  );

  return {
    nodes,
    edges,
    stats,
    loading,
    error,
    projectStatus,
    needsInit: projectStatus?.needsInit ?? false,
    reload: load,
    updateMeta,
    recheckStatus: checkStatus,
  };
}
