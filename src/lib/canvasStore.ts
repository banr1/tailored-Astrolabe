/**
 * Canvas Store - 画布状态管理
 *
 * 管理用户画布：显示哪些节点、自定义节点/边、位置
 */

import { create } from 'zustand'

const API_BASE = 'http://127.0.0.1:8765'

export interface SearchResult {
  id: string
  name: string
  kind: string
  filePath: string
  lineNumber: number
  status: string
  dependsOnCount: number
  usedByCount: number
  depth: number
}

export interface NodeDeps {
  nodeId: string
  dependsOn: { id: string; name: string; kind: string }[]
  usedBy: { id: string; name: string; kind: string }[]
}

// 虚构节点类型（数据保存在 meta.json，画布可见性由 visibleNodes[] 控制）
export interface CustomNode {
  id: string
  name: string
  kind: 'custom'
  notes?: string
}

// 虚构边类型
export interface CustomEdge {
  id: string
  source: string
  target: string
  notes?: string
  style?: string
  effect?: string
  width?: number
  color?: string
}

// 3D 位置类型
export interface Position3D {
  x: number
  y: number
  z: number
}

interface CanvasState {
  // 当前项目路径
  projectPath: string | null

  // 画布状态
  visibleNodes: string[]  // 显示的 ilean 节点 ID
  customNodes: CustomNode[]      // 用户自定义节点
  customEdges: CustomEdge[]      // 用户自定义边
  positions: Record<string, Position3D>  // 3D 位置 {x, y, z}

  // 搜索
  searchQuery: string
  searchResults: SearchResult[]
  isSearching: boolean

  // 操作
  setProjectPath: (path: string) => void
  loadCanvas: () => Promise<void>
  saveCanvas: () => Promise<void>

  addNode: (nodeId: string) => Promise<void>
  removeNode: (nodeId: string) => Promise<void>
  clearCanvas: () => Promise<void>

  updatePosition: (nodeId: string, x: number, y: number, z: number) => void
  updatePositions: (positions: Record<string, Position3D>) => Promise<void>

  search: (query: string) => Promise<void>
  setSearchQuery: (query: string) => void

  getNodeDeps: (nodeId: string) => Promise<NodeDeps | null>
  addNodeWithDeps: (nodeId: string) => Promise<void>
  addNodes: (nodeIds: string[]) => Promise<void>

  // 虚构节点/边操作
  addCustomNode: (id: string, name: string) => Promise<CustomNode | null>
  updateCustomNode: (nodeId: string, updates: Partial<CustomNode>) => Promise<void>
  removeCustomNode: (nodeId: string) => Promise<void>
  addCustomEdge: (source: string, target: string) => Promise<CustomEdge | null>
  removeCustomEdge: (edgeId: string) => Promise<void>

  // 统一删除节点（删除 meta + 从画布移除）
  deleteNodeWithMeta: (nodeId: string) => Promise<void>

  // Reset all data (canvas + meta) - destructive operation
  resetAllData: () => Promise<void>
}

