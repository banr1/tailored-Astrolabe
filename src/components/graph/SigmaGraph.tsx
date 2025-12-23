'use client'

/**
 * ForceGraph2D - 使用 d3-force + Canvas 渲染力导向图
 *
 * 完全模仿 Obsidian 的效果：
 * - 节点间斥力
 * - 连接节点间弹簧引力
 * - 拖动时连线拉长，相连节点跟随
 * - 平滑的物理模拟
 */

import { useEffect, useRef, useMemo } from 'react'
import * as d3 from 'd3'
import { Node, Edge, getNodeColor, KIND_COLORS } from '@/lib/store'
import { INTERACTION_STYLES } from '@/lib/interactions'

interface ForceNode extends d3.SimulationNodeDatum {
  id: string
  name: string
  color: string
  originalNode: Node
}

interface ForceLink extends d3.SimulationLinkDatum<ForceNode> {
  source: ForceNode | string
  target: ForceNode | string
  id: string  // edge id for highlighting
}

interface HighlightedEdge {
  id: string
  source: string
  target: string
}

interface SigmaGraphProps {
  nodes: Node[]
  edges: Edge[]
  projectPath?: string
  onNodeClick?: (node: Node | null) => void
  onEdgeSelect?: (edge: HighlightedEdge | null) => void
  selectedNodeId?: string | null
  focusNodeId?: string | null
  highlightedEdge?: HighlightedEdge | null
  showLabels?: boolean
}

const styles = INTERACTION_STYLES['2d']

