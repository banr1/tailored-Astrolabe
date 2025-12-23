export type ViewType = '3d' | '2d'

// 3D 节点组件 Props
export interface NodeShape3DProps {
  size: number
  color: string
  isSelected?: boolean  // 选中时自发光
}

// 2D 节点配置（Sigma.js）
export interface NodeShape2DConfig {
  type: string
  size: number
  color: string
}

// 3D 边组件 Props
export interface EdgeStyle3DProps {
  start: [number, number, number]
  end: [number, number, number]
  color: string
  width: number
  // 可选：用于动态位置更新
  positionsRef?: React.MutableRefObject<Map<string, [number, number, number]>>
  source?: string
  target?: string
}

// 2D 边配置（Sigma.js）
export interface EdgeStyle2DConfig {
  type: string
  color: string
  size: number
}

// 节点特效 Props
export interface NodeEffectProps {
  size: number      // 节点大小
  color: string     // 主色调
}

// 边特效 Props
export interface EdgeEffectProps {
  start: [number, number, number]   // 起点坐标
  end: [number, number, number]     // 终点坐标
  color: string                     // 颜色
  width: number                     // 线宽
}

// 特效元数据（用于 UI 显示）
export interface EffectMeta {
  id: string
  name: string
  icon: string      // emoji or icon name
  description: string
}
