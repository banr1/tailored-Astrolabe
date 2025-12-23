/**
 * Zustand Store - 只管 UI 状态
 *
 * 数据来自后端 API，不做转换，直接使用
 * 类型统一从 @/types/node 导入
 */

import { create } from 'zustand'
import type { Node, Edge, NodeMeta, EdgeMeta, ProjectData, ProjectStats, ProjectStatus } from '@/types/node'
import { loadProject as apiLoadProject, checkProjectStatus } from '@/lib/api'

// 重导出类型供其他模块使用
export type { Node, Edge, NodeMeta, EdgeMeta, ProjectData, ProjectStats, ProjectStatus }

// ============================================
// UI 状态
// ============================================

export type ViewMode = '2d' | '3d'

interface UIState {
  // 项目
  projectPath: string | null
  projectData: ProjectData | null
  projectStatus: ProjectStatus | null
  loading: boolean
  error: string | null

  // UI
  selectedNodeId: string | null
  viewMode: ViewMode
  infoPanelOpen: boolean
  searchPanelOpen: boolean

  // 方法
  loadProject: (path: string) => Promise<void>
  checkStatus: (path: string) => Promise<ProjectStatus | null>
  selectNode: (id: string | null) => void
  setViewMode: (mode: ViewMode) => void
  toggleInfoPanel: () => void
  toggleSearchPanel: () => void

  // 获取选中的节点对象
  getSelectedNode: () => Node | null
}

// ============================================
// Store
// ============================================

export const useStore = create<UIState>((set, get) => ({
  // 初始状态
  projectPath: null,
  projectData: null,
  projectStatus: null,
  loading: false,
  error: null,
  selectedNodeId: null,
  viewMode: '2d',
  infoPanelOpen: true,
  searchPanelOpen: true,

  // 检查项目状态
  checkStatus: async (path: string) => {
    try {
      const status = await checkProjectStatus(path)
      set({ projectStatus: status })
      return status
    } catch (e) {
      console.error('[store] checkStatus failed:', e)
      return null
    }
  },

  // 加载项目
  loadProject: async (path: string) => {
    set({ loading: true, error: null, projectPath: path })

    try {
      // 先检查状态
      const status = await get().checkStatus(path)
      if (status?.needsInit || status?.notSupported) {
        set({ loading: false })
        return
      }

      // 加载项目数据
      const data = await apiLoadProject(path)
      set({ projectData: data, loading: false })
      console.log(`[store] Loaded ${data.nodes.length} nodes, ${data.edges.length} edges`)

    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Unknown error'
      set({ error: msg, loading: false })
      console.error('[store] loadProject failed:', msg)
    }
  },

  // 选中节点
  selectNode: (id) => set({ selectedNodeId: id }),

  // 视图模式
  setViewMode: (mode) => set({ viewMode: mode }),

  // 面板切换
  toggleInfoPanel: () => set((s) => ({ infoPanelOpen: !s.infoPanelOpen })),
  toggleSearchPanel: () => set((s) => ({ searchPanelOpen: !s.searchPanelOpen })),

  // 获取选中的节点对象
  getSelectedNode: () => {
    const { projectData, selectedNodeId } = get()
    if (!projectData || !selectedNodeId) return null
    return projectData.nodes.find((n) => n.id === selectedNodeId) || null
  },
}))

// ============================================
// 颜色常量
// ============================================

// 与 assets/themes/default.json 保持一致
export const KIND_COLORS: Record<string, string> = {
  theorem: '#A855F7',
  lemma: '#6366F1',
  definition: '#FBBF24',
  axiom: '#FB923C',
  structure: '#2DD4BF',
  class: '#4ADE80',
  instance: '#38BDF8',
  inductive: '#F472B6',
  example: '#818CF8',
  custom: '#A1A1AA',  // 灰色，与画布保持一致
  unknown: '#A1A1AA',
}

export const STATUS_COLORS: Record<string, string> = {
  proven: '#2ecc71',
  sorry: '#e67e22',
  error: '#e74c3c',
  unknown: '#95a5a6',
}

export function getNodeColor(node: Node): string {
  // 优先级：用户自定义 > 后端默认样式 > 本地 KIND_COLORS 回退
  return node.meta?.color || node.defaultColor || KIND_COLORS[node.kind.toLowerCase()] || KIND_COLORS.unknown
}

export function getStatusColor(status: string): string {
  return STATUS_COLORS[status] || STATUS_COLORS.unknown
}
