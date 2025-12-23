/**
 * useGraphData Hook
 *
 * 从 Python 后端加载 Node 和 Edge 数据
 * 适配后端 API：loadProject/refreshProject
 *
 * 注意：这个版本使用 Python 后端 API 而不是 Tauri invoke
 */

import { useState, useCallback, useRef, useEffect, useMemo } from 'react'
import { loadProject, refreshProject, checkProjectStatus, type ProjectStatus } from '@/lib/api'
import type { Node, Edge, ProjectData } from '@/types/node'
import type {
  AstrolabeNode,
  AstrolabeEdge,
  NodeKind,
  GraphNode,
  GraphLink,
} from '@/types/graph'
import { useFileWatch } from './useFileWatch'
import { useStatusWatch, type StatusUpdate, type DiagnosticsUpdate, type DiagnosticItem } from './useStatusWatch'

// Re-export types for backward compatibility
export type { GraphNode, GraphLink } from '@/types/graph'

export interface GraphData {
  // 新类型（内部使用）
  nodes: AstrolabeNode[]
  edges: AstrolabeEdge[]

  // 兼容旧代码（page.tsx 和 Graph3D 仍在使用）
  legacyNodes: GraphNode[]
  links: GraphLink[]

  loading: boolean
  reload: () => void
  reloadMeta: () => void  // Lightweight reload for meta.json changes

  // 项目状态
  projectStatus: ProjectStatus | null
  needsInit: boolean
  notSupported: boolean  // 非 Lean 4 Lake 项目
  recheckStatus: () => Promise<ProjectStatus | null | undefined>

  // 诊断信息
  fileDiagnostics: Map<string, DiagnosticItem[]>
}

/**
 * 将后端 Node 转换为 AstrolabeNode
 */
function backendNodeToAstrolabe(node: Node): AstrolabeNode {
  // Map backend status to AstrolabeNode status
  let status: 'proven' | 'sorry' | 'error' | 'stated' | 'unknown' = 'unknown'
  if (node.status === 'proven') status = 'proven'
  else if (node.status === 'sorry') status = 'sorry'
  else if (node.status === 'error') status = 'error'  // 保留 error 状态，显示红色半环
  else status = 'stated'

  return {
    id: node.id,
    name: node.name,
    kind: node.kind as NodeKind,
    status,
    leanFile: { path: node.filePath, line: node.lineNumber },
    notes: node.meta.notes,  // 用户笔记从后端 meta.json

    // 默认样式（从 graph.json）
    defaultColor: node.defaultColor,
    defaultSize: node.defaultSize,
    defaultShape: node.defaultShape,

    // 用户覆盖（从 meta.json）
    color: node.meta.color,
    size: node.meta.size,
    shape: node.meta.shape,
    effect: node.meta.effect,

    // position 已移至 canvas.json，不再从 node.meta 读取
    pinned: node.meta.pinned ?? false,
    visible: true, // visibility is managed by canvas.json, not meta.json
  }
}

/**
 * 将后端 Edge 转换为 AstrolabeEdge
 */
function backendEdgeToAstrolabe(edge: Edge): AstrolabeEdge {
  return {
    id: edge.id,
    source: edge.source,
    target: edge.target,
    fromLean: edge.fromLean,

    // 默认样式（从 graph.json）
    defaultColor: edge.defaultColor,
    defaultWidth: edge.defaultWidth,
    defaultStyle: edge.defaultStyle,

    // 用户覆盖（从 meta.json）
    color: edge.meta?.color,
    width: edge.meta?.width,
    style: edge.meta?.style,
    effect: edge.meta?.effect,

    visible: edge.visible ?? true,
  }
}

