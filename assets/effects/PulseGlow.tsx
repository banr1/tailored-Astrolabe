'use client'

import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import type { NodeEffectProps } from '../types'

/**
 * 脉冲光晕特效 - 周期性扩散的光圈
 */
export function PulseGlow({ size, color }: NodeEffectProps) {
  const ring1Ref = useRef<THREE.Mesh>(null)
  const ring2Ref = useRef<THREE.Mesh>(null)

  useFrame((state) => {
    const t = state.clock.elapsedTime

    // 第一个光环 - 更亮的呼吸
    if (ring1Ref.current) {
      const scale1 = 1 + Math.sin(t * 2) * 0.3
      ring1Ref.current.scale.setScalar(scale1)
      const mat1 = ring1Ref.current.material as THREE.MeshBasicMaterial
      mat1.opacity = 0.6 - Math.sin(t * 2) * 0.25
    }

    // 第二个光环（相位偏移）
    if (ring2Ref.current) {
      const scale2 = 1 + Math.sin(t * 2 + Math.PI) * 0.3
      ring2Ref.current.scale.setScalar(scale2)
      const mat2 = ring2Ref.current.material as THREE.MeshBasicMaterial
      mat2.opacity = 0.5 - Math.sin(t * 2 + Math.PI) * 0.2
    }
  })

  const ringSize = size * 1.8

  return (
    <>
      {/* 内层核心发光 */}
      <mesh>
        <sphereGeometry args={[ringSize * 0.8, 32, 32]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.5}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
      {/* 第一个脉冲环 */}
      <mesh ref={ring1Ref}>
        <sphereGeometry args={[ringSize, 32, 32]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.4}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
      {/* 第二个脉冲环 */}
      <mesh ref={ring2Ref}>
        <sphereGeometry args={[ringSize * 1.3, 32, 32]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.3}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
    </>
  )
}

export default PulseGlow
