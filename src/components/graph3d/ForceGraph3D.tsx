'use client'

/**
 * ForceGraph3D - 3D 力导向图主容器
 *
 * 直接使用后端数据 (Node/Edge from types/node.ts)
 * 数据源：meta.json + canvas.json (通过后端 API)
 */

import { useState, useEffect, useCallback, useMemo, useRef } from 'react'
import { Canvas, useThree, useFrame } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import type { Node, Edge } from '@/types/node'
import type { CustomNode, CustomEdge, Position3D } from '@/lib/canvasStore'
import { useCanvasStore } from '@/lib/canvasStore'
import ForceLayout, { PhysicsParams, DEFAULT_PHYSICS } from './ForceLayout'
import {
  calculateBatchSpawnPositions,
  detectNodeChanges,
  type Position3D as LifecyclePosition3D,
} from '@/lib/nodeLifecycle'
import Node3D from './Node3D'
import Edge3D from './Edge3D'
import type { ProofStatusType } from '@/lib/proofStatus'

// 重导出类型和默认值
export type { PhysicsParams }
export { DEFAULT_PHYSICS }

// 虚构节点颜色
const CUSTOM_NODE_COLOR = '#666666'

interface HighlightedEdge {
  id: string
  source: string
  target: string
}

interface ForceGraph3DProps {
  nodes: Node[]
  edges: Edge[]
  customNodes?: CustomNode[]
  customEdges?: CustomEdge[]
  selectedNodeId?: string | null
  focusNodeId?: string | null
  focusEdgeId?: string | null  // 聚焦到边（source->target 格式）
  highlightedEdge?: HighlightedEdge | null
  onNodeSelect?: (node: Node | null) => void
  onEdgeSelect?: (edge: { id: string; source: string; target: string } | null) => void
  showLabels?: boolean
  initialCameraPosition?: [number, number, number]
  initialCameraTarget?: [number, number, number]
  onCameraChange?: (position: [number, number, number], target: [number, number, number]) => void
  physics?: PhysicsParams
  isAddingEdge?: boolean
  isRemovingNodes?: boolean  // 删除模式
}

// 相机聚焦控制
function CameraController({
  targetPosition,
  enabled,
  controlsRef,
}: {
  targetPosition: [number, number, number] | null
  enabled: boolean
  controlsRef: React.RefObject<any>
}) {
  const { camera } = useThree()
  const isAnimating = useRef(false)
  const progress = useRef(0)
  const startCameraPos = useRef(new THREE.Vector3())
  const endCameraPos = useRef(new THREE.Vector3())
  const startTarget = useRef(new THREE.Vector3())
  const endTarget = useRef(new THREE.Vector3())

  useEffect(() => {
    if (enabled && targetPosition && controlsRef.current) {
      isAnimating.current = true
      progress.current = 0
      startCameraPos.current.copy(camera.position)
      startTarget.current.copy(controlsRef.current.target)
      endTarget.current.set(...targetPosition)
      const offset = new THREE.Vector3().subVectors(camera.position, controlsRef.current.target)
      endCameraPos.current.set(
        targetPosition[0] + offset.x,
        targetPosition[1] + offset.y,
        targetPosition[2] + offset.z
      )
    }
  }, [targetPosition, enabled, camera, controlsRef])

  useFrame((_, delta) => {
    if (isAnimating.current && controlsRef.current) {
      progress.current = Math.min(progress.current + delta * 2.5, 1)
      const t = 1 - Math.pow(1 - progress.current, 3)
      camera.position.lerpVectors(startCameraPos.current, endCameraPos.current, t)
      controlsRef.current.target.lerpVectors(startTarget.current, endTarget.current, t)
      controlsRef.current.update()
      if (progress.current >= 1) isAnimating.current = false
    }
  })

  return null
}

