/**
 * Astrolabe Graph Types
 * 统一的 Node 和 Edge 类型定义
 *
 * 数据来源：
 * - Lean 文件（真理源）：id, name, kind, filePath, lineNumber, content, status, references
 * - .astrolabe/meta.json（用户编辑）：meta
 */

// ============================================
// 基础枚举类型
// ============================================

export type NodeKind =
  | "theorem"
  | "lemma"
  | "definition"
  | "proposition"
  | "corollary"
  | "axiom"
  | "conjecture"
  | "example"
  | "structure"
  | "class"
  | "instance"
  | "inductive"
  | "custom";  // 虚构节点

export type ProofStatus =
  | "proven"  // Lean 中找到，无 sorry
  | "sorry"   // Lean 中找到，有 sorry
  | "error"   // 有错误
  | "unknown"; // 被引用但未定义

// ============================================
// NodeMeta 类型（来自 .astrolabe/meta.json）
// ============================================

export interface NodeMeta {
  // 显示
  label?: string;
  color?: string;
  size?: number;
  shape?: string;
  effect?: string;

  // 位置
  position?: [number, number, number];
  pinned?: boolean;

  // 内容
  notes?: string;
  tags?: string[];
}

// ============================================
// Node 类型（匹配 Python Node.to_dict() 输出）
// ============================================

export interface Node {
  // === 来自 Lean（真理源，只读）===
  id: string;
  name: string;
  kind: NodeKind;
  filePath: string;
  lineNumber: number;
  status: ProofStatus;
  references: string[];

  // === 统计字段（计算得出）===
  dependsOnCount: number;
  usedByCount: number;
  depth: number;

  // === 默认样式（根据 kind 从 theme 获取）===
  defaultColor: string;
  defaultSize: number;
  defaultShape: string;

  // === 来自 .astrolabe/meta.json（用户可编辑）===
  meta: NodeMeta;
}

// ============================================
// EdgeMeta 类型（来自 .astrolabe/meta.json）
// ============================================

export interface EdgeMeta {
  width?: number;
  color?: string;
  style?: string;  // 'solid' | 'dashed' | 'polyline'
  effect?: string;
  notes?: string;
}

// ============================================
// Edge 类型（匹配 Python Edge.to_dict() 输出）
// ============================================

export interface Edge {
  id: string;
  source: string;
  target: string;
  fromLean: boolean;
  visible?: boolean;

  // === 默认样式（根据 fromLean 从 theme 获取）===
  defaultColor: string;
  defaultWidth: number;
  defaultStyle: string;  // 'solid' | 'dashed' | 'polyline'

  meta: EdgeMeta;
}

// ============================================
// API 请求/响应类型
// ============================================

export interface NodeMetaUpdate {
  label?: string;
  color?: string;
  size?: number;
  shape?: string;
  effect?: string;
  position?: [number, number, number];
  pinned?: boolean;
  notes?: string;
  tags?: string[];
}

export interface ProjectStats {
  total_nodes: number;
  total_edges: number;
  by_kind: Record<string, number>;
  by_status: Record<string, number>;
}

export interface ProjectData {
  path: string;
  nodes: Node[];
  edges: Edge[];
  stats?: ProjectStats;
}

export interface ProjectStatus {
  exists: boolean;
  hasLakefile: boolean;
  hasLakeCache: boolean;
  usesMathlib: boolean;
  leanFileCount: number;
  needsInit: boolean;
  notSupported: boolean;
  message: string;
}