export function useGraphData(projectPath: string): GraphData {
  const [nodes, setNodes] = useState<AstrolabeNode[]>([])
  const [edges, setEdges] = useState<AstrolabeEdge[]>([])
  const [loading, setLoading] = useState(false)
  const [projectStatus, setProjectStatus] = useState<ProjectStatus | null>(null)
  const [fileDiagnostics, setFileDiagnostics] = useState<Map<string, DiagnosticItem[]>>(new Map())
  const loadedRef = useRef(false)

  // 检查项目状态
  const recheckStatus = useCallback(async () => {
    if (!projectPath) return
    try {
      const status = await checkProjectStatus(projectPath)
      setProjectStatus(status)
      return status
    } catch (err) {
      console.error('[useGraphData] Check status failed:', err)
      return null
    }
  }, [projectPath])

  const loadGraph = useCallback(async () => {
    if (!projectPath || loadedRef.current) return
    loadedRef.current = true

    setLoading(true)

    try {
      // 先检查状态
      const status = await recheckStatus()

      // 如果需要初始化或不支持，不加载项目
      if (status?.needsInit || status?.notSupported) {
        console.log('[useGraphData] Project needs initialization or not supported')
        setLoading(false)
        return
      }

      // Call backend API to load project
      const response = await loadProject(projectPath)

      // Convert backend nodes to AstrolabeNode
      const astrolabeNodes = response.nodes.map(backendNodeToAstrolabe)
      const astrolabeEdges = response.edges.map(backendEdgeToAstrolabe)

      setNodes(astrolabeNodes)
      setEdges(astrolabeEdges)

      console.log(`[useGraphData] Loaded ${astrolabeNodes.length} nodes and ${astrolabeEdges.length} edges from backend`)

    } catch (err) {
      console.error('Failed to load graph from backend:', err)
    } finally {
      setLoading(false)
    }
  }, [projectPath, recheckStatus])

  useEffect(() => {
    loadGraph()
  }, [loadGraph])

  const reload = useCallback(async () => {
    loadedRef.current = false
    setNodes([])
    setEdges([])
    setLoading(true)

    try {
      // Call backend refresh API
      await refreshProject(projectPath)
      // Then reload the data
      const response = await loadProject(projectPath)

      const astrolabeNodes = response.nodes.map(backendNodeToAstrolabe)
      const astrolabeEdges = response.edges.map(backendEdgeToAstrolabe)

      setNodes(astrolabeNodes)
      setEdges(astrolabeEdges)

      console.log(`[useGraphData] Reloaded ${astrolabeNodes.length} nodes and ${astrolabeEdges.length} edges`)
    } catch (err) {
      console.error('Failed to reload graph:', err)
    } finally {
      setLoading(false)
    }
  }, [projectPath])

  // Meta 刷新：只重新加载数据，不重置状态
  const reloadMeta = useCallback(async () => {
    if (!projectPath) return
    try {
      const response = await loadProject(projectPath)

      const astrolabeNodes = response.nodes.map(backendNodeToAstrolabe)
      const astrolabeEdges = response.edges.map(backendEdgeToAstrolabe)

      setNodes(astrolabeNodes)
      setEdges(astrolabeEdges)

      console.log(`[useGraphData] Meta refreshed: ${astrolabeNodes.length} nodes`)
    } catch (err) {
      console.error('Failed to reload meta:', err)
    }
  }, [projectPath])

  // WebSocket 监听文件变化
  useFileWatch(projectPath, {
    onRefresh: reload,       // .ilean 变化 → 完整重载
    onMetaRefresh: reloadMeta, // meta.json 变化 → 只刷新 meta
  })

  // 处理 LSP 实时状态更新
  const handleStatusUpdate = useCallback((update: StatusUpdate) => {
    // 将 LSP 状态映射到 AstrolabeNode 状态
    let newStatus: 'proven' | 'sorry' | 'error' | 'stated' | 'unknown' = 'unknown'
    if (update.status === 'proven') newStatus = 'proven'
    else if (update.status === 'sorry') newStatus = 'sorry'
    else if (update.status === 'error') newStatus = 'error'

    // 更新节点状态
    setNodes(prevNodes => prevNodes.map(node =>
      node.id === update.nodeId
        ? { ...node, status: newStatus }
        : node
    ))

    console.log(`[useGraphData] LSP status update: ${update.nodeId} -> ${newStatus}`)
  }, [])

  // 处理诊断更新 - 使用防抖减少频繁更新
  const diagnosticsBufferRef = useRef<Map<string, DiagnosticItem[]>>(new Map())
  const diagnosticsFlushTimeoutRef = useRef<NodeJS.Timeout | null>(null)
  const DIAGNOSTICS_DEBOUNCE_MS = 150  // 150ms 防抖

  const handleDiagnosticsUpdate = useCallback((update: DiagnosticsUpdate) => {
    // 先存入 buffer
    diagnosticsBufferRef.current.set(update.filePath, update.diagnostics)

    // 清除之前的定时器
    if (diagnosticsFlushTimeoutRef.current) {
      clearTimeout(diagnosticsFlushTimeoutRef.current)
    }

    // 设置新的定时器，批量更新
    diagnosticsFlushTimeoutRef.current = setTimeout(() => {
      const buffer = diagnosticsBufferRef.current
      if (buffer.size > 0) {
        setFileDiagnostics(prev => {
          const next = new Map(prev)
          buffer.forEach((diagnostics, filePath) => {
            next.set(filePath, diagnostics)
          })
          return next
        })
        console.log(`[useGraphData] Diagnostics batch update: ${buffer.size} files`)
        diagnosticsBufferRef.current = new Map()  // 清空 buffer
      }
    }, DIAGNOSTICS_DEBOUNCE_MS)
  }, [])

  // 处理 LSP 停止：清空所有状态
  const handleLspStopped = useCallback(() => {
    // 清空所有节点的状态（设为 unknown，不显示状态环）
    setNodes(prevNodes => prevNodes.map(node => ({
      ...node,
      status: 'unknown' as const
    })))

    // 清空所有诊断信息
    setFileDiagnostics(new Map())

    console.log('[useGraphData] LSP stopped, cleared all node statuses and diagnostics')
  }, [])

  // WebSocket 监听 LSP 状态更新
  useStatusWatch(projectPath, {
    onStatusUpdate: handleStatusUpdate,
    onDiagnosticsUpdate: handleDiagnosticsUpdate,
    onLspStopped: handleLspStopped,
  })

  // ============================================
  // 兼容旧代码：转换为旧类型
  // 使用优先级：用户覆盖 > 默认值
  // ============================================
  const legacyNodes: GraphNode[] = nodes.map(node => ({
    id: node.id,
    name: node.name,
    type: node.kind,
    status: node.status,
    leanFilePath: node.leanFile?.path,
    leanLineNumber: node.leanFile?.line,
    notes: node.notes,  // 用户笔记
    customColor: node.color ?? node.defaultColor,
    customSize: node.size ?? node.defaultSize,
    customEffect: node.effect,
    x: node.position?.x,
    y: node.position?.y,
    z: node.position?.z,
  }))

  const links: GraphLink[] = edges.map(edge => ({
    source: edge.source,
    target: edge.target,
    type: 'lean',
  }))

  return {
    nodes,
    edges,
    legacyNodes,
    links,
    loading,
    reload,
    reloadMeta,  // Expose for manual refresh after meta updates
    projectStatus,
    needsInit: projectStatus?.needsInit ?? false,
    notSupported: projectStatus?.notSupported ?? false,
    recheckStatus,
    fileDiagnostics,
  }
}