// 边聚焦相机控制 - 让边平行于屏幕并居中
function EdgeCameraController({
  sourcePosition,
  targetPosition,
  enabled,
  controlsRef,
}: {
  sourcePosition: [number, number, number] | null
  targetPosition: [number, number, number] | null
  enabled: boolean
  controlsRef: React.RefObject<any>
}) {
  const { camera } = useThree()
  const isAnimating = useRef(false)
  const progress = useRef(0)
  const startCameraPos = useRef(new THREE.Vector3())
  const endCameraPos = useRef(new THREE.Vector3())
  const startTarget = useRef(new THREE.Vector3())
  const endTarget = useRef(new THREE.Vector3())

  useEffect(() => {
    if (enabled && sourcePosition && targetPosition && controlsRef.current) {
      isAnimating.current = true
      progress.current = 0

      // 计算边的中点
      const midPoint = new THREE.Vector3(
        (sourcePosition[0] + targetPosition[0]) / 2,
        (sourcePosition[1] + targetPosition[1]) / 2,
        (sourcePosition[2] + targetPosition[2]) / 2
      )

      // 计算边的方向
      const edgeDir = new THREE.Vector3(
        targetPosition[0] - sourcePosition[0],
        targetPosition[1] - sourcePosition[1],
        targetPosition[2] - sourcePosition[2]
      )
      const edgeLength = edgeDir.length()
      edgeDir.normalize()

      // 计算一个垂直于边的方向（相机位置）
      // 使用世界 Y 轴作为参考，计算垂直于边的方向
      const worldUp = new THREE.Vector3(0, 1, 0)
      let perpendicular = new THREE.Vector3().crossVectors(edgeDir, worldUp).normalize()

      // 如果边几乎垂直，使用 X 轴作为参考
      if (perpendicular.length() < 0.1) {
        perpendicular = new THREE.Vector3().crossVectors(edgeDir, new THREE.Vector3(1, 0, 0)).normalize()
      }

      // 相机距离：根据边长度调整，确保整条边可见
      const distance = Math.max(edgeLength * 1.5, 20)

      // 计算相机目标位置：从中点沿垂直方向移动
      const cameraPos = new THREE.Vector3().copy(midPoint).add(perpendicular.multiplyScalar(distance))

      startCameraPos.current.copy(camera.position)
      startTarget.current.copy(controlsRef.current.target)
      endCameraPos.current.copy(cameraPos)
      endTarget.current.copy(midPoint)
    }
  }, [sourcePosition, targetPosition, enabled, camera, controlsRef])

  useFrame((_, delta) => {
    if (isAnimating.current && controlsRef.current) {
      progress.current = Math.min(progress.current + delta * 2, 1)
      const t = 1 - Math.pow(1 - progress.current, 3) // ease out cubic

      camera.position.lerpVectors(startCameraPos.current, endCameraPos.current, t)
      controlsRef.current.target.lerpVectors(startTarget.current, endTarget.current, t)
      controlsRef.current.update()

      if (progress.current >= 1) isAnimating.current = false
    }
  })

  return null
}

// 相机初始化
function CameraInitializer({
  initialPosition,
  initialTarget,
  controlsRef,
}: {
  initialPosition?: [number, number, number]
  initialTarget?: [number, number, number]
  controlsRef: React.RefObject<any>
}) {
  const { camera } = useThree()
  const initialized = useRef(false)

  useEffect(() => {
    if (initialized.current || !controlsRef.current) return
    if (initialPosition) camera.position.set(...initialPosition)
    if (initialTarget) controlsRef.current.target.set(...initialTarget)
    controlsRef.current.update()
    initialized.current = true
  }, [camera, controlsRef, initialPosition, initialTarget])

  return null
}

