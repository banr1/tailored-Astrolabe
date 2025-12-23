'use client'

/**
 * FlowPulse - 边高亮时的流动脉冲效果
 *
 * 多个亮色短线段沿边流动，表示数据流向
 * 间隙部分不渲染（透明），形成流动效果
 */

import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import { Line } from '@react-three/drei'
import type { Line2 } from 'three-stdlib'

// 同时显示的光带数量
const PULSE_COUNT = 5
// 每个光带的长度（占边长的比例）
const PULSE_LENGTH = 0.12
// 光带间隙（占边长的比例）
const GAP_LENGTH = 0.08

interface FlowPulseProps {
  start: [number, number, number]
  end: [number, number, number]
  color: string
  width: number
  positionsRef: React.MutableRefObject<Map<string, [number, number, number]>>
  sourceId: string
  targetId: string
}

export function FlowPulse({
  start,
  end,
  color,
  width,
  positionsRef,
  sourceId,
  targetId,
}: FlowPulseProps) {
  const linesRef = useRef<(Line2 | null)[]>([])
  const offsetRef = useRef(0)

  useFrame((_, delta) => {
    // 获取实时位置
    const currentStart = positionsRef.current.get(sourceId) || start
    const currentEnd = positionsRef.current.get(targetId) || end

    const speed = 0.2  // 流动速度
    offsetRef.current = (offsetRef.current + delta * speed) % 1

    const segmentLength = PULSE_LENGTH + GAP_LENGTH

    // 更新每个脉冲
    for (let i = 0; i < PULSE_COUNT; i++) {
      const line = linesRef.current[i]
      if (!line) continue

      // 计算该脉冲的位置（加上全局偏移）
      let progress = (i * segmentLength + offsetRef.current) % 1

      // 计算光带的起点和终点
      const t1 = progress
      const t2 = Math.min(1, progress + PULSE_LENGTH)

      // 如果线段超出边界，缩短它
      if (t1 >= 1) {
        // 完全超出，隐藏
        line.geometry.setPositions(new Float32Array([0, 0, 0, 0, 0, 0]))
        continue
      }

      const p1: [number, number, number] = [
        currentStart[0] + (currentEnd[0] - currentStart[0]) * t1,
        currentStart[1] + (currentEnd[1] - currentStart[1]) * t1,
        currentStart[2] + (currentEnd[2] - currentStart[2]) * t1,
      ]
      const p2: [number, number, number] = [
        currentStart[0] + (currentEnd[0] - currentStart[0]) * t2,
        currentStart[1] + (currentEnd[1] - currentStart[1]) * t2,
        currentStart[2] + (currentEnd[2] - currentStart[2]) * t2,
      ]

      // 更新线段位置
      line.geometry.setPositions(new Float32Array([...p1, ...p2]))
    }
  })

  return (
    <group>
      {Array.from({ length: PULSE_COUNT }).map((_, i) => (
        <Line
          key={i}
          ref={(el) => { linesRef.current[i] = el as Line2 | null }}
          points={[start, start]}
          color={color}
          lineWidth={width}
          transparent
          opacity={1}
        />
      ))}
    </group>
  )
}

export default FlowPulse
