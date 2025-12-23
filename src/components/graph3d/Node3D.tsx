'use client'

/**
 * Node3D - 3D 节点渲染组件
 *
 * 直接使用后端数据 (Node from types/node.ts) 和 assets 组件
 * 颜色/形状优先级：meta覆盖 > default值
 */

import { useRef, useMemo, memo } from 'react'
import { useFrame, useThree, ThreeEvent } from '@react-three/fiber'
import { Text, Billboard } from '@react-three/drei'
import * as THREE from 'three'
import type { Node } from '@/types/node'
import { getNodeShape3D, getNodeEffect } from '@/../assets'
import { StatusRing } from './effects/StatusRing'
import type { ProofStatusType } from '@/lib/proofStatus'

// Unicode subscript/superscript to ASCII mapping
const UNICODE_TO_ASCII: Record<string, string> = {
  // Subscripts
  '₀': '0', '₁': '1', '₂': '2', '₃': '3', '₄': '4',
  '₅': '5', '₆': '6', '₇': '7', '₈': '8', '₉': '9',
  'ₐ': 'a', 'ₑ': 'e', 'ₕ': 'h', 'ᵢ': 'i', 'ⱼ': 'j',
  'ₖ': 'k', 'ₗ': 'l', 'ₘ': 'm', 'ₙ': 'n', 'ₒ': 'o',
  'ₚ': 'p', 'ᵣ': 'r', 'ₛ': 's', 'ₜ': 't', 'ᵤ': 'u',
  'ᵥ': 'v', 'ₓ': 'x',
  // Superscripts
  '⁰': '0', '¹': '1', '²': '2', '³': '3', '⁴': '4',
  '⁵': '5', '⁶': '6', '⁷': '7', '⁸': '8', '⁹': '9',
  'ᵃ': 'a', 'ᵇ': 'b', 'ᶜ': 'c', 'ᵈ': 'd', 'ᵉ': 'e',
  'ᶠ': 'f', 'ᵍ': 'g', 'ʰ': 'h', 'ⁱ': 'i', 'ʲ': 'j',
  'ᵏ': 'k', 'ˡ': 'l', 'ᵐ': 'm', 'ⁿ': 'n', 'ᵒ': 'o',
  'ᵖ': 'p', 'ʳ': 'r', 'ˢ': 's', 'ᵗ': 't', 'ᵘ': 'u',
  'ᵛ': 'v', 'ʷ': 'w', 'ˣ': 'x', 'ʸ': 'y', 'ᶻ': 'z',
  // Common math symbols
  '′': "'", '″': '"', '‴': "'''",
  '∞': 'inf', '≠': '!=', '≤': '<=', '≥': '>=',
  '±': '+/-', '×': 'x', '÷': '/',
}

// Convert Unicode special characters to ASCII for 3D text rendering
function normalizeForDisplay(text: string): string {
  let result = text
  for (const [unicode, ascii] of Object.entries(UNICODE_TO_ASCII)) {
    result = result.replaceAll(unicode, ascii)
  }
  return result
}

interface Node3DProps {
  node: Node
  positionsRef: React.MutableRefObject<Map<string, [number, number, number]>>
  isSelected: boolean
  isHovered: boolean
  isDimmed?: boolean
  isClickable?: boolean  // 添加边模式下，非选中节点的可点击提示
  isRemovable?: boolean  // 删除模式下，节点的可删除提示（红色脉冲）
  onSelect: () => void
  onHover: (hovered: boolean) => void
  onDragStart: () => void
  onDragEnd: () => void
  isDragging: boolean
  showLabel?: boolean
}

// 删除模式下的红色
const REMOVE_COLOR = '#ff4444'

