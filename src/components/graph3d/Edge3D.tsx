'use client'

/**
 * Edge3D - 3D 边渲染组件
 *
 * 直接使用后端数据 (Edge from types/node.ts)
 * 颜色/样式优先级：meta覆盖 > default值
 * 使用 Line2 实现每帧位置更新
 * 支持虚线样式（dashed）用于 custom edges
 * 支持双向边弯曲显示（使用手动计算的贝塞尔曲线）
 */

import { useMemo, useRef, memo, useCallback } from 'react'
import { useFrame } from '@react-three/fiber'
import { Line } from '@react-three/drei'
import * as THREE from 'three'
import type { Line2 } from 'three-stdlib'
import type { Edge } from '@/types/node'
import { getEdgeEffect, Wavy3D, Zigzag3D, Spring3D } from '@/../assets'
import { getEdgeColorByNodeStatus, type ProofStatusType } from '@/lib/proofStatus'
import { FlowPulse } from './effects/FlowPulse'

// 高亮颜色
const HIGHLIGHT_COLORS = {
  selected: '#ffffff',
  input: '#00d4ff',
  output: '#ff6b35',
}

// 双向边弯曲程度
const CURVE_OFFSET = 2.0

// 贝塞尔曲线分段数（越大越平滑）
const CURVE_SEGMENTS = 20

// 边默认颜色
const DEFAULT_EDGE_COLOR = '#666666'

interface Edge3DProps {
  edge: Edge
  positionsRef: React.MutableRefObject<Map<string, [number, number, number]>>
  isHighlighted?: boolean
  highlightType?: 'input' | 'output' | 'selected' | 'none'
  isDimmed?: boolean
  isBidirectional?: boolean  // 是否存在反向边
  onClick?: () => void
  // 节点状态 Map，用于计算边的颜色
  nodeStatusMap?: Map<string, ProofStatusType>
}

// 计算二次贝塞尔曲线上的点
function getQuadraticBezierPoints(
  start: [number, number, number],
  control: [number, number, number],
  end: [number, number, number],
  segments: number
): Float32Array {
  const points = new Float32Array((segments + 1) * 3)

  for (let i = 0; i <= segments; i++) {
    const t = i / segments
    const t1 = 1 - t

    // B(t) = (1-t)²P₀ + 2(1-t)tP₁ + t²P₂
    points[i * 3] = t1 * t1 * start[0] + 2 * t1 * t * control[0] + t * t * end[0]
    points[i * 3 + 1] = t1 * t1 * start[1] + 2 * t1 * t * control[1] + t * t * end[1]
    points[i * 3 + 2] = t1 * t1 * start[2] + 2 * t1 * t * control[2] + t * t * end[2]
  }

  return points
}

