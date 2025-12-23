'use client'

import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import type { NodeEffectProps } from '../types'

/**
 * 土星环特效 - 倾斜的光环围绕节点
 */
export function SaturnRing({ size, color }: NodeEffectProps) {
  const ringRef = useRef<THREE.Group>(null)

  useFrame((_, delta) => {
    if (ringRef.current) {
      ringRef.current.rotation.z += delta * 0.15
    }
  })

  const innerRadius = size * 1.5
  const outerRadius = size * 2.2

  return (
    <group ref={ringRef} rotation={[Math.PI * 0.4, 0, 0]}>
      {/* 主环 - 实心高亮 */}
      <mesh>
        <ringGeometry args={[innerRadius, outerRadius, 64]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.8}
          side={THREE.DoubleSide}
        />
      </mesh>
      {/* 内边缘发光 */}
      <mesh>
        <ringGeometry args={[innerRadius * 0.95, innerRadius, 64]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.6}
          side={THREE.DoubleSide}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
      {/* 外边缘发光 */}
      <mesh>
        <ringGeometry args={[outerRadius, outerRadius * 1.1, 64]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.3}
          side={THREE.DoubleSide}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
    </group>
  )
}

export default SaturnRing