// 相机变化监听 - 仅在用户停止操作后保存
function CameraSaver({
  controlsRef,
  onCameraChange,
}: {
  controlsRef: React.RefObject<any>
  onCameraChange?: (position: [number, number, number], target: [number, number, number]) => void
}) {
  const { camera } = useThree()
  const pendingSave = useRef<ReturnType<typeof setTimeout> | null>(null)
  const lastSavedPos = useRef<[number, number, number]>([0, 0, 0])
  const lastSavedTarget = useRef<[number, number, number]>([0, 0, 0])

  useEffect(() => {
    if (!controlsRef.current || !onCameraChange) return

    const controls = controlsRef.current

    const handleChange = () => {
      // 清除之前的待保存
      if (pendingSave.current) {
        clearTimeout(pendingSave.current)
      }

      // 延迟保存，等用户停止操作
      pendingSave.current = setTimeout(() => {
        const pos = camera.position
        const target = controls.target
        const threshold = 1.0

        const posChanged = Math.abs(pos.x - lastSavedPos.current[0]) > threshold ||
          Math.abs(pos.y - lastSavedPos.current[1]) > threshold ||
          Math.abs(pos.z - lastSavedPos.current[2]) > threshold
        const targetChanged = Math.abs(target.x - lastSavedTarget.current[0]) > threshold ||
          Math.abs(target.y - lastSavedTarget.current[1]) > threshold ||
          Math.abs(target.z - lastSavedTarget.current[2]) > threshold

        if (posChanged || targetChanged) {
          lastSavedPos.current = [pos.x, pos.y, pos.z]
          lastSavedTarget.current = [target.x, target.y, target.z]
          onCameraChange([pos.x, pos.y, pos.z], [target.x, target.y, target.z])
        }
      }, 1000) // 用户停止操作 1 秒后才保存
    }

    controls.addEventListener('change', handleChange)

    return () => {
      controls.removeEventListener('change', handleChange)
      if (pendingSave.current) {
        clearTimeout(pendingSave.current)
      }
    }
  }, [camera, controlsRef, onCameraChange])

  return null
}