export const Edge3D = memo(function Edge3D({
  edge,
  positionsRef,
  isHighlighted = false,
  highlightType = 'none',
  isDimmed = false,
  isBidirectional = false,
  onClick,
  nodeStatusMap,
}: Edge3DProps) {
  const lineRef = useRef<Line2>(null)
  const curveLineRef = useRef<Line2>(null)

  // 边样式
  const edgeStyle = edge.meta?.style ?? edge.defaultStyle
  const isDashed = edgeStyle === 'dashed'
  const isDotted = edgeStyle === 'dotted'
  const isWavy = edgeStyle === 'wavy'
  const isZigzag = edgeStyle === 'zigzag'
  const isSpring = edgeStyle === 'spring'

  // 获取特效组件
  const effectId = edge.meta?.effect
  const EffectComponent = useMemo(() => getEdgeEffect(effectId), [effectId])

  // 边颜色：高亮 > 暗淡 > 用户自定义 > 节点状态颜色 > 默认灰色
  const color = useMemo(() => {
    if (isHighlighted) {
      if (highlightType === 'selected') return HIGHLIGHT_COLORS.selected
      if (highlightType === 'input') return HIGHLIGHT_COLORS.input
      if (highlightType === 'output') return HIGHLIGHT_COLORS.output
    }
    if (isDimmed) return '#333333'

    // 用户自定义颜色优先
    if (edge.meta?.color) return edge.meta.color

    // 根据节点状态计算颜色（仅 fromLean 边）
    if (nodeStatusMap) {
      const sourceStatus = nodeStatusMap.get(edge.source)
      const targetStatus = nodeStatusMap.get(edge.target)
      const statusColor = getEdgeColorByNodeStatus(sourceStatus, targetStatus, edge.fromLean)
      if (statusColor) return statusColor
    }

    return DEFAULT_EDGE_COLOR
  }, [isHighlighted, highlightType, isDimmed, edge.meta?.color, edge.source, edge.target, edge.fromLean, nodeStatusMap])

  // 宽度
  const width = useMemo(() => {
    if (highlightType === 'selected') return 4
    if (isHighlighted) return 3
    return edge.meta?.width ?? edge.defaultWidth
  }, [isHighlighted, highlightType, edge.meta?.width, edge.defaultWidth])

  // 获取初始位置
  const startPos = positionsRef.current.get(edge.source) || [0, 0, 0]
  const endPos = positionsRef.current.get(edge.target) || [0, 0, 0]

  // 用于特效的位置追踪（需要在 startPos/endPos 之后定义）
  const currentStartRef = useRef<[number, number, number]>(startPos as [number, number, number])
  const currentEndRef = useRef<[number, number, number]>(endPos as [number, number, number])

  // 计算曲线中点（垂直于连线方向的偏移）
  const getMidPoint = useCallback((start: [number, number, number], end: [number, number, number]): [number, number, number] => {
    if (!isBidirectional) {
      // 直线：中点就是两点的中点
      return [(start[0] + end[0]) / 2, (start[1] + end[1]) / 2, (start[2] + end[2]) / 2]
    }

    // 曲线：计算垂直偏移
    const mid: [number, number, number] = [
      (start[0] + end[0]) / 2,
      (start[1] + end[1]) / 2,
      (start[2] + end[2]) / 2,
    ]

    // 计算连线方向向量
    const dir = new THREE.Vector3(end[0] - start[0], end[1] - start[1], end[2] - start[2])
    const length = dir.length()
    if (length < 0.001) return mid

    // 找一个垂直于连线的向量（使用叉积）
    const up = new THREE.Vector3(0, 1, 0)
    const perp = new THREE.Vector3().crossVectors(dir, up).normalize()

    // 如果 dir 和 up 平行，用另一个向量
    if (perp.length() < 0.001) {
      perp.crossVectors(dir, new THREE.Vector3(1, 0, 0)).normalize()
    }

    // 偏移量与边长度成比例，但有最大最小限制
    const offset = Math.min(Math.max(length * 0.2, 1), CURVE_OFFSET)

    return [
      mid[0] + perp.x * offset,
      mid[1] + perp.y * offset,
      mid[2] + perp.z * offset,
    ]
  }, [isBidirectional])

  // 状态：曲线点
  const midPointRef = useRef<[number, number, number]>(getMidPoint(startPos, endPos))


  // 计算初始曲线点（用于渲染）
  const initialCurvePoints = useMemo(() => {
    if (!isBidirectional) return null
    const mid = getMidPoint(startPos, endPos)
    const points: [number, number, number][] = []
    for (let i = 0; i <= CURVE_SEGMENTS; i++) {
      const t = i / CURVE_SEGMENTS
      const t1 = 1 - t
      points.push([
        t1 * t1 * startPos[0] + 2 * t1 * t * mid[0] + t * t * endPos[0],
        t1 * t1 * startPos[1] + 2 * t1 * t * mid[1] + t * t * endPos[1],
        t1 * t1 * startPos[2] + 2 * t1 * t * mid[2] + t * t * endPos[2],
      ])
    }
    return points
  }, [isBidirectional, startPos, endPos, getMidPoint])

  // 每帧更新 Line geometry
  useFrame(() => {
    const start = positionsRef.current.get(edge.source)
    const end = positionsRef.current.get(edge.target)
    if (!start || !end) return

    // 更新特效用的位置追踪
    currentStartRef.current = start
    currentEndRef.current = end

    // 更新曲线中点
    midPointRef.current = getMidPoint(start, end)

    if (isBidirectional && curveLineRef.current) {
      // 更新曲线的所有点
      const curvePoints = getQuadraticBezierPoints(start, midPointRef.current, end, CURVE_SEGMENTS)
      curveLineRef.current.geometry.setPositions(curvePoints)
    } else if (!isBidirectional && lineRef.current) {
      // 更新直线 geometry（实线和虚线都用 Line 组件）
      const positions = new Float32Array([
        start[0], start[1], start[2],
        end[0], end[1], end[2]
      ])
      lineRef.current.geometry.setPositions(positions)
    }
  })

  // 计算 dashed/dotted 的参数
  const getDashParams = () => {
    if (isDashed) return { dashed: true, dashSize: 0.5, gapSize: 0.3 }
    if (isDotted) return { dashed: true, dashSize: 0.15, gapSize: 0.25 }
    return { dashed: false, dashSize: undefined, gapSize: undefined }
  }
  const dashParams = getDashParams()

  // 是否显示流动脉冲（input/output 高亮时显示）
  const showFlowPulse = isHighlighted && (highlightType === 'input' || highlightType === 'output')

  // 渲染双向边（曲线，支持虚线/点线）
  if (isBidirectional && initialCurvePoints) {
    return (
      <>
        <Line
          ref={curveLineRef}
          points={initialCurvePoints}
          color={color}
          lineWidth={width}
          dashed={dashParams.dashed}
          dashSize={dashParams.dashSize}
          gapSize={dashParams.gapSize}
          onClick={onClick ? (e) => { e.stopPropagation(); onClick() } : undefined}
          onPointerOver={onClick ? (e) => { e.stopPropagation(); document.body.style.cursor = 'pointer' } : undefined}
          onPointerOut={onClick ? (e) => { e.stopPropagation(); document.body.style.cursor = 'auto' } : undefined}
        />
        {/* 流动脉冲 - 高亮时显示 */}
        {showFlowPulse && (
          <FlowPulse
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
            positionsRef={positionsRef}
            sourceId={edge.source}
            targetId={edge.target}
          />
        )}
        {/* 边特效 */}
        {EffectComponent && !isDimmed && (
          <EffectComponent
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
          />
        )}
      </>
    )
  }

  // 渲染波浪线
  if (isWavy) {
    return (
      <>
        <Wavy3D
          start={currentStartRef.current}
          end={currentEndRef.current}
          color={color}
          width={width}
          positionsRef={positionsRef}
          source={edge.source}
          target={edge.target}
        />
        {/* 流动脉冲 - 高亮时显示 */}
        {showFlowPulse && (
          <FlowPulse
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
            positionsRef={positionsRef}
            sourceId={edge.source}
            targetId={edge.target}
          />
        )}
        {/* 边特效 */}
        {EffectComponent && !isDimmed && (
          <EffectComponent
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
          />
        )}
      </>
    )
  }

  // 渲染折线
  if (isZigzag) {
    return (
      <>
        <Zigzag3D
          start={currentStartRef.current}
          end={currentEndRef.current}
          color={color}
          width={width}
          positionsRef={positionsRef}
          source={edge.source}
          target={edge.target}
        />
        {/* 流动脉冲 - 高亮时显示 */}
        {showFlowPulse && (
          <FlowPulse
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
            positionsRef={positionsRef}
            sourceId={edge.source}
            targetId={edge.target}
          />
        )}
        {/* 边特效 */}
        {EffectComponent && !isDimmed && (
          <EffectComponent
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
          />
        )}
      </>
    )
  }

  // 渲染弹簧线
  if (isSpring) {
    return (
      <>
        <Spring3D
          start={currentStartRef.current}
          end={currentEndRef.current}
          color={color}
          width={width}
          positionsRef={positionsRef}
          source={edge.source}
          target={edge.target}
        />
        {/* 流动脉冲 - 高亮时显示 */}
        {showFlowPulse && (
          <FlowPulse
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
            positionsRef={positionsRef}
            sourceId={edge.source}
            targetId={edge.target}
          />
        )}
        {/* 边特效 */}
        {EffectComponent && !isDimmed && (
          <EffectComponent
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
          />
        )}
      </>
    )
  }

  // 渲染直线（实线、虚线或点线）
  // 如果是流动脉冲模式，不渲染原线，只渲染 FlowPulse
  if (showFlowPulse) {
    return (
      <>
        <FlowPulse
          start={currentStartRef.current}
          end={currentEndRef.current}
          color={color}
          width={width}
          positionsRef={positionsRef}
          sourceId={edge.source}
          targetId={edge.target}
        />
        {/* 边特效 */}
        {EffectComponent && !isDimmed && (
          <EffectComponent
            start={currentStartRef.current}
            end={currentEndRef.current}
            color={color}
            width={width}
          />
        )}
      </>
    )
  }

  return (
    <>
      <Line
        ref={lineRef}
        points={[startPos, endPos]}
        color={color}
        lineWidth={width}
        dashed={dashParams.dashed}
        dashSize={dashParams.dashSize}
        gapSize={dashParams.gapSize}
        onClick={onClick ? (e) => { e.stopPropagation(); onClick() } : undefined}
        onPointerOver={onClick ? (e) => { e.stopPropagation(); document.body.style.cursor = 'pointer' } : undefined}
        onPointerOut={onClick ? (e) => { e.stopPropagation(); document.body.style.cursor = 'auto' } : undefined}
      />
      {/* 边特效 */}
      {EffectComponent && !isDimmed && (
        <EffectComponent
          start={currentStartRef.current}
          end={currentEndRef.current}
          color={color}
          width={width}
        />
      )}
    </>
  )
})

export default Edge3D
