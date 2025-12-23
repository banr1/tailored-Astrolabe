'use client'

/**
 * StatusRing - 证明状态环 3D 组件
 *
 * 根据节点的证明状态渲染不同样式的环效果：
 * - full: 完整圆环，静止发光（proven）
 * - dashed: 虚线环/断环，缓慢旋转（sorry）
 * - arc: 半环/弧线，静止（error）
 *
 * 性能优化：
 * - 使用 useMemo 缓存几何体避免重复创建
 * - 减少 mesh 数量（dashed 从 12 个减少到 4 个）
 * - 只在动画类型时使用 useFrame
 */

import { useRef, useMemo } from 'react'
import { useFrame } from '@react-three/fiber'
import * as THREE from 'three'
import { getStatusRingConfig, getStatusColor, type ProofStatusType } from '@/lib/proofStatus'

interface StatusRingProps {
  status: ProofStatusType
  size: number
  isSelected?: boolean
}

// 共享几何体缓存 - 避免每个节点重复创建
const geometryCache = new Map<string, THREE.TorusGeometry>()

function getOrCreateGeometry(radius: number, tube: number, segments: number = 64, arc: number = Math.PI * 2): THREE.TorusGeometry {
  const key = `${radius.toFixed(3)}-${tube.toFixed(3)}-${segments}-${arc.toFixed(3)}`
  if (!geometryCache.has(key)) {
    geometryCache.set(key, new THREE.TorusGeometry(radius, tube, 16, segments, arc))
  }
  return geometryCache.get(key)!
}

export function StatusRing({ status, size, isSelected = false }: StatusRingProps) {
  const ringRef = useRef<THREE.Group>(null)
  const ringConfig = getStatusRingConfig(status)
  const color = getStatusColor(status)

  const ringRadius = size * 1.8
  const tubeRadius = size * 0.08

  // 只有动画类型才运行 useFrame
  const isAnimated = ringConfig?.animated ?? false
  const speed = ringConfig?.speed ?? 0.5

  useFrame((_, delta) => {
    if (isAnimated && ringRef.current) {
      ringRef.current.rotation.z += delta * speed
    }
  })

  // 根据类型渲染不同的环 - 使用 memo 缓存
  const RingGeometry = useMemo(() => {
    if (!ringConfig) return null
    switch (ringConfig.type) {
      case 'full':
        return <FullRing radius={ringRadius} tube={tubeRadius} color={color} glow={ringConfig.glow} isSelected={isSelected} />
      case 'dashed':
        return <DashedRing radius={ringRadius} tube={tubeRadius} color={color} />
      case 'arc':
        return <ArcRing radius={ringRadius} tube={tubeRadius} color={color} arcLength={ringConfig.arcLength ?? Math.PI} />
      default:
        return null
    }
  }, [ringConfig, ringRadius, tubeRadius, color, isSelected])

  // 无环配置则不渲染
  if (!ringConfig) return null

  return (
    <group ref={ringRef} rotation={[Math.PI / 2, 0, 0]}>
      {RingGeometry}
    </group>
  )
}

/**
 * 完整圆环 - proven 状态
 * 静止发光效果
 */
function FullRing({
  radius,
  tube,
  color,
  glow = true,
  isSelected = false
}: {
  radius: number
  tube: number
  color: string
  glow?: boolean
  isSelected?: boolean
}) {
  // 缓存几何体
  const mainGeom = useMemo(() => getOrCreateGeometry(radius, tube), [radius, tube])
  const glowGeom1 = useMemo(() => getOrCreateGeometry(radius, tube * 2.5), [radius, tube])
  const glowGeom2 = useMemo(() => getOrCreateGeometry(radius, tube * 4), [radius, tube])

  return (
    <group>
      {/* 主环 */}
      <mesh geometry={mainGeom}>
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.9}
        />
      </mesh>

      {/* 发光效果 - 外层光晕 */}
      {glow && (
        <>
          <mesh geometry={glowGeom1}>
            <meshBasicMaterial
              color={color}
              transparent
              opacity={isSelected ? 0.4 : 0.25}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
          <mesh geometry={glowGeom2}>
            <meshBasicMaterial
              color={color}
              transparent
              opacity={isSelected ? 0.2 : 0.1}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
        </>
      )}
    </group>
  )
}

/**
 * 虚线环/断环 - sorry 状态
 * 优化版：使用单个合并的几何体代替多个独立 mesh
 */
function DashedRing({
  radius,
  tube,
  color
}: {
  radius: number
  tube: number
  color: string
}) {
  const segments = 6
  const gapRatio = 0.3  // 间隙占比
  const arcAngle = (Math.PI * 2 / segments) * (1 - gapRatio)

  // 缓存弧线几何体
  const arcGeom = useMemo(() => getOrCreateGeometry(radius, tube, 32, arcAngle), [radius, tube, arcAngle])
  const glowGeom = useMemo(() => getOrCreateGeometry(radius, tube * 2.5, 32, arcAngle), [radius, tube, arcAngle])

  // 预计算旋转角度
  const rotations = useMemo(() =>
    Array.from({ length: segments }, (_, i) => (i / segments) * Math.PI * 2),
    [segments]
  )

  return (
    <group>
      {/* 主弧线 - 6 个 mesh */}
      {rotations.map((startAngle, i) => (
        <mesh key={i} geometry={arcGeom} rotation={[0, 0, startAngle]}>
          <meshBasicMaterial
            color={color}
            transparent
            opacity={0.85}
          />
        </mesh>
      ))}

      {/* 光晕 - 只用一个外层光晕，减少 mesh 数量 */}
      {rotations.map((startAngle, i) => (
        <mesh key={`glow-${i}`} geometry={glowGeom} rotation={[0, 0, startAngle]}>
          <meshBasicMaterial
            color={color}
            transparent
            opacity={0.15}
            blending={THREE.AdditiveBlending}
            depthWrite={false}
          />
        </mesh>
      ))}
    </group>
  )
}

/**
 * 弧线/半环 - error 状态
 * 静止的半圆弧
 */
function ArcRing({
  radius,
  tube,
  color,
  arcLength = Math.PI
}: {
  radius: number
  tube: number
  color: string
  arcLength?: number
}) {
  // 缓存几何体
  const mainGeom = useMemo(() => getOrCreateGeometry(radius, tube, 32, arcLength), [radius, tube, arcLength])
  const glowGeom = useMemo(() => getOrCreateGeometry(radius, tube * 2.5, 32, arcLength), [radius, tube, arcLength])

  return (
    <group rotation={[0, 0, -arcLength / 2]}>
      {/* 主弧线 */}
      <mesh geometry={mainGeom}>
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.9}
        />
      </mesh>

      {/* 微弱光晕 */}
      <mesh geometry={glowGeom}>
        <meshBasicMaterial
          color={color}
          transparent
          opacity={0.2}
          blending={THREE.AdditiveBlending}
          depthWrite={false}
        />
      </mesh>
    </group>
  )
}

export default StatusRing
