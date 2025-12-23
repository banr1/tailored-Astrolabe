'use client'

import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { Line } from '@react-three/drei'
import * as THREE from 'three'
import type { Line2 } from 'three-stdlib'
import type { EdgeStyle3DProps, EdgeStyle2DConfig } from '../types'

const SEGMENTS = 8
const AMPLITUDE = 0.25

// 生成折线的点到 Float32Array
function generateZigzagPoints(
  start: [number, number, number],
  end: [number, number, number],
  segments: number = SEGMENTS,
  amplitude: number = AMPLITUDE
): Float32Array {
  // 计算方向向量
  const dir = new THREE.Vector3(
    end[0] - start[0],
    end[1] - start[1],
    end[2] - start[2]
  )
  const length = dir.length()
  dir.normalize()

  // 计算垂直向量（用于折线偏移）
  const up = new THREE.Vector3(0, 1, 0)
  const perp = new THREE.Vector3().crossVectors(dir, up).normalize()

  // 如果 dir 和 up 平行，用另一个向量
  if (perp.length() < 0.001) {
    perp.crossVectors(dir, new THREE.Vector3(1, 0, 0)).normalize()
  }

  // 根据长度调整段数
  const actualSegments = Math.max(4, Math.min(segments, Math.floor(length * 2)))

  // +2 for start and end points
  const points = new Float32Array((actualSegments + 1) * 3)

  // 起点
  points[0] = start[0]
  points[1] = start[1]
  points[2] = start[2]

  for (let i = 1; i < actualSegments; i++) {
    const t = i / actualSegments
    // 沿着线的位置
    const baseX = start[0] + (end[0] - start[0]) * t
    const baseY = start[1] + (end[1] - start[1]) * t
    const baseZ = start[2] + (end[2] - start[2]) * t

    // 折线偏移（交替左右），两端减弱
    const edgeFade = Math.sin(t * Math.PI)
    const zigzag = (i % 2 === 0 ? 1 : -1) * amplitude * edgeFade

    points[i * 3] = baseX + perp.x * zigzag
    points[i * 3 + 1] = baseY + perp.y * zigzag
    points[i * 3 + 2] = baseZ + perp.z * zigzag
  }

  // 终点
  points[actualSegments * 3] = end[0]
  points[actualSegments * 3 + 1] = end[1]
  points[actualSegments * 3 + 2] = end[2]

  return points
}

export function Zigzag3D({ start, end, color, width, positionsRef, source, target }: EdgeStyle3DProps) {
  const lineRef = useRef<Line2>(null)

  // 每帧更新位置
  useFrame(() => {
    if (!lineRef.current) return

    // 优先使用 positionsRef 获取实时位置
    let currentStart = start
    let currentEnd = end
    if (positionsRef && source && target) {
      const s = positionsRef.current.get(source)
      const e = positionsRef.current.get(target)
      if (s) currentStart = s
      if (e) currentEnd = e
    }

    const points = generateZigzagPoints(currentStart, currentEnd)
    lineRef.current.geometry.setPositions(points)
  })

  // 初始点 - 简单直线
  const initialPoints: [number, number, number][] = [start, end]

  return (
    <Line
      ref={lineRef}
      points={initialPoints}
      color={color}
      lineWidth={width}
    />
  )
}

export function Zigzag2D({ color, width }: { color: string; width: number }): EdgeStyle2DConfig {
  return {
    type: 'zigzag',
    color: color,
    size: width,
  }
}
