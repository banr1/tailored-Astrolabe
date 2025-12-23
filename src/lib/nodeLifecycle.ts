/**
 * Node Lifecycle Manager
 *
 * 管理节点的出现和消失逻辑，解决以下问题：
 * 1. 多节点同时出现时重合
 * 2. 公用节点不从连接节点的中心出现
 * 3. 批量添加时一字排开
 * 4. 大量节点删除时卡顿
 */

import type { Edge } from '@/types/node'

export type Position3D = [number, number, number]
export type PositionMap = Map<string, Position3D>

interface SpawnContext {
  // 现有节点位置
  existingPositions: PositionMap
  // 所有边（用于找连接关系）
  edges: Edge[]
  // 图的中心点
  centroid: Position3D
  // 图的分布半径
  radius: number
}

/**
 * 计算图的中心点和半径
 */
export function calculateGraphMetrics(positions: PositionMap): { centroid: Position3D; radius: number } {
  if (positions.size === 0) {
    return { centroid: [0, 0, 0], radius: 8 }
  }

  let centroid: Position3D = [0, 0, 0]
  let count = 0

  for (const pos of positions.values()) {
    centroid[0] += pos[0]
    centroid[1] += pos[1]
    centroid[2] += pos[2]
    count++
  }

  centroid[0] /= count
  centroid[1] /= count
  centroid[2] /= count

  // 计算最大分布半径
  let maxDist = 0
  for (const pos of positions.values()) {
    const dx = pos[0] - centroid[0]
    const dy = pos[1] - centroid[1]
    const dz = pos[2] - centroid[2]
    const dist = Math.sqrt(dx * dx + dy * dy + dz * dz)
    maxDist = Math.max(maxDist, dist)
  }

  return {
    centroid,
    radius: Math.max(8, maxDist * 1.2),
  }
}

/**
 * 找到节点的所有已存在的连接节点
 */
function findConnectedNodes(
  nodeId: string,
  edges: Edge[],
  existingPositions: PositionMap
): string[] {
  const connected: string[] = []

  for (const edge of edges) {
    if (edge.source === nodeId && existingPositions.has(edge.target)) {
      connected.push(edge.target)
    } else if (edge.target === nodeId && existingPositions.has(edge.source)) {
      connected.push(edge.source)
    }
  }

  return connected
}

/**
 * 计算多个连接节点的加权中心
 */
function calculateConnectedCenter(
  connectedIds: string[],
  existingPositions: PositionMap
): Position3D | null {
  if (connectedIds.length === 0) return null

  let center: Position3D = [0, 0, 0]
  let count = 0

  for (const id of connectedIds) {
    const pos = existingPositions.get(id)
    if (pos) {
      center[0] += pos[0]
      center[1] += pos[1]
      center[2] += pos[2]
      count++
    }
  }

  if (count === 0) return null

  return [
    center[0] / count,
    center[1] / count,
    center[2] / count,
  ]
}

/**
 * 生成均匀分布在球面上的点（Fibonacci sphere）
 * 使用黄金角度确保点均匀分布
 */
function fibonacciSphere(index: number, total: number): Position3D {
  // 黄金角度 ≈ 137.5° ≈ 2.399963 弧度
  const goldenAngle = Math.PI * (3 - Math.sqrt(5))
  const theta = index * goldenAngle
  // phi 从北极到南极均匀分布
  const phi = Math.acos(1 - 2 * (index + 0.5) / total)

  return [
    Math.sin(phi) * Math.cos(theta),
    Math.sin(phi) * Math.sin(theta),
    Math.cos(phi),
  ]
}

/**
 * 计算单个新节点的最优初始位置
 *
 * 逻辑：
 * 1. 如果有多个连接节点 → 出现在它们的中心，稍微偏移
 * 2. 如果只有一个连接节点 → 出现在该节点附近，随机角度
 * 3. 如果没有连接节点 → 出现在图的外围，随机方向
 */
export function calculateSpawnPosition(
  nodeId: string,
  savedPosition: Position3D | undefined,
  context: SpawnContext,
  batchIndex: number = 0,
  batchTotal: number = 1
): Position3D {
  // 1. 如果有保存的位置，直接使用
  if (savedPosition) {
    return [...savedPosition]
  }

  const { existingPositions, edges, centroid, radius } = context
  const connectedIds = findConnectedNodes(nodeId, edges, existingPositions)

  // 2. 有多个连接节点 → 从它们的中心出现
  if (connectedIds.length >= 2) {
    const center = calculateConnectedCenter(connectedIds, existingPositions)
    if (center) {
      // 在中心位置加偏移，避免重叠
      // 偏移方向使用 Fibonacci sphere 保证均匀分散
      const offsetDir = fibonacciSphere(batchIndex, Math.max(batchTotal, 8))
      const offsetDist = 3 + batchIndex * 1.5 // 增大偏移距离

      return [
        center[0] + offsetDir[0] * offsetDist,
        center[1] + offsetDir[1] * offsetDist,
        center[2] + offsetDir[2] * offsetDist,
      ]
    }
  }

  // 3. 只有一个连接节点 → 在该节点附近出现
  if (connectedIds.length === 1) {
    const connectedPos = existingPositions.get(connectedIds[0])!

    // 使用 Fibonacci sphere 生成均匀分布的方向
    const dir = fibonacciSphere(batchIndex, Math.max(batchTotal, 8))
    const dist = 5 + batchIndex * 1.5 // 增大距离，确保分散

    return [
      connectedPos[0] + dir[0] * dist,
      connectedPos[1] + dir[1] * dist,
      connectedPos[2] + dir[2] * dist,
    ]
  }

  // 4. 没有连接节点 → 出现在图的外围
  // 使用 Fibonacci sphere 保证多个新节点均匀分布在外围
  const dir = fibonacciSphere(batchIndex, Math.max(batchTotal, 8))
  const outerRadius = radius * 1.3

  return [
    centroid[0] + dir[0] * outerRadius,
    centroid[1] + dir[1] * outerRadius,
    centroid[2] + dir[2] * outerRadius,
  ]
}