// 场景内容
function GraphScene({
  nodes,
  edges,
  positionsRef,
  selectedNodeId,
  focusNodeId,
  focusEdgeId,
  highlightedEdge,
  onNodeSelect,
  onEdgeSelect,
  showLabels,
  initialCameraPosition,
  initialCameraTarget,
  onCameraChange,
  physics,
  isAddingEdge = false,
  isRemovingNodes = false,
  savedPositionCount = 0,
  onStable,
}: {
  nodes: Node[]
  edges: Edge[]
  positionsRef: React.MutableRefObject<Map<string, [number, number, number]>>
  selectedNodeId: string | null
  focusNodeId: string | null
  focusEdgeId: string | null
  highlightedEdge: HighlightedEdge | null
  onNodeSelect: (node: Node | null) => void
  onEdgeSelect: (edge: { id: string; source: string; target: string } | null) => void
  showLabels: boolean
  initialCameraPosition?: [number, number, number]
  initialCameraTarget?: [number, number, number]
  onCameraChange?: (position: [number, number, number], target: [number, number, number]) => void
  physics?: PhysicsParams
  isAddingEdge?: boolean
  isRemovingNodes?: boolean
  savedPositionCount?: number
  onStable?: () => void
}) {
  // 节点聚焦
  const focusPosition = focusNodeId ? positionsRef.current.get(focusNodeId) || null : null
  const prevFocusNodeId = useRef<string | null>(null)
  const shouldFocusNode = focusNodeId !== prevFocusNodeId.current && focusNodeId !== null

  useEffect(() => { prevFocusNodeId.current = focusNodeId }, [focusNodeId])

  // 边聚焦
  const prevFocusEdgeId = useRef<string | null>(null)
  const shouldFocusEdge = focusEdgeId !== prevFocusEdgeId.current && focusEdgeId !== null

  useEffect(() => { prevFocusEdgeId.current = focusEdgeId }, [focusEdgeId])

  // 解析边 ID 获取 source 和 target 位置
  const edgeFocusPositions = useMemo(() => {
    if (!focusEdgeId) return { source: null, target: null }
    const parts = focusEdgeId.split('->')
    if (parts.length !== 2) return { source: null, target: null }
    const [sourceId, targetId] = parts
    const sourcePos = positionsRef.current.get(sourceId) || null
    const targetPos = positionsRef.current.get(targetId) || null
    return { source: sourcePos, target: targetPos }
  }, [focusEdgeId, positionsRef])

  const [hoveredNodeId, setHoveredNodeId] = useState<string | null>(null)
  const [draggingNodeId, setDraggingNodeId] = useState<string | null>(null)
  const controlsRef = useRef<any>(null)

  // 计算相关边
  const relatedEdges = useMemo(() => {
    const activeId = hoveredNodeId || selectedNodeId
    if (!activeId) return { inputs: new Set<string>(), outputs: new Set<string>() }
    const inputs = new Set<string>()
    const outputs = new Set<string>()
    edges.forEach(e => {
      if (e.target === activeId) inputs.add(e.id)
      if (e.source === activeId) outputs.add(e.id)
    })
    return { inputs, outputs }
  }, [hoveredNodeId, selectedNodeId, edges])

  // 检测双向边（A→B 和 B→A 同时存在）
  const bidirectionalEdges = useMemo(() => {
    const edgeSet = new Set<string>()
    const edgePairs = new Map<string, string>() // key: "source->target", value: edge.id

    edges.forEach(e => {
      edgePairs.set(`${e.source}->${e.target}`, e.id)
    })

    edges.forEach(e => {
      const reverseKey = `${e.target}->${e.source}`
      if (edgePairs.has(reverseKey)) {
        // 两个边都是双向的一部分
        edgeSet.add(e.id)
        edgeSet.add(edgePairs.get(reverseKey)!)
      }
    })

    return edgeSet
  }, [edges])

  // 节点状态 Map - 用于边颜色计算
  const nodeStatusMap = useMemo(() => {
    const map = new Map<string, ProofStatusType>()
    nodes.forEach(node => {
      if (node.status) {
        map.set(node.id, node.status as ProofStatusType)
      }
    })
    return map
  }, [nodes])

  // 边点击处理器
  const edgeClickHandlers = useMemo(() => {
    const handlers = new Map<string, () => void>()
    edges.forEach(e => {
      handlers.set(e.id, () => onEdgeSelect({ id: e.id, source: e.source, target: e.target }))
    })
    return handlers
  }, [edges, onEdgeSelect])

  return (
    <>
      <ambientLight intensity={0.8} />
      <directionalLight position={[10, 15, 10]} intensity={3.0} />
      <pointLight position={[-10, -10, -10]} intensity={0.5} />

      <ForceLayout
        nodes={nodes}
        edges={edges}
        positionsRef={positionsRef}
        draggingNodeId={draggingNodeId}
        setDraggingNodeId={setDraggingNodeId}
        running={true}
        physics={physics}
        savedPositionCount={savedPositionCount}
        onStable={onStable}
      />

      {edges.map(edge => {
        if (!positionsRef.current.has(edge.source) || !positionsRef.current.has(edge.target)) return null
        const isInput = relatedEdges.inputs.has(edge.id)
        const isOutput = relatedEdges.outputs.has(edge.id)
        const isSelectedEdge = highlightedEdge && edge.source === highlightedEdge.source && edge.target === highlightedEdge.target
        const isDimmed = highlightedEdge !== null && !isSelectedEdge
        const isHighlighted = !!(isInput || isOutput || isSelectedEdge)
        const isBidirectional = bidirectionalEdges.has(edge.id)

        return (
          <Edge3D
            key={edge.id}
            edge={edge}
            positionsRef={positionsRef}
            isHighlighted={isHighlighted}
            highlightType={isSelectedEdge ? 'selected' : isInput ? 'input' : isOutput ? 'output' : 'none'}
            isDimmed={isDimmed}
            isBidirectional={isBidirectional}
            onClick={edgeClickHandlers.get(edge.id)}
            nodeStatusMap={nodeStatusMap}
          />
        )
      })}

      {nodes.map(node => {
        if (!positionsRef.current.has(node.id)) return null
        const isDimmedByEdge = highlightedEdge !== null && node.id !== highlightedEdge.source && node.id !== highlightedEdge.target
        const isEdgeEndpoint = highlightedEdge !== null && (node.id === highlightedEdge.source || node.id === highlightedEdge.target)

        return (
          <Node3D
            key={node.id}
            node={node}
            positionsRef={positionsRef}
            isSelected={selectedNodeId === node.id || isEdgeEndpoint}
            isHovered={hoveredNodeId === node.id}
            isDimmed={isDimmedByEdge}
            isClickable={isAddingEdge && selectedNodeId !== node.id}
            isRemovable={isRemovingNodes}
            onSelect={() => onNodeSelect(node)}
            onHover={(h) => setHoveredNodeId(h ? node.id : null)}
            onDragStart={() => setDraggingNodeId(node.id)}
            onDragEnd={() => setDraggingNodeId(null)}
            isDragging={draggingNodeId === node.id}
            showLabel={showLabels}
          />
        )
      })}

      <OrbitControls ref={controlsRef} enablePan enableZoom enableRotate minDistance={5} maxDistance={100} />
      <CameraController targetPosition={focusPosition} enabled={shouldFocusNode} controlsRef={controlsRef} />
      <EdgeCameraController
        sourcePosition={edgeFocusPositions.source}
        targetPosition={edgeFocusPositions.target}
        enabled={shouldFocusEdge}
        controlsRef={controlsRef}
      />
      <CameraInitializer initialPosition={initialCameraPosition} initialTarget={initialCameraTarget} controlsRef={controlsRef} />
      <CameraSaver controlsRef={controlsRef} onCameraChange={onCameraChange} />
    </>
  )
}

