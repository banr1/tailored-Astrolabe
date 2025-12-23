'use client'

import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { Line } from '@react-three/drei'
import * as THREE from 'three'
import type { Line2 } from 'three-stdlib'
import type { EdgeStyle3DProps, EdgeStyle2DConfig } from '../types'

const COILS = 8        // 弹簧圈数
const RADIUS = 0.15    // 弹簧半径
const SEGMENTS_PER_COIL = 12  // 每圈的分段数

// 生成弹簧线的点到 Float32Array
function generateSpringPoints(
  start: [number, number, number],
  end: [number, number, number],
  coils: number = COILS,
  radius: number = RADIUS
): Float32Array {
  // 计算方向向量
  const dir = new THREE.Vector3(
    end[0] - start[0],
    end[1] - start[1],
    end[2] - start[2]
  )
  const length = dir.length()
  if (length < 0.001) {
    // 两点重合，返回单点
    return new Float32Array([start[0], start[1], start[2]])
  }
  dir.normalize()

  // 根据长度调整圈数和半径
  const actualCoils = Math.max(3, Math.min(coils, Math.floor(length * 3)))
  const actualRadius = Math.min(radius, length * 0.1)

  // 计算两个垂直于方向的向量（用于圆周运动）
  const up = new THREE.Vector3(0, 1, 0)
  let perpA = new THREE.Vector3().crossVectors(dir, up).normalize()

  // 如果 dir 和 up 平行，用另一个向量
  if (perpA.length() < 0.001) {
    perpA = new THREE.Vector3().crossVectors(dir, new THREE.Vector3(1, 0, 0)).normalize()
  }

  // 第二个垂直向量
  const perpB = new THREE.Vector3().crossVectors(dir, perpA).normalize()

  const totalSegments = actualCoils * SEGMENTS_PER_COIL
  // +2 for straight segments at start and end
  const points = new Float32Array((totalSegments + 3) * 3)

  // 起点（直线段）
  points[0] = start[0]
  points[1] = start[1]
  points[2] = start[2]

  // 弹簧主体
  for (let i = 0; i <= totalSegments; i++) {
    const t = i / totalSegments
    // 沿着线的位置（留出两端的直线段空间）
    const linearT = 0.1 + t * 0.8  // 从 10% 到 90% 的位置
    const baseX = start[0] + (end[0] - start[0]) * linearT
    const baseY = start[1] + (end[1] - start[1]) * linearT
    const baseZ = start[2] + (end[2] - start[2]) * linearT

    // 圆周角度
    const angle = t * actualCoils * Math.PI * 2

    // 两端逐渐收缩半径
    const edgeFade = Math.sin(t * Math.PI)
    const currentRadius = actualRadius * edgeFade

    // 圆周偏移
    const offsetA = Math.cos(angle) * currentRadius
    const offsetB = Math.sin(angle) * currentRadius

    const idx = (i + 1) * 3
    points[idx] = baseX + perpA.x * offsetA + perpB.x * offsetB
    points[idx + 1] = baseY + perpA.y * offsetA + perpB.y * offsetB
    points[idx + 2] = baseZ + perpA.z * offsetA + perpB.z * offsetB
  }

  // 终点（直线段）
  const lastIdx = (totalSegments + 2) * 3
  points[lastIdx] = end[0]
  points[lastIdx + 1] = end[1]
  points[lastIdx + 2] = end[2]

  return points
}

export function Spring3D({ start, end, color, width, positionsRef, source, target }: EdgeStyle3DProps) {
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

    const points = generateSpringPoints(currentStart, currentEnd)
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

export function Spring2D({ color, width }: { color: string; width: number }): EdgeStyle2DConfig {
  return {
    type: 'spring',
    color: color,
    size: width,
  }
}
