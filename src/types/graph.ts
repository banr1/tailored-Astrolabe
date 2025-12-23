/**
 * Astrolabe Graph Types
 *
 * 统一的 Node 和 Edge 类型定义
 * 这是整个项目中 Node/Edge 的唯一类型来源
 */

// ============================================
// 基础枚举类型
// ============================================

export type NodeKind =
  | 'theorem'
  | 'lemma'
  | 'definition'
  | 'proposition'
  | 'corollary'
  | 'axiom'
  | 'conjecture'
  | 'example'
  | 'custom'  // 虚构节点

export type NodeStatus =
  | 'proven'   // 证明完成，无 sorry
  | 'sorry'    // 有 sorry，证明未完成
  | 'error'    // 有编译错误
  | 'stated'   // 只有声明，无证明内容
  | 'unknown'  // 状态未知

// ============================================
// 文件位置
// ============================================

export interface FileLocation {
  path: string
  line: number
}

// ============================================
// Node 类型
// ============================================

export interface AstrolabeNode {
  // 身份标识
  id: string
  name: string

  // 分类
  kind: NodeKind
  status: NodeStatus

  // Lean 文件位置
  leanFile?: FileLocation

  // 内容（来自 meta.json 用户编辑）
  notes?: string         // 用户笔记

  // 默认样式（根据 kind 从 theme 获取）
  defaultColor: string
  defaultSize: number
  defaultShape: string

  // 视觉样式覆盖（来自 meta.json 用户编辑）
  color?: string
  size?: number
  shape?: string
  effect?: string

  // 布局
  position?: { x: number; y: number; z: number }  // 3D 位置（可选，从后端获取）
  pinned: boolean
  visible: boolean
}

// ============================================
// Edge 类型
// ============================================

export interface AstrolabeEdge {
  // 身份标识（source-target 组合）
  id: string
  source: string
  target: string

  // 来源标记
  fromLean: boolean  // 来自 Lean 代码分析

  // 默认样式（根据 fromLean 从 theme 获取）
  defaultColor: string
  defaultWidth: number
  defaultStyle: string  // 'solid' | 'dashed' | 'polyline'

  // 视觉样式覆盖（来自 meta.json 用户编辑）
  color?: string
  width?: number
  style?: string
  effect?: string
  notes?: string
  visible: boolean
}

// ============================================
// 兼容旧代码的类型别名（过渡期使用）
// ============================================

/** @deprecated 使用 AstrolabeNode 代替 */
export interface GraphNode {
  id: string
  name: string
  type: NodeKind  // 旧代码用 type，新代码用 kind
  status: NodeStatus
  leanFilePath?: string
  leanLineNumber?: number
  notes?: string  // 用户笔记
  customColor?: string
  customSize?: number
  customEffect?: string
  x?: number
  y?: number
  z?: number
}

/** @deprecated 使用 AstrolabeEdge 代替 */
export interface GraphLink {
  source: string
  target: string
  type?: 'latex' | 'lean' | 'both'
}

// ============================================
// 转换函数
// ============================================

/**
 * 将旧的 GraphNode 转换为新的 AstrolabeNode
 */
export function toAstrolabeNode(old: GraphNode): AstrolabeNode {
  return {
    id: old.id,
    name: old.name,
    kind: old.type,
    status: old.status,
    leanFile: old.leanFilePath ? { path: old.leanFilePath, line: old.leanLineNumber ?? 0 } : undefined,
    notes: old.notes,
    // 默认样式
    defaultColor: old.customColor ?? '#888888',
    defaultSize: old.customSize ?? 1.0,
    defaultShape: 'sphere',
    // 用户覆盖
    color: old.customColor,
    size: old.customSize,
    position: (old.x !== undefined && old.y !== undefined && old.z !== undefined)
      ? { x: old.x, y: old.y, z: old.z }
      : undefined,
    pinned: false,
    visible: true,
  }
}

/**
 * 将新的 AstrolabeNode 转换为旧的 GraphNode（兼容旧代码）
 */
export function toGraphNode(node: AstrolabeNode): GraphNode {
  return {
    id: node.id,
    name: node.name,
    type: node.kind,
    status: node.status,
    leanFilePath: node.leanFile?.path,
    leanLineNumber: node.leanFile?.line,
    notes: node.notes,
    customColor: node.color,
    customSize: node.size,
    x: node.position?.x,
    y: node.position?.y,
    z: node.position?.z,
  }
}

/**
 * 将旧的 GraphLink 转换为新的 AstrolabeEdge
 */
export function toAstrolabeEdge(old: GraphLink): AstrolabeEdge {
  const fromLean = old.type === 'lean' || old.type === 'both'
  return {
    id: `${old.source}->${old.target}`,
    source: old.source,
    target: old.target,
    fromLean,
    // 默认样式
    defaultColor: fromLean ? '#2ecc71' : '#888888',
    defaultWidth: fromLean ? 1.0 : 0.8,
    defaultStyle: fromLean ? 'solid' : 'dashed',
    visible: true,
  }
}

/**
 * 将新的 AstrolabeEdge 转换为旧的 GraphLink（兼容旧代码）
 */
export function toGraphLink(edge: AstrolabeEdge): GraphLink {
  return {
    source: edge.source,
    target: edge.target,
    type: 'lean',
  }
}