export const useCanvasStore = create<CanvasState>((set, get) => ({
  projectPath: null,
  visibleNodes: [],
  customNodes: [],
  customEdges: [],
  positions: {},
  searchQuery: '',
  searchResults: [],
  isSearching: false,

  setProjectPath: (path) => set({ projectPath: path }),

  loadCanvas: async () => {
    const { projectPath } = get()
    if (!projectPath) return

    try {
      // 并行加载 canvas, user_nodes, user_edges
      const [canvasRes, customNodesRes, customEdgesRes] = await Promise.all([
        fetch(`${API_BASE}/api/canvas?path=${encodeURIComponent(projectPath)}`),
        fetch(`${API_BASE}/api/project/user-nodes?path=${encodeURIComponent(projectPath)}`),
        fetch(`${API_BASE}/api/project/user-edges?path=${encodeURIComponent(projectPath)}`),
      ])

      if (!canvasRes.ok) throw new Error('Failed to load canvas')

      const canvasData = await canvasRes.json()
      const customNodesData = customNodesRes.ok ? await customNodesRes.json() : { nodes: [] }
      const customEdgesData = customEdgesRes.ok ? await customEdgesRes.json() : { edges: [] }

      set({
        visibleNodes: canvasData.visible_nodes || [],
        customNodes: customNodesData.nodes || [],
        customEdges: customEdgesData.edges || [],
        positions: canvasData.positions || {},
      })
      console.log('[CanvasStore] Loaded canvas:', canvasData.visible_nodes?.length || 0, 'nodes,', customNodesData.nodes?.length || 0, 'custom nodes,', customEdgesData.edges?.length || 0, 'custom edges')
    } catch (e) {
      console.error('[CanvasStore] Load failed:', e)
    }
  },

  saveCanvas: async () => {
    const { projectPath, visibleNodes, positions } = get()
    if (!projectPath) return

    try {
      // custom_nodes 和 custom_edges 不再保存到 canvas（它们存在 meta.json 里）
      await fetch(`${API_BASE}/api/canvas`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          path: projectPath,
          visible_nodes: visibleNodes,
          positions,
        }),
      })
      console.log('[CanvasStore] Saved canvas')
    } catch (e) {
      console.error('[CanvasStore] Save failed:', e)
    }
  },

  addNode: async (nodeId) => {
    const { projectPath, visibleNodes } = get()
    if (!projectPath || visibleNodes.includes(nodeId)) return

    try {
      const res = await fetch(`${API_BASE}/api/canvas/add`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, node_id: nodeId }),
      })

      if (!res.ok) throw new Error('Failed to add node')

      const data = await res.json()
      set({
        visibleNodes: data.visible_nodes || [],
        positions: data.positions || {},
      })
      console.log('[CanvasStore] Added node:', nodeId)
    } catch (e) {
      console.error('[CanvasStore] Add node failed:', e)
    }
  },

  removeNode: async (nodeId) => {
    const { projectPath } = get()
    if (!projectPath) return

    try {
      const res = await fetch(`${API_BASE}/api/canvas/remove`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, node_id: nodeId }),
      })

      if (!res.ok) throw new Error('Failed to remove node')

      const data = await res.json()
      set({
        visibleNodes: data.visible_nodes || [],
        positions: data.positions || {},
      })
      console.log('[CanvasStore] Removed node:', nodeId)
    } catch (e) {
      console.error('[CanvasStore] Remove node failed:', e)
    }
  },

  clearCanvas: async () => {
    const { projectPath } = get()
    if (!projectPath) return

    try {
      await fetch(`${API_BASE}/api/canvas/clear?path=${encodeURIComponent(projectPath)}`, {
        method: 'POST',
      })

      set({
        visibleNodes: [],
        customNodes: [],
        customEdges: [],
        positions: {},
      })
      console.log('[CanvasStore] Cleared canvas')
    } catch (e) {
      console.error('[CanvasStore] Clear failed:', e)
    }
  },

  updatePosition: (nodeId, x, y, z) => {
    set((state) => ({
      positions: { ...state.positions, [nodeId]: { x, y, z } },
    }))
  },

  updatePositions: async (positions) => {
    const { projectPath } = get()
    if (!projectPath) return

    // 本地更新
    set((state) => ({
      positions: { ...state.positions, ...positions },
    }))

    // 保存到后端
    try {
      await fetch(`${API_BASE}/api/canvas/positions`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, positions }),
      })
    } catch (e) {
      console.error('[CanvasStore] Update positions failed:', e)
    }
  },

  search: async (query) => {
    const { projectPath } = get()
    if (!projectPath) {
      set({ searchResults: [], isSearching: false })
      return
    }

    set({ isSearching: true, searchQuery: query })

    try {
      // 空查询时获取所有节点，否则搜索
      const url = query.trim()
        ? `${API_BASE}/api/project/search?path=${encodeURIComponent(projectPath)}&q=${encodeURIComponent(query)}&limit=100`
        : `${API_BASE}/api/project/search?path=${encodeURIComponent(projectPath)}&q=&limit=10000`

      const res = await fetch(url)

      if (!res.ok) throw new Error('Search failed')

      const data = await res.json()
      set({
        searchResults: data.results.map((r: any) => ({
          id: r.id,
          name: r.name,
          kind: r.kind,
          filePath: r.filePath,
          lineNumber: r.lineNumber,
          status: r.status,
          dependsOnCount: r.dependsOnCount ?? 0,
          usedByCount: r.usedByCount ?? 0,
          depth: r.depth ?? 0,
        })),
        isSearching: false,
      })
    } catch (e) {
      console.error('[CanvasStore] Search failed:', e)
      set({ searchResults: [], isSearching: false })
    }
  },

  setSearchQuery: (query) => set({ searchQuery: query }),

  getNodeDeps: async (nodeId) => {
    const { projectPath } = get()
    if (!projectPath) return null

    try {
      const res = await fetch(
        `${API_BASE}/api/project/node/${encodeURIComponent(nodeId)}/deps?path=${encodeURIComponent(projectPath)}`
      )

      if (!res.ok) return null

      const data = await res.json()
      return {
        nodeId: data.node_id,
        dependsOn: data.depends_on || [],
        usedBy: data.used_by || [],
      }
    } catch (e) {
      console.error('[CanvasStore] Get deps failed:', e)
      return null
    }
  },

  addNodeWithDeps: async (nodeId) => {
    const { addNode, getNodeDeps } = get()

    // 先添加主节点
    await addNode(nodeId)

    // 获取依赖并添加
    const deps = await getNodeDeps(nodeId)
    if (deps) {
      // 添加依赖的节点
      for (const dep of deps.dependsOn) {
        await addNode(dep.id)
      }
      // 添加被使用的节点
      for (const user of deps.usedBy) {
        await addNode(user.id)
      }
    }
  },

  // 批量添加多个节点到画布
  addNodes: async (nodeIds: string[]) => {
    const { projectPath, visibleNodes } = get()
    if (!projectPath) return

    // 过滤出尚未在画布上的节点
    const newNodeIds = nodeIds.filter(id => !visibleNodes.includes(id))
    if (newNodeIds.length === 0) return

    try {
      const res = await fetch(`${API_BASE}/api/canvas/add-batch`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, node_ids: newNodeIds }),
      })

      if (!res.ok) throw new Error('Failed to add nodes')

      const data = await res.json()
      set({
        visibleNodes: data.visible_nodes || [],
        positions: data.positions || {},
      })
      console.log('[CanvasStore] Added nodes:', newNodeIds.length)
    } catch (e) {
      console.error('[CanvasStore] Add nodes failed:', e)
    }
  },

  // ============================================
  // 虚构节点/边操作
  // ============================================

  addCustomNode: async (id, name) => {
    const { projectPath, customNodes, addNode } = get()
    if (!projectPath) return null

    try {
      const res = await fetch(`${API_BASE}/api/project/user-node`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, node_id: id, name, kind: 'custom' }),
      })

      if (!res.ok) {
        const error = await res.json()
        console.error('[CanvasStore] Add custom node failed:', error)
        return null
      }

      const data = await res.json()
      // 新 API 直接返回 node 对象
      const newNode: CustomNode = {
        id: data.node.id,
        name: data.node.name,
        kind: 'custom' as const,
        notes: data.node.notes,
      }
      set({ customNodes: [...customNodes, newNode] })

      // 自动加入画布 visibleNodes[]
      await addNode(newNode.id)
      console.log('[CanvasStore] Added custom node to canvas:', id)

      return newNode
    } catch (e) {
      console.error('[CanvasStore] Add custom node failed:', e)
      return null
    }
  },

  updateCustomNode: async (nodeId, updates) => {
    const { projectPath, customNodes } = get()
    if (!projectPath) return

    try {
      const res = await fetch(`${API_BASE}/api/project/user-node/${encodeURIComponent(nodeId)}`, {
        method: 'PATCH',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, ...updates }),
      })

      if (!res.ok) throw new Error('Failed to update custom node')

      const data = await res.json()
      // 更新本地状态（可见性由 visibleNodes[] 控制，不在这里更新）
      const updatedNodes = customNodes.map(node =>
        node.id === nodeId
          ? {
              ...node,
              name: data.node?.name ?? node.name,
              notes: data.node?.notes ?? node.notes,
            }
          : node
      )
      set({ customNodes: updatedNodes })
      console.log('[CanvasStore] Updated custom node:', nodeId)
    } catch (e) {
      console.error('[CanvasStore] Update custom node failed:', e)
    }
  },

  removeCustomNode: async (nodeId) => {
    const { projectPath, customNodes, customEdges } = get()
    if (!projectPath) return

    try {
      const res = await fetch(
        `${API_BASE}/api/project/user-node/${encodeURIComponent(nodeId)}?path=${encodeURIComponent(projectPath)}`,
        { method: 'DELETE' }
      )

      if (!res.ok) throw new Error('Failed to remove custom node')

      // 本地删除节点
      const filteredNodes = customNodes.filter(node => node.id !== nodeId)
      // 级联删除相关的边
      const filteredEdges = customEdges.filter(edge => edge.source !== nodeId && edge.target !== nodeId)
      set({ customNodes: filteredNodes, customEdges: filteredEdges })
      console.log('[CanvasStore] Removed custom node:', nodeId)
    } catch (e) {
      console.error('[CanvasStore] Remove custom node failed:', e)
    }
  },

  addCustomEdge: async (source, target) => {
    const { projectPath, customEdges } = get()
    if (!projectPath) return null

    try {
      const res = await fetch(`${API_BASE}/api/project/user-edge`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ path: projectPath, source, target }),
      })

      if (!res.ok) {
        const error = await res.json()
        console.error('[CanvasStore] Add custom edge failed:', error)
        return null
      }

      const data = await res.json()
      // 新 API 直接返回 edge 对象
      const newEdge: CustomEdge = {
        id: data.edge.id,
        source: data.edge.source,
        target: data.edge.target,
        notes: data.edge.notes,
        style: data.edge.style,
        effect: data.edge.effect,
        width: data.edge.width,
        color: data.edge.color,
      }
      set({ customEdges: [...customEdges, newEdge] })
      console.log('[CanvasStore] Added custom edge:', newEdge.id)

      return newEdge
    } catch (e) {
      console.error('[CanvasStore] Add custom edge failed:', e)
      return null
    }
  },

  removeCustomEdge: async (edgeId) => {
    const { projectPath, customEdges } = get()
    if (!projectPath) return

    try {
      const res = await fetch(
        `${API_BASE}/api/project/user-edge/${encodeURIComponent(edgeId)}?path=${encodeURIComponent(projectPath)}`,
        { method: 'DELETE' }
      )

      if (!res.ok) throw new Error('Failed to remove custom edge')

      // 本地删除边
      const filteredEdges = customEdges.filter(edge => edge.id !== edgeId)
      set({ customEdges: filteredEdges })
      console.log('[CanvasStore] Removed custom edge:', edgeId)
    } catch (e) {
      console.error('[CanvasStore] Remove custom edge failed:', e)
    }
  },

  // 统一删除节点：删除 meta + 从画布移除
  // 对所有节点类型统一处理（custom 和 Lean 节点）
  deleteNodeWithMeta: async (nodeId) => {
    const { projectPath, removeNode, customNodes, customEdges } = get()
    if (!projectPath) return

    try {
      // 1. 删除节点的 meta 信息
      await fetch(
        `${API_BASE}/api/project/node/${encodeURIComponent(nodeId)}/meta?path=${encodeURIComponent(projectPath)}`,
        { method: 'DELETE' }
      )
      console.log('[CanvasStore] Deleted node meta:', nodeId)

      // 2. 如果是 custom 节点，还需要删除节点本身
      const isCustomNode = nodeId.startsWith('user-') || customNodes.some(n => n.id === nodeId)
      if (isCustomNode) {
        await fetch(
          `${API_BASE}/api/project/user-node/${encodeURIComponent(nodeId)}?path=${encodeURIComponent(projectPath)}`,
          { method: 'DELETE' }
        )
        // 本地删除 custom 节点和相关边
        const filteredNodes = customNodes.filter(node => node.id !== nodeId)
        const filteredEdges = customEdges.filter(edge => edge.source !== nodeId && edge.target !== nodeId)
        set({ customNodes: filteredNodes, customEdges: filteredEdges })
        console.log('[CanvasStore] Deleted custom node:', nodeId)
      }

      // 3. 从画布移除
      await removeNode(nodeId)
      console.log('[CanvasStore] Deleted node with meta:', nodeId)
    } catch (e) {
      console.error('[CanvasStore] Delete node with meta failed:', e)
    }
  },

  resetAllData: async () => {
    const { projectPath } = get()
    if (!projectPath) return

    try {
      // Delete entire .astrolabe directory, forcing re-parse from .ilean
      await fetch(`${API_BASE}/api/reset?path=${encodeURIComponent(projectPath)}`, {
        method: 'POST',
      })

      set({
        visibleNodes: [],
        customNodes: [],
        customEdges: [],
        positions: {},
      })
      console.log('[CanvasStore] Reset all data (deleted .astrolabe, will re-parse on reload)')
    } catch (e) {
      console.error('[CanvasStore] Reset all data failed:', e)
    }
  },
}))
