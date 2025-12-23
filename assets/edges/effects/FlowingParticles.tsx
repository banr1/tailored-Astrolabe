'use client'

import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import type { EdgeEffectProps } from '../../types'

const PARTICLE_COUNT = 5

/**
 * 流动粒子特效 - 沿边流动的发光粒子
 */
export function FlowingParticles({ start, end, color, width }: EdgeEffectProps) {
  const particlesRef = useRef<THREE.Group>(null)
  const progressRef = useRef<number[]>([])

  // 初始化粒子进度（均匀分布）
  useMemo(() => {
    progressRef.current = Array.from({ length: PARTICLE_COUNT }, (_, i) => i / PARTICLE_COUNT)
  }, [])

  // 计算方向和长度
  const { dir, length } = useMemo(() => {
    const direction = new THREE.Vector3(
      end[0] - start[0],
      end[1] - start[1],
      end[2] - start[2]
    )
    const len = direction.length()
    direction.normalize()
    return { dir: direction, length: len }
  }, [start, end])

  // 粒子大小基于线宽
  const particleSize = Math.max(width * 0.15, 0.08)

  useFrame((_, delta) => {
    if (!particlesRef.current) return

    const speed = 0.3 // 流动速度

    particlesRef.current.children.forEach((particle, i) => {
      // 更新进度
      progressRef.current[i] = (progressRef.current[i] + delta * speed) % 1

      const t = progressRef.current[i]

      // 计算位置
      particle.position.set(
        start[0] + dir.x * length * t,
        start[1] + dir.y * length * t,
        start[2] + dir.z * length * t
      )

      // 淡入淡出效果
      const opacity = Math.sin(t * Math.PI)
      const mat = (particle as THREE.Mesh).material as THREE.MeshBasicMaterial
      mat.opacity = opacity * 0.8
    })
  })

  return (
    <group ref={particlesRef}>
      {Array.from({ length: PARTICLE_COUNT }).map((_, i) => (
        <mesh key={i} position={[start[0], start[1], start[2]]}>
          <sphereGeometry args={[particleSize, 8, 8]} />
          <meshBasicMaterial
            color={color}
            transparent
            opacity={0.5}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
          />
        </mesh>
      ))}
    </group>
  )
}

export default FlowingParticles
