/**
 * 统一的证明状态配置
 * 用于 Monaco Editor glyph 图标和 3D 节点状态环的一致性渲染
 */

export const PROOF_STATUS_CONFIG = {
  proven: {
    color: '#00F5D4',     // 璇玑青
    symbol: '🜲',
    label: 'Verified',
    ring: { type: 'full' as const, animated: false, glow: true }
  },
  sorry: {
    color: '#F4D35E',     // 衡光金
    symbol: '⚝',
    label: 'Contains sorry',
    ring: { type: 'dashed' as const, animated: true, speed: 0.5 }
  },
  error: {
    color: '#EF476F',     // 离位朱
    symbol: '☾',
    label: 'Has errors',
    ring: { type: 'arc' as const, animated: true, speed: 0.8, arcLength: Math.PI }  // 旋转半环
  },
  stated: {
    color: '#888888',
    symbol: null,
    label: 'Stated',
    ring: null
  },
  unknown: {
    color: '#95a5a6',
    symbol: null,
    label: 'Unknown',
    ring: null
  }
} as const

export type ProofStatusType = keyof typeof PROOF_STATUS_CONFIG

export type RingType = 'full' | 'dashed' | 'arc'

export interface RingConfig {
  type: RingType
  animated: boolean
  glow?: boolean
  speed?: number
  arcLength?: number
}

/**
 * 获取状态配置
 */
export function getStatusConfig(status: ProofStatusType) {
  return PROOF_STATUS_CONFIG[status] ?? PROOF_STATUS_CONFIG.unknown
}

/**
 * 获取状态颜色
 */
export function getStatusColor(status: ProofStatusType): string {
  return getStatusConfig(status).color
}

/**
 * 获取状态环配置
 */
export function getStatusRingConfig(status: ProofStatusType): RingConfig | null {
  return getStatusConfig(status).ring as RingConfig | null
}

/**
 * 根据两个端点节点的状态计算边的颜色
 * 优先级：error > sorry > proven
 * @param sourceStatus 源节点状态
 * @param targetStatus 目标节点状态
 * @param isFromLean 是否来自 Lean 代码（非 custom edge）
 * @returns 边的颜色
 */
export function getEdgeColorByNodeStatus(
  sourceStatus: ProofStatusType | undefined,
  targetStatus: ProofStatusType | undefined,
  isFromLean: boolean
): string | null {
  // custom edge 返回 null，使用默认灰色
  if (!isFromLean) return null

  // 如果任一节点没有状态，返回 null 使用默认颜色
  if (!sourceStatus || !targetStatus) return null

  // 如果任一节点是 unknown 或 stated，不染色
  if (sourceStatus === 'unknown' || sourceStatus === 'stated') return null
  if (targetStatus === 'unknown' || targetStatus === 'stated') return null

  // 优先级：error > sorry > proven
  if (sourceStatus === 'error' || targetStatus === 'error') {
    return PROOF_STATUS_CONFIG.error.color
  }
  if (sourceStatus === 'sorry' || targetStatus === 'sorry') {
    return PROOF_STATUS_CONFIG.sorry.color
  }
  if (sourceStatus === 'proven' && targetStatus === 'proven') {
    return PROOF_STATUS_CONFIG.proven.color
  }

  return null
}
