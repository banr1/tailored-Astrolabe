/**
 * 交互层视觉样式
 *
 * 用于选中、高亮、聚焦等交互状态的视觉表现
 * 与渲染层（themes）分离，保持交互体验一致
 */

export const INTERACTION_STYLES = {
  '2d': {
    node: {
      selected: {
        strokeColor: '#ffffff',
        glowRadius: 4,
        glowColor: 'rgba(255, 255, 255, 0.2)',
        scale: 1.3,
      },
      hovered: {
        scale: 1.1,
      },
      dimmed: {
        opacity: 0.3,
      },
    },
    edge: {
      selected: {
        color: '#ffffff',
        width: 3,
      },
      input: {
        color: '#00d4ff',  // 蓝色 - 指向当前节点的边
        width: 2,
      },
      output: {
        color: '#ff6b35',  // 橙色 - 从当前节点出发的边
        width: 2,
      },
      normal: {
        color: 'rgba(255, 255, 255, 0.15)',
        width: 1,
      },
      dimmed: {
        opacity: 0.1,
      },
    },
    camera: {
      focusDuration: 500,
      focusEase: 'cubicOut',
    },
  },
  '3d': {
    node: {
      selected: {
        emissive: '#ffffff',
        emissiveIntensity: 0.5,
        scale: 1.2,
      },
      hovered: {
        emissiveIntensity: 0.3,
      },
      dimmed: {
        opacity: 0.3,
      },
    },
    edge: {
      selected: {
        color: '#ffffff',
        width: 4,
        glow: true,
      },
      input: {
        color: '#00d4ff',  // 蓝色 - 指向当前节点的边
        width: 3,
      },
      output: {
        color: '#ff6b35',  // 橙色 - 从当前节点出发的边
        width: 3,
      },
      normal: {
        opacity: 0.6,
      },
      dimmed: {
        opacity: 0.1,
      },
    },
    camera: {
      focusDistance: 50,
      focusDuration: 500,
    },
  },
} as const

export type ViewMode = '2d' | '3d'
export type InteractionStyles = typeof INTERACTION_STYLES
