'use client'

import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import type { EdgeEffectProps } from '../../types'

const SPARKLE_COUNT = 8

/**
 * 闪烁特效 - 边上随机位置闪烁的星星
 */
export function Sparkle({ start, end, color, width }: EdgeEffectProps) {
  const groupRef = useRef<THREE.Group>(null)
  const sparklesRef = useRef<{ t: number; phase: number; lifetime: number }[]>([])

  // 初始化闪烁点
  useMemo(() => {
    sparklesRef.current = Array.from({ length: SPARKLE_COUNT }, () => ({
      t: Math.random(), // 在边上的位置
      phase: Math.random() * Math.PI * 2, // 闪烁相位
      lifetime: 0.5 + Math.random() * 0.5, // 生命周期
    }))
  }, [])

  const particleSize = Math.max(width * 0.12, 0.06)

  useFrame(({ clock }) => {
    if (!groupRef.current) return

    const time = clock.getElapsedTime()

    groupRef.current.children.forEach((particle, i) => {
      const sparkle = sparklesRef.current[i]
      if (!sparkle) return

      // 计算位置
      const t = sparkle.t
      particle.position.set(
        start[0] + (end[0] - start[0]) * t,
        start[1] + (end[1] - start[1]) * t,
        start[2] + (end[2] - start[2]) * t
      )

      // 闪烁效果
      const flicker = Math.sin(time * 8 + sparkle.phase) * 0.5 + 0.5
      const mat = (particle as THREE.Mesh).material as THREE.MeshBasicMaterial
      mat.opacity = flicker * 0.9

      // 缩放闪烁
      const scale = 0.8 + flicker * 0.4
      particle.scale.setScalar(scale)

      // 随机重置位置
      if (Math.random() < 0.01) {
        sparkle.t = Math.random()
        sparkle.phase = Math.random() * Math.PI * 2
      }
    })
  })

  return (
    <group ref={groupRef}>
      {Array.from({ length: SPARKLE_COUNT }).map((_, i) => (
        <mesh key={i}>
          <sphereGeometry args={[particleSize, 6, 6]} />
          <meshBasicMaterial
            color={color}
            transparent
            opacity={0.8}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
          />
        </mesh>
      ))}
    </group>
  )
}

export default Sparkle
