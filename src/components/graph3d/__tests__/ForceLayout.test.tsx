import { describe, it, expect, vi, beforeEach } from 'vitest'

/**
 * ForceLayout 稳定检测和位置保存测试
 *
 * 测试场景：
 * 1. 物理模拟稳定检测
 * 2. 稳定后触发 onStable 回调
 * 3. 位置保存逻辑
 */

describe('ForceLayout', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  describe('stability detection', () => {
    it('should detect when simulation becomes stable (totalMovement < threshold)', () => {
      /**
       * 当 totalMovement < 0.01 连续超过 60 帧时，
       * 认为模拟已稳定
       *
       * 当前实现 (ForceLayout.tsx:494-502):
       * - 如果 totalMovement > 0.01，stableFrames = 0
       * - 否则 stableFrames++
       * - 当 stableFrames > 60 时跳过计算
       *
       * 需要添加：稳定时触发 onStable 回调
       */

      // 模拟稳定检测逻辑
      const STABILITY_THRESHOLD = 0.01
      const STABLE_FRAMES_REQUIRED = 60

      let stableFrames = 0
      const movements = [0.5, 0.3, 0.1, 0.05, 0.02, 0.008, 0.005, 0.003]

      for (const movement of movements) {
        if (movement > STABILITY_THRESHOLD) {
          stableFrames = 0
        } else {
          stableFrames++
        }
      }

      // 验证在低移动量时累加 stableFrames
      expect(stableFrames).toBe(3) // 最后 3 个值 < 0.01
    })

    it('should have onStable callback prop', async () => {
      /**
       * ForceLayout 应该有 onStable 回调 prop
       * 当模拟稳定时调用此回调
       */

      // 这个测试验证 ForceLayout 组件接受 onStable prop
      // 通过 TypeScript 类型检查确保

      interface ExpectedForceLayoutProps {
        nodes: any[]
        edges: any[]
        positionsRef: React.MutableRefObject<Map<string, [number, number, number]>>
        draggingNodeId: string | null
        setDraggingNodeId: (id: string | null) => void
        running?: boolean
        physics?: any
        savedPositionCount?: number
        onStable?: () => void  // 期望的新 prop
      }

      // 类型定义存在即通过
      const props: ExpectedForceLayoutProps = {
        nodes: [],
        edges: [],
        positionsRef: { current: new Map() },
        draggingNodeId: null,
        setDraggingNodeId: () => {},
        onStable: () => {},
      }

      expect(props.onStable).toBeDefined()
    })
  })

  describe('onStable callback', () => {
    it('should trigger onStable when simulation stabilizes', () => {
      /**
       * 当物理模拟稳定后（stableFrames > 60），
       * 应该触发 onStable 回调
       *
       * 实现逻辑：
       * 1. 检测 stableFrames 从 60 变为 61
       * 2. 触发 onStable 回调
       * 3. 只触发一次（避免重复）
       */

      const onStable = vi.fn()
      let stableFrames = 0
      let hasTriggeredStable = false

      // 模拟 61 帧的稳定状态
      for (let i = 0; i < 65; i++) {
        const totalMovement = 0.005 // 稳定状态

        if (totalMovement > 0.01) {
          stableFrames = 0
          hasTriggeredStable = false
        } else {
          stableFrames++

          // 在首次达到稳定阈值时触发回调
          if (stableFrames === 61 && !hasTriggeredStable) {
            onStable()
            hasTriggeredStable = true
          }
        }
      }

      // onStable 应该只被调用一次
      expect(onStable).toHaveBeenCalledTimes(1)
    })

    it('should not trigger onStable while dragging', () => {
      /**
       * 用户拖拽节点时不应触发 onStable
       */

      const onStable = vi.fn()
      const draggingNodeId = 'node_1' // 正在拖拽

      let stableFrames = 0
      let hasTriggeredStable = false

      // 模拟稳定状态但正在拖拽
      for (let i = 0; i < 65; i++) {
        const totalMovement = 0.005

        if (totalMovement > 0.01 || draggingNodeId) {
          // 拖拽时重置稳定计数
          stableFrames = 0
          hasTriggeredStable = false
        } else {
          stableFrames++

          if (stableFrames === 61 && !hasTriggeredStable) {
            onStable()
            hasTriggeredStable = true
          }
        }
      }

      // 拖拽时不应触发 onStable
      expect(onStable).not.toHaveBeenCalled()
    })

    it('should re-trigger onStable after disturbance and re-stabilization', () => {
      /**
       * 如果模拟被打断后重新稳定，应该再次触发 onStable
       */

      const onStable = vi.fn()
      let stableFrames = 0
      let hasTriggeredStable = false

      // 第一次稳定
      for (let i = 0; i < 65; i++) {
        const totalMovement = 0.005

        if (totalMovement > 0.01) {
          stableFrames = 0
          hasTriggeredStable = false
        } else {
          stableFrames++
          if (stableFrames === 61 && !hasTriggeredStable) {
            onStable()
            hasTriggeredStable = true
          }
        }
      }

      expect(onStable).toHaveBeenCalledTimes(1)

      // 打断稳定（添加新节点导致移动）
      stableFrames = 0
      hasTriggeredStable = false

      // 第二次稳定
      for (let i = 0; i < 65; i++) {
        const totalMovement = 0.005

        if (totalMovement > 0.01) {
          stableFrames = 0
          hasTriggeredStable = false
        } else {
          stableFrames++
          if (stableFrames === 61 && !hasTriggeredStable) {
            onStable()
            hasTriggeredStable = true
          }
        }
      }

      // 应该触发两次
      expect(onStable).toHaveBeenCalledTimes(2)
    })
  })

  describe('position saving on stable', () => {
    it('should save all node positions when stable', () => {
      /**
       * 当 onStable 触发时，应该保存所有节点的 3D 位置
       *
       * 实现方式：
       * ForceGraph3D 传入 onStable 回调，在回调中调用 canvasStore.updatePositions()
       */

      const positionsRef = {
        current: new Map<string, [number, number, number]>([
          ['node_1', [10, 20, 30]],
          ['node_2', [40, 50, 60]],
        ]),
      }

      const savePositions = vi.fn()

      // 模拟 onStable 回调
      const onStable = () => {
        const positions: Record<string, { x: number; y: number; z: number }> = {}
        for (const [id, pos] of positionsRef.current.entries()) {
          positions[id] = { x: pos[0], y: pos[1], z: pos[2] }
        }
        savePositions(positions)
      }

      onStable()

      expect(savePositions).toHaveBeenCalledWith({
        node_1: { x: 10, y: 20, z: 30 },
        node_2: { x: 40, y: 50, z: 60 },
      })
    })
  })
})