export function ForceGraph3D({
  nodes,
  edges,
  customNodes = [],
  customEdges = [],
  selectedNodeId = null,
  focusNodeId = null,
  focusEdgeId = null,
  highlightedEdge = null,
  onNodeSelect,
  onEdgeSelect,
  showLabels = true,
  initialCameraPosition,
  initialCameraTarget,
  onCameraChange,
  physics,
  isAddingEdge = false,
  isRemovingNodes = false,
}: ForceGraph3DProps) {
  const positionsRef = useRef<Map<string, [number, number, number]>>(new Map())

  // 将 customNodes 转换为 Node 类型
  const customNodesAsNodes: Node[] = useMemo(() => {
    return customNodes.map(cn => ({
      id: cn.id,
      name: cn.name,
      kind: 'custom' as const,
      status: 'unknown' as const,
      filePath: '',
      lineNumber: 0,
      content: '',
      references: [],
      dependsOnCount: 0,
      usedByCount: 0,
      depth: 0,
      defaultColor: CUSTOM_NODE_COLOR,
      defaultSize: 1.0,
      defaultShape: 'octahedron',
      meta: {
        notes: cn.notes,
      },
    }))
  }, [customNodes])

  // 将 customEdges 转换为 Edge 类型
  const customEdgesAsEdges: Edge[] = useMemo(() => {
    return customEdges.map(ce => ({
      id: ce.id,
      source: ce.source,
      target: ce.target,
      fromLean: false,
      defaultColor: '#888888',
      defaultWidth: 1.0,
      defaultStyle: 'dashed',
      meta: {
        notes: ce.notes,
        style: ce.style,
        effect: ce.effect,
        width: ce.width,
        color: ce.color,
      },
    }))
  }, [customEdges])

  // 合并所有节点和边
  const allNodes = useMemo(() => [...nodes, ...customNodesAsNodes], [nodes, customNodesAsNodes])
  const allEdges = useMemo(() => [...edges, ...customEdgesAsEdges], [edges, customEdgesAsEdges])

  // 追踪上一次的节点 ID，用于检测变化
  const prevNodeIdsRef = useRef<Set<string>>(new Set())

  // 从 canvasStore 获取保存的位置
  const canvasPositions = useCanvasStore((state) => state.positions)

  // 记录有多少节点有保存的位置（用于决定是否跳过物理模拟）
  const [savedPositionCount, setSavedPositionCount] = useState(0)

  // 初始化节点位置（包括虚构节点）
  // 使用 nodeLifecycle 模块进行智能位置计算
  useEffect(() => {
    if (allNodes.length === 0) {
      positionsRef.current.clear()
      prevNodeIdsRef.current.clear()
      setSavedPositionCount(0)
      return
    }

    const currentIds = new Set(allNodes.map(n => n.id))

    // 检测节点变化
    const { added, removed } = detectNodeChanges(prevNodeIdsRef.current, currentIds)

    // 删除不存在的节点
    for (const id of removed) {
      positionsRef.current.delete(id)
    }

    // 如果有新节点，使用智能位置计算
    if (added.length > 0) {
      // 从 canvasStore.positions 读取保存的位置（3D: {x, y, z}）
      const savedPositions = new Map<string, LifecyclePosition3D | undefined>()
      let savedCount = 0
      for (const id of added) {
        const pos = canvasPositions[id]
        if (pos) {
          // 转换为 [x, y, z] 格式
          savedPositions.set(id, [pos.x, pos.y, pos.z])
          savedCount++
        } else {
          savedPositions.set(id, undefined)
        }
      }

      // 更新保存位置计数（累加现有的）
      setSavedPositionCount(prev => prev + savedCount)

      // 获取现有节点的位置（不包括即将删除的）
      const existingPositions = new Map<string, LifecyclePosition3D>()
      for (const [id, pos] of positionsRef.current.entries()) {
        if (currentIds.has(id) && !added.includes(id)) {
          existingPositions.set(id, pos)
        }
      }

      // 批量计算新节点位置
      const newPositions = calculateBatchSpawnPositions(
        added,
        savedPositions,
        existingPositions,
        allEdges
      )

      // 应用新位置
      for (const [id, pos] of newPositions.entries()) {
        positionsRef.current.set(id, pos)
      }
    }

    // 更新追踪的节点 ID
    prevNodeIdsRef.current = currentIds
  }, [allNodes, allEdges, canvasPositions])

  const handleNodeSelect = useCallback((node: Node | null) => onNodeSelect?.(node), [onNodeSelect])
  const handleEdgeSelect = useCallback((edge: { id: string; source: string; target: string } | null) => onEdgeSelect?.(edge), [onEdgeSelect])

  // 获取 updatePositions 函数用于保存位置
  const updatePositions = useCanvasStore((state) => state.updatePositions)

  // 物理模拟稳定后保存所有节点位置
  const handleStable = useCallback(() => {
    const positions: Record<string, Position3D> = {}
    for (const [id, pos] of positionsRef.current.entries()) {
      positions[id] = { x: pos[0], y: pos[1], z: pos[2] }
    }
    console.log('[ForceGraph3D] Simulation stable, saving', Object.keys(positions).length, 'positions')
    updatePositions(positions)
  }, [updatePositions])

  if (allNodes.length === 0) {
    return (
      <div className="w-full h-full bg-[#0a0a0f] flex items-center justify-center text-white/40">
        No nodes to display
      </div>
    )
  }

  return (
    <div className="w-full h-full bg-[#0a0a0f]">
      <Canvas camera={{ position: [0, 0, 20], fov: 60 }} onPointerMissed={() => handleNodeSelect(null)}>
        <GraphScene
          nodes={allNodes}
          edges={allEdges}
          positionsRef={positionsRef}
          selectedNodeId={selectedNodeId}
          focusNodeId={focusNodeId}
          focusEdgeId={focusEdgeId}
          highlightedEdge={highlightedEdge}
          onNodeSelect={handleNodeSelect}
          onEdgeSelect={handleEdgeSelect}
          showLabels={showLabels}
          initialCameraPosition={initialCameraPosition}
          initialCameraTarget={initialCameraTarget}
          onCameraChange={onCameraChange}
          physics={physics}
          isAddingEdge={isAddingEdge}
          isRemovingNodes={isRemovingNodes}
          savedPositionCount={savedPositionCount}
          onStable={handleStable}
        />
      </Canvas>
      <div className="absolute bottom-4 left-4 text-xs text-white/40 font-mono bg-black/60 px-2 py-1 rounded">
        {nodes.length} nodes{customNodes.length > 0 ? ` + ${customNodes.length} custom` : ''} | {edges.length} edges{customEdges.length > 0 ? ` + ${customEdges.length} custom` : ''} | 3D
      </div>
    </div>
  )
}

export default ForceGraph3D