export const Node3D = memo(function Node3D({
  node,
  positionsRef,
  isSelected,
  isHovered,
  isDimmed = false,
  isClickable = false,
  isRemovable = false,
  onSelect,
  onHover,
  onDragStart,
  onDragEnd,
  isDragging,
  showLabel = true,
}: Node3DProps) {
  const groupRef = useRef<THREE.Group>(null)
  const clickableGlowRef = useRef<THREE.Group>(null)
  const removableGlowRef = useRef<THREE.Group>(null)
  const { gl } = useThree()

  // 获取初始位置
  const initialPos = positionsRef.current.get(node.id) || [0, 0, 0]
  const targetPos = useRef(new THREE.Vector3(...initialPos))

  // 颜色：meta覆盖 > default值
  const color = node.meta?.color ?? node.defaultColor

  // 大小：meta覆盖 > default值，然后缩放到合适尺寸
  const size = (node.meta?.size ?? node.defaultSize) * 0.5

  // 形状：meta覆盖 > default值
  const shapeId = node.meta?.shape ?? node.defaultShape

  // 标签：meta.label > node.name
  // 按 "." 分割换行显示，并转换 Unicode 特殊字符为 ASCII
  const rawLabel = node.meta?.label || node.name
  const normalizedLabel = normalizeForDisplay(rawLabel)
  const displayLabel = normalizedLabel.includes('.') ? normalizedLabel.split('.').join('.\n') : normalizedLabel

  // 获取形状组件
  const ShapeComponent = useMemo(() => getNodeShape3D(shapeId), [shapeId])

  // 获取特效组件
  const effectId = node.meta?.effect
  const EffectComponent = useMemo(() => getNodeEffect(effectId), [effectId])

  // 缩放动画
  const targetScale = isSelected ? 1.3 : isHovered ? 1.15 : 1.0

  // 动画时间累加器 - 使用 ref 避免重复创建
  const animTimeRef = useRef(0)

  // 每帧更新位置 - 使用 delta 代替 Date.now() 提升性能
  useFrame((_, delta) => {
    const position = positionsRef.current.get(node.id)
    if (!position || !groupRef.current) return

    if (isDragging) {
      groupRef.current.position.set(...position)
    } else {
      targetPos.current.set(...position)
      groupRef.current.position.lerp(targetPos.current, 0.15)
    }

    // 缩放动画
    const currentScale = groupRef.current.scale.x
    const newScale = currentScale + (targetScale - currentScale) * 0.1
    groupRef.current.scale.setScalar(newScale)

    // 只有在需要动画时才累加时间
    const needsAnimation = (isClickable && clickableGlowRef.current) || (isRemovable && removableGlowRef.current)
    if (needsAnimation) {
      animTimeRef.current += delta
    }

    // 可点击状态的脉冲动画 - 多层光晕同步呼吸
    if (isClickable && clickableGlowRef.current) {
      const pulse = 0.5 + Math.sin(animTimeRef.current * 1.5) * 0.3  // 0.2 to 0.8 的呼吸系数
      const children = clickableGlowRef.current.children
      for (let i = 0; i < children.length; i++) {
        const material = (children[i] as THREE.Mesh).material as THREE.MeshBasicMaterial
        // 内层更亮，外层更淡
        const baseOpacity = i === 0 ? 0.4 : i === 1 ? 0.25 : 0.12
        material.opacity = baseOpacity * pulse
      }
    }

    // 可删除状态的红色脉冲动画
    if (isRemovable && removableGlowRef.current) {
      const pulse = 0.5 + Math.sin(animTimeRef.current * 2) * 0.4  // 0.1 to 0.9 更强烈的呼吸
      const children = removableGlowRef.current.children
      for (let i = 0; i < children.length; i++) {
        const material = (children[i] as THREE.Mesh).material as THREE.MeshBasicMaterial
        const baseOpacity = i === 0 ? 0.5 : i === 1 ? 0.3 : 0.15
        material.opacity = baseOpacity * pulse
      }
    }
  })

  // 拖拽状态
  const dragStartTime = useRef<number>(0)
  const wasDragging = useRef<boolean>(false)

  const handlePointerDown = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation()
    dragStartTime.current = Date.now()
    wasDragging.current = false
    onDragStart()
    gl.domElement.style.cursor = 'grabbing'
  }

  const handlePointerUp = (e: ThreeEvent<PointerEvent>) => {
    e.stopPropagation()
    if (Date.now() - dragStartTime.current > 150) {
      wasDragging.current = true
    }
    onDragEnd()
    gl.domElement.style.cursor = 'grab'
  }

  const handleClick = (e: ThreeEvent<MouseEvent>) => {
    e.stopPropagation()
    if (!wasDragging.current) {
      onSelect()
    }
    wasDragging.current = false
  }

  return (
    <group
      ref={groupRef}
      position={initialPos}
      onClick={handleClick}
      onPointerDown={handlePointerDown}
      onPointerUp={handlePointerUp}
      onPointerOver={(e) => {
        e.stopPropagation()
        onHover(true)
        gl.domElement.style.cursor = 'grab'
      }}
      onPointerOut={(e) => {
        e.stopPropagation()
        onHover(false)
        gl.domElement.style.cursor = 'auto'
      }}
    >
      {/* 选中效果 - 只用点光源照亮周围 */}
      {isSelected && (
        <pointLight color={color} intensity={5} distance={size * 15} decay={2} />
      )}

      {/* 可点击状态脉冲光晕 - 添加边模式下提示用户点击，多层渐变 */}
      {isClickable && !isSelected && (
        <group ref={clickableGlowRef}>
          {/* 内层光晕 - 最亮 */}
          <mesh>
            <sphereGeometry args={[size * 1.8, 32, 32]} />
            <meshBasicMaterial
              color={color}
              transparent
              opacity={0.4}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
          {/* 中层光晕 */}
          <mesh>
            <sphereGeometry args={[size * 2.8, 32, 32]} />
            <meshBasicMaterial
              color={color}
              transparent
              opacity={0.25}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
          {/* 外层光晕 - 最淡 */}
          <mesh>
            <sphereGeometry args={[size * 4, 32, 32]} />
            <meshBasicMaterial
              color={color}
              transparent
              opacity={0.12}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
        </group>
      )}

      {/* 可删除状态脉冲光晕 - 删除模式下提示用户点击删除，红色警告 */}
      {isRemovable && !isSelected && (
        <group ref={removableGlowRef}>
          {/* 内层光晕 - 最亮 */}
          <mesh>
            <sphereGeometry args={[size * 1.8, 32, 32]} />
            <meshBasicMaterial
              color={REMOVE_COLOR}
              transparent
              opacity={0.5}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
          {/* 中层光晕 */}
          <mesh>
            <sphereGeometry args={[size * 2.8, 32, 32]} />
            <meshBasicMaterial
              color={REMOVE_COLOR}
              transparent
              opacity={0.3}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
          {/* 外层光晕 - 最淡 */}
          <mesh>
            <sphereGeometry args={[size * 4, 32, 32]} />
            <meshBasicMaterial
              color={REMOVE_COLOR}
              transparent
              opacity={0.15}
              blending={THREE.AdditiveBlending}
              depthWrite={false}
            />
          </mesh>
        </group>
      )}

      {/* 不可见的碰撞球体 - 解决 torus 等有洞形状难以点击的问题 */}
      <mesh visible={false}>
        <sphereGeometry args={[size * 1.2, 16, 16]} />
        <meshBasicMaterial />
      </mesh>

      {/* 节点形状 - 使用 assets 组件，渲染在发光层上面 */}
      <ShapeComponent size={size} color={isDimmed ? '#333333' : color} isSelected={isSelected} />

      {/* 证明状态环 - 根据 node.status 渲染 */}
      {!isDimmed && node.status && (
        <StatusRing
          status={node.status as ProofStatusType}
          size={size}
          isSelected={isSelected}
        />
      )}

      {/* 节点特效 - 从 meta.effect 获取 */}
      {EffectComponent && !isDimmed && (
        <EffectComponent size={size} color={color} />
      )}

      {/* 标签：优先使用 meta.label，按 "." 换行显示 */}
      {showLabel && !isDimmed && (
        <Billboard>
          <Text
            position={[0, size * 2, 0]}
            fontSize={size * 0.7}
            color="#ffffff"
            anchorX="center"
            anchorY="bottom"
            outlineWidth={0.02}
            outlineColor="#000000"
            textAlign="center"
            lineHeight={1.2}
          >
            {displayLabel}
          </Text>
        </Billboard>
      )}
    </group>
  )
})

export default Node3D