export function SigmaGraph({ nodes, edges, onNodeClick, onEdgeSelect, selectedNodeId, focusNodeId, highlightedEdge, showLabels = true }: SigmaGraphProps) {
  const canvasRef = useRef<HTMLCanvasElement>(null)
  const simulationRef = useRef<d3.Simulation<ForceNode, ForceLink> | null>(null)
  const transformRef = useRef(d3.zoomIdentity)
  const nodesDataRef = useRef<ForceNode[]>([])
  const linksDataRef = useRef<ForceLink[]>([])
  const zoomRef = useRef<d3.ZoomBehavior<HTMLCanvasElement, unknown> | null>(null)

  // 使用 ref 存储这些值，避免变化触发重新初始化
  const onNodeClickRef = useRef(onNodeClick)
  const onEdgeSelectRef = useRef(onEdgeSelect)
  const selectedNodeIdRef = useRef(selectedNodeId)
  const highlightedEdgeRef = useRef(highlightedEdge)
  const showLabelsRef = useRef(showLabels)

  // 每次渲染时更新 ref
  onNodeClickRef.current = onNodeClick
  onEdgeSelectRef.current = onEdgeSelect
  selectedNodeIdRef.current = selectedNodeId
  highlightedEdgeRef.current = highlightedEdge
  showLabelsRef.current = showLabels

  // 稳定化 nodes 和 edges - 只有内容真正变化时才更新
  const nodesKey = useMemo(() => nodes.map(n => n.id).sort().join(','), [nodes])
  const edgesKey = useMemo(() => edges.map(e => `${e.source}-${e.target}`).sort().join(','), [edges])

  const stableNodes = useMemo(() => nodes, [nodesKey])
  const stableEdges = useMemo(() => edges, [edgesKey])

  // 渲染函数 - 使用 ref，不放在依赖数组
  const renderRef = useRef<() => void>(() => {})

  renderRef.current = () => {
    const canvas = canvasRef.current
    if (!canvas) return

    const ctx = canvas.getContext('2d')
    if (!ctx) return

    const rect = canvas.getBoundingClientRect()
    const width = rect.width
    const height = rect.height
    const transform = transformRef.current

    // 清空画布
    ctx.save()
    ctx.setTransform(1, 0, 0, 1, 0, 0) // 重置变换
    ctx.fillStyle = '#0a0a0a'
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.restore()

    ctx.save()
    ctx.translate(transform.x, transform.y)
    ctx.scale(transform.k, transform.k)

    // 画边
    const currentHighlightedEdge = highlightedEdgeRef.current
    const hasHighlightedEdge = currentHighlightedEdge !== null && currentHighlightedEdge !== undefined
    const currentSelectedId = selectedNodeIdRef.current

    // 计算选中节点的相关边（input/output）
    const inputEdges = new Set<string>()
    const outputEdges = new Set<string>()
    if (currentSelectedId && !hasHighlightedEdge) {
      linksDataRef.current.forEach(link => {
        const source = link.source as ForceNode
        const target = link.target as ForceNode
        if (target.id === currentSelectedId) inputEdges.add(link.id)
        if (source.id === currentSelectedId) outputEdges.add(link.id)
      })
    }
    const hasRelatedEdges = inputEdges.size > 0 || outputEdges.size > 0

    linksDataRef.current.forEach(link => {
      const source = link.source as ForceNode
      const target = link.target as ForceNode
      if (source.x != null && source.y != null && target.x != null && target.y != null) {
        const isSelectedEdge = hasHighlightedEdge &&
          source.id === currentHighlightedEdge.source &&
          target.id === currentHighlightedEdge.target
        const isInputEdge = inputEdges.has(link.id)
        const isOutputEdge = outputEdges.has(link.id)
        const isDimmedByHighlight = hasHighlightedEdge && !isSelectedEdge
        const isDimmedByRelated = hasRelatedEdges && !isInputEdge && !isOutputEdge

        ctx.beginPath()
        ctx.moveTo(source.x, source.y)
        ctx.lineTo(target.x, target.y)

        if (isSelectedEdge) {
          ctx.strokeStyle = styles.edge.selected.color
          ctx.lineWidth = styles.edge.selected.width / transform.k
        } else if (isInputEdge) {
          ctx.strokeStyle = styles.edge.input.color
          ctx.lineWidth = styles.edge.input.width / transform.k
        } else if (isOutputEdge) {
          ctx.strokeStyle = styles.edge.output.color
          ctx.lineWidth = styles.edge.output.width / transform.k
        } else if (isDimmedByHighlight || isDimmedByRelated) {
          ctx.strokeStyle = `rgba(255, 255, 255, ${styles.edge.dimmed.opacity})`
          ctx.lineWidth = 1 / transform.k
        } else {
          ctx.strokeStyle = styles.edge.normal.color
          ctx.lineWidth = styles.edge.normal.width / transform.k
        }
        ctx.stroke()
      }
    })

    // 画节点
    nodesDataRef.current.forEach(node => {
      if (node.x == null || node.y == null) return

      const isSelected = node.id === currentSelectedId
      const isEdgeEndpoint = hasHighlightedEdge &&
        (node.id === currentHighlightedEdge.source || node.id === currentHighlightedEdge.target)
      const isDimmedByEdge = hasHighlightedEdge && !isEdgeEndpoint
      const radius = (isSelected || isEdgeEndpoint) ? 8 : 5

      // 选中节点的光晕效果
      if (isSelected || isEdgeEndpoint) {
        ctx.beginPath()
        ctx.arc(node.x, node.y, radius + styles.node.selected.glowRadius, 0, 2 * Math.PI)
        ctx.fillStyle = styles.node.selected.glowColor
        ctx.fill()
      }

      // 节点圆
      ctx.beginPath()
      ctx.arc(node.x, node.y, radius, 0, 2 * Math.PI)
      if (isDimmedByEdge) {
        ctx.fillStyle = node.color
        ctx.globalAlpha = styles.node.dimmed.opacity
      } else {
        ctx.fillStyle = isSelected ? '#ffffff' : node.color
        ctx.globalAlpha = 1
      }
      ctx.fill()
      ctx.globalAlpha = 1

      // 标签（需要开启 showLabels，且缩放足够大时显示，选中节点始终显示）
      if (showLabelsRef.current && (transform.k > 0.5 || isSelected || isEdgeEndpoint)) {
        ctx.font = `${((isSelected || isEdgeEndpoint) ? 12 : 11) / transform.k}px monospace`
        ctx.fillStyle = (isSelected || isEdgeEndpoint) ? 'rgba(255, 255, 255, 0.9)' : (isDimmedByEdge ? `rgba(255, 255, 255, ${styles.node.dimmed.opacity})` : 'rgba(255, 255, 255, 0.7)')
        ctx.textAlign = 'center'
        ctx.textBaseline = 'top'
        const label = node.name.length > 25 ? node.name.slice(0, 22) + '...' : node.name
        ctx.fillText(label, node.x, node.y + radius + 3)
      }
    })

    ctx.restore()
  }

  // 初始化 - 只在 nodes/edges 内容真正变化时执行
  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas || stableNodes.length === 0) return

    // 设置 canvas 尺寸
    const resize = () => {
      const rect = canvas.getBoundingClientRect()
      canvas.width = rect.width * window.devicePixelRatio
      canvas.height = rect.height * window.devicePixelRatio
      const ctx = canvas.getContext('2d')
      if (ctx) {
        ctx.scale(window.devicePixelRatio, window.devicePixelRatio)
      }
      renderRef.current()
    }
    resize()
    window.addEventListener('resize', resize)

    // 创建节点数据
    const nodeMap = new Map<string, ForceNode>()
    const forceNodes: ForceNode[] = stableNodes.map(n => {
      const node: ForceNode = {
        id: n.id,
        name: n.name,
        color: getNodeColor(n),
        originalNode: n,
        x: undefined,
        y: undefined,
      }
      nodeMap.set(n.id, node)
      return node
    })

    // 创建边数据
    const forceLinks: ForceLink[] = stableEdges
      .filter(e => nodeMap.has(e.source) && nodeMap.has(e.target))
      .map(e => ({
        source: e.source,
        target: e.target,
        id: `${e.source}->${e.target}`,
      }))

    nodesDataRef.current = forceNodes
    linksDataRef.current = forceLinks

    // 创建力模拟 - Obsidian 风格参数
    const rect = canvas.getBoundingClientRect()
    const simulation = d3.forceSimulation<ForceNode>(forceNodes)
      .force('link', d3.forceLink<ForceNode, ForceLink>(forceLinks)
        .id(d => d.id)
        .distance(80)
        .strength(0.3))
      .force('charge', d3.forceManyBody()
        .strength(-200)
        .distanceMax(500))
      .force('center', d3.forceCenter(rect.width / 2, rect.height / 2).strength(0.05))
      .force('collision', d3.forceCollide(15))
      .alphaDecay(0.01)
      .velocityDecay(0.3)

    simulation.on('tick', () => renderRef.current())
    simulationRef.current = simulation

    // 查找节点
    const findNode = (x: number, y: number): ForceNode | null => {
      const transform = transformRef.current
      const px = (x - transform.x) / transform.k
      const py = (y - transform.y) / transform.k

      for (const node of forceNodes) {
        if (node.x == null || node.y == null) continue
        const dx = node.x - px
        const dy = node.y - py
        if (dx * dx + dy * dy < 100) {
          return node
        }
      }
      return null
    }

    // 查找边 - 计算点到线段的距离
    const findEdge = (x: number, y: number): ForceLink | null => {
      const transform = transformRef.current
      const px = (x - transform.x) / transform.k
      const py = (y - transform.y) / transform.k
      const threshold = 8 / transform.k  // 点击容差

      for (const link of linksDataRef.current) {
        const source = link.source as ForceNode
        const target = link.target as ForceNode
        if (source.x == null || source.y == null || target.x == null || target.y == null) continue

        // 计算点到线段的距离
        const dx = target.x - source.x
        const dy = target.y - source.y
        const length = Math.sqrt(dx * dx + dy * dy)
        if (length === 0) continue

        // 投影点在线段上的位置 (0-1)
        const t = Math.max(0, Math.min(1,
          ((px - source.x) * dx + (py - source.y) * dy) / (length * length)
        ))

        // 投影点坐标
        const projX = source.x + t * dx
        const projY = source.y + t * dy

        // 点到投影点的距离
        const dist = Math.sqrt((px - projX) ** 2 + (py - projY) ** 2)

        if (dist < threshold) {
          return link
        }
      }
      return null
    }

    // 拖动
    let dragNode: ForceNode | null = null

    const drag = d3.drag<HTMLCanvasElement, unknown>()
      .subject((event) => {
        const node = findNode(event.x, event.y)
        if (node) {
          return { x: node.x, y: node.y, node }
        }
        return null
      })
      .on('start', (event) => {
        if (!event.subject) return
        dragNode = event.subject.node as ForceNode
        simulation.alphaTarget(0.3).restart()
        dragNode.fx = dragNode.x
        dragNode.fy = dragNode.y
      })
      .on('drag', (event) => {
        if (!dragNode) return
        const transform = transformRef.current
        dragNode.fx = (event.x - transform.x) / transform.k
        dragNode.fy = (event.y - transform.y) / transform.k
      })
      .on('end', () => {
        if (dragNode) {
          simulation.alphaTarget(0)
          dragNode.fx = null
          dragNode.fy = null
          dragNode = null
        }
      })

    // 缩放
    const zoom = d3.zoom<HTMLCanvasElement, unknown>()
      .scaleExtent([0.1, 10])
      .filter((event) => {
        if (event.type === 'mousedown') {
          const r = canvas.getBoundingClientRect()
          const node = findNode(event.clientX - r.left, event.clientY - r.top)
          if (node) return false
        }
        return true
      })
      .on('zoom', (event) => {
        transformRef.current = event.transform
        renderRef.current()
      })

    zoomRef.current = zoom

    // 点击检测 - 使用距离阈值区分点击和拖动
    let mouseDownPos: { x: number; y: number } | null = null
    const DRAG_THRESHOLD = 5 // 超过5像素才算拖动

    const handleMouseDown = (e: MouseEvent) => {
      mouseDownPos = { x: e.clientX, y: e.clientY }
    }

    const handleClick = (e: MouseEvent) => {
      // 如果移动距离超过阈值，认为是拖动，不触发点击
      if (mouseDownPos) {
        const dx = e.clientX - mouseDownPos.x
        const dy = e.clientY - mouseDownPos.y
        if (dx * dx + dy * dy > DRAG_THRESHOLD * DRAG_THRESHOLD) {
          return
        }
      }

      const r = canvas.getBoundingClientRect()
      const clickX = e.clientX - r.left
      const clickY = e.clientY - r.top

      // 优先检测节点
      const node = findNode(clickX, clickY)
      if (node) {
        onNodeClickRef.current?.(node.originalNode)
        return
      }

      // 其次检测边
      const edge = findEdge(clickX, clickY)
      if (edge) {
        const source = edge.source as ForceNode
        const target = edge.target as ForceNode
        onEdgeSelectRef.current?.({
          id: edge.id,
          source: source.id,
          target: target.id,
        })
        return
      }

      // 点击空白处
      onNodeClickRef.current?.(null)
      onEdgeSelectRef.current?.(null)
    }

    // 应用
    const selection = d3.select(canvas)
    selection.call(zoom)
    selection.call(drag)

    canvas.addEventListener('mousedown', handleMouseDown)
    canvas.addEventListener('click', handleClick)

    // 初始居中
    const initialTransform = d3.zoomIdentity
      .translate(rect.width / 2, rect.height / 2)
      .scale(0.8)
      .translate(-rect.width / 2, -rect.height / 2)
    selection.call(zoom.transform, initialTransform)

    return () => {
      simulation.stop()
      window.removeEventListener('resize', resize)
      canvas.removeEventListener('mousedown', handleMouseDown)
      canvas.removeEventListener('click', handleClick)
    }
  }, [stableNodes, stableEdges])

  // 选中变化时只重绘，不重新初始化
  useEffect(() => {
    renderRef.current()
  }, [selectedNodeId])

  // 边高亮变化时重绘
  useEffect(() => {
    renderRef.current()
  }, [highlightedEdge])

  // 标签显示变化时重绘
  useEffect(() => {
    renderRef.current()
  }, [showLabels])

  // 聚焦到指定节点 - 平滑移动让节点居中
  const prevFocusNodeId = useRef<string | null | undefined>(null)
  useEffect(() => {
    // 只在 focusNodeId 变化时触发
    if (focusNodeId === prevFocusNodeId.current) return
    prevFocusNodeId.current = focusNodeId

    if (!focusNodeId || !canvasRef.current || !zoomRef.current) return

    const canvas = canvasRef.current
    const rect = canvas.getBoundingClientRect()
    const centerX = rect.width / 2
    const centerY = rect.height / 2

    // 找到目标节点
    const targetNode = nodesDataRef.current.find(n => n.id === focusNodeId)
    if (!targetNode || targetNode.x == null || targetNode.y == null) return

    // 计算新的 transform：保持当前缩放，但让节点居中
    const currentTransform = transformRef.current
    const newTransform = d3.zoomIdentity
      .translate(centerX - targetNode.x * currentTransform.k, centerY - targetNode.y * currentTransform.k)
      .scale(currentTransform.k)

    // 平滑过渡到新位置
    d3.select(canvas)
      .transition()
      .duration(500)
      .ease(d3.easeCubicOut)
      .call(zoomRef.current.transform, newTransform)
  }, [focusNodeId])

  if (stableNodes.length === 0) {
    return (
      <div className="w-full h-full bg-[#0a0a0a] flex items-center justify-center text-white/40">
        No nodes to display
      </div>
    )
  }

  return (
    <div className="w-full h-full bg-[#0a0a0a] relative">
      <canvas
        ref={canvasRef}
        className="w-full h-full"
        style={{ display: 'block' }}
      />

      <div className="absolute bottom-4 left-4 text-xs text-white/40 font-mono bg-black/60 px-2 py-1 rounded">
        {stableNodes.length} nodes | {stableEdges.length} edges | 2D
      </div>

      <div className="absolute top-4 left-4 text-xs font-mono bg-black/80 rounded p-2 space-y-1">
        <div className="text-white/50 mb-1.5 text-[10px] uppercase tracking-wide">Types</div>
        {['theorem', 'lemma', 'definition', 'proposition'].map((kind) => (
          <div key={kind} className="flex items-center gap-2">
            <div className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: KIND_COLORS[kind] }} />
            <span className="text-white/40 text-[10px]">{kind}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export default SigmaGraph