/**
 * 批量计算新节点的初始位置
 * 保证它们均匀分散，不会重叠
 */
export function calculateBatchSpawnPositions(
  newNodeIds: string[],
  savedPositions: Map<string, Position3D | undefined>,
  existingPositions: PositionMap,
  edges: Edge[]
): Map<string, Position3D> {
  const result = new Map<string, Position3D>()

  if (newNodeIds.length === 0) return result

  // 计算图的当前状态
  const { centroid, radius } = calculateGraphMetrics(existingPositions)

  const context: SpawnContext = {
    existingPositions,
    edges,
    centroid,
    radius,
  }

  // 按连接节点数量分组，有更多连接的优先处理
  const nodeConnections = newNodeIds.map(id => ({
    id,
    connectedCount: findConnectedNodes(id, edges, existingPositions).length,
    savedPosition: savedPositions.get(id),
  }))

  // 排序：有保存位置的优先，然后按连接数降序
  nodeConnections.sort((a, b) => {
    if (a.savedPosition && !b.savedPosition) return -1
    if (!a.savedPosition && b.savedPosition) return 1
    return b.connectedCount - a.connectedCount
  })

  // 逐个计算位置
  nodeConnections.forEach((node, index) => {
    const position = calculateSpawnPosition(
      node.id,
      node.savedPosition,
      context,
      index,
      newNodeIds.length
    )
    result.set(node.id, position)

    // 将新计算的位置加入现有位置，供后续节点参考
    context.existingPositions.set(node.id, position)
  })

  return result
}

/**
 * 节点消失动画状态管理
 * 用于平滑地移除节点而不是瞬间消失
 */
export interface FadingNode {
  id: string
  startTime: number
  duration: number
  startPosition: Position3D
  startScale: number
}

export class NodeRemovalManager {
  private fadingNodes: Map<string, FadingNode> = new Map()
  private onComplete?: (id: string) => void

  constructor(onComplete?: (id: string) => void) {
    this.onComplete = onComplete
  }

  /**
   * 开始淡出动画
   */
  startFadeOut(
    nodeId: string,
    currentPosition: Position3D,
    duration: number = 300 // 毫秒
  ) {
    this.fadingNodes.set(nodeId, {
      id: nodeId,
      startTime: performance.now(),
      duration,
      startPosition: [...currentPosition],
      startScale: 1,
    })
  }

  /**
   * 批量开始淡出
   */
  startBatchFadeOut(
    nodeIds: string[],
    positions: PositionMap,
    staggerDelay: number = 30 // 每个节点延迟
  ) {
    nodeIds.forEach((id, index) => {
      const pos = positions.get(id)
      if (pos) {
        setTimeout(() => {
          this.startFadeOut(id, pos)
        }, index * staggerDelay)
      }
    })
  }

  /**
   * 获取正在淡出的节点的当前状态
   * 返回 null 表示动画完成
   */
  getFadingState(nodeId: string): { scale: number; opacity: number } | null {
    const fading = this.fadingNodes.get(nodeId)
    if (!fading) return null

    const elapsed = performance.now() - fading.startTime
    const progress = Math.min(elapsed / fading.duration, 1)

    if (progress >= 1) {
      this.fadingNodes.delete(nodeId)
      this.onComplete?.(nodeId)
      return null
    }

    // ease out cubic
    const t = 1 - Math.pow(1 - progress, 3)

    return {
      scale: 1 - t,
      opacity: 1 - t,
    }
  }

  /**
   * 获取所有正在淡出的节点 ID
   */
  getFadingNodeIds(): string[] {
    return Array.from(this.fadingNodes.keys())
  }

  /**
   * 清除所有淡出状态
   */
  clear() {
    this.fadingNodes.clear()
  }
}

/**
 * 检测节点变化（新增和删除）
 */
export function detectNodeChanges(
  prevIds: Set<string>,
  currentIds: Set<string>
): { added: string[]; removed: string[] } {
  const added: string[] = []
  const removed: string[] = []

  // 找新增的
  for (const id of currentIds) {
    if (!prevIds.has(id)) {
      added.push(id)
    }
  }

  // 找删除的
  for (const id of prevIds) {
    if (!currentIds.has(id)) {
      removed.push(id)
    }
  }

  return { added, removed }
}
