'use client'

import { useRef } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import type { NodeEffectProps } from '../types'

/**
 * 光晕特效 - 柔和的多层光晕呼吸效果
 */
export function Aura({ size, color }: NodeEffectProps) {
  const innerRef = useRef<THREE.Mesh>(null)
  const middleRef = useRef<THREE.Mesh>(null)
  const outerRef = useRef<THREE.Mesh>(null)

  useFrame(({ clock }) => {
    const time = clock.getElapsedTime()

    // 内层：快速呼吸 - 更亮
    if (innerRef.current) {
      const material = innerRef.current.material as THREE.MeshBasicMaterial
      material.opacity = 0.6 + Math.sin(time * 2) * 0.2
      innerRef.current.scale.setScalar(1 + Math.sin(time * 2) * 0.05)
    }

    // 中层：中速呼吸，相位偏移
    if (middleRef.current) {
      const material = middleRef.current.material as THREE.MeshBasicMaterial
      material.opacity = 0.4 + Math.sin(time * 1.5 + 1) * 0.15
      middleRef.current.scale.setScalar(1 + Math.sin(time * 1.5 + 1) * 0.03)
    }

    // 外层：慢速呼吸
    if (outerRef.current) {
      const material = outerRef.current.material as THREE.MeshBasicMaterial
      material.opacity = 0.25 + Math.sin(time + 2) * 0.1
      outerRef.current.scale.setScalar(1 + Math.sin(time + 2) * 0.02)
    }
  })

  return (
    <group>
      {/* 内层光晕 - 最亮 */}
      <mesh ref={innerRef}>
        <sphereGeometry args={[size * 1.4, 32, 32]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.6}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
      {/* 中层光晕 */}
      <mesh ref={middleRef}>
        <sphereGeometry args={[size * 1.8, 32, 32]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.4}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
      {/* 外层光晕 */}
      <mesh ref={outerRef}>
        <sphereGeometry args={[size * 2.4, 32, 32]} />
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.25}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
    </group>
  )
}

export default Aura
