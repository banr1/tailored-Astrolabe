/**
 * Astrolabe UI Colors
 *
 * 仅包含 UI 相关的颜色常量（品牌色、中性色、语义色）
 * 图表相关的颜色（节点类型、状态、边）从 assets/themes 加载
 *
 * @see hooks/useAssets.ts - 图表颜色
 * @see public/assets/themes/default.json - 主题配置
 */

// ============================================
// UI 调色板
// ============================================

export const UIColors = {
  // Core Brand Colors - 核心品牌色
  core: {
    deepRed: "#7a0101",
    red: "#be1420",
    cream: "#fbf0d9",
    deepBlue: "#012f48",
    steelBlue: "#669aba",
  },

  // Neutral Colors - 中性色
  neutral: {
    black: "#000000",
    deepSpace: "#0a0a0f",   // 深空背景
    panel: "#111118",        // 面板背景
    border: "#1a1a22",       // 边框
    darkGray: "#2c3e50",     // 深灰
    midGray: "#636e72",      // 中灰
    lightGray: "#95a5a6",    // 浅灰
    silver: "#bdc3c7",       // 银灰
    cloud: "#ecf0f1",        // 云白
    cream: "#fbf0d9",        // 米白
  },

  // Semantic Colors - 语义色
  semantic: {
    error: "#e74c3c",
    warning: "#e67e22",
    success: "#2ecc71",
    info: "#3498db",
  },
};

// ============================================
// 背景色
// ============================================

export const BackgroundColors = {
  main: UIColors.neutral.deepSpace,
  panel: UIColors.neutral.panel,
  card: "#111118",
  dots: "#374151",
};

// ============================================
// 粒子背景专用颜色
// ============================================

export const ParticleColors = [
  UIColors.core.red,
  UIColors.core.steelBlue,
  UIColors.core.cream,
  "#ffffff",
  "#a8d4f0",
  "#ff9f43",
  "#ffcc80",
  "#7ec8e3",
];

// ============================================
// 向后兼容的别名（逐步废弃）
// ============================================

/** @deprecated 使用 UIColors 代替 */
export const AstrolabePalette = {
  core: UIColors.core,
  neutral: UIColors.neutral,
  semantic: UIColors.semantic,
  // 图表颜色已移至 assets，这里保留空对象以防旧代码报错
  // 使用 useAssets hook 获取图表颜色
  status: {} as Record<string, string>,
  nodeTypes: {} as Record<string, string>,
  edges: {} as Record<string, string>,
  extended: {
    red: ["#4a0000", "#7a0101", "#be1420", "#e74c3c", "#f5a89a"],
    blue: ["#001a2e", "#012f48", "#3498db", "#669aba", "#a8d4f0"],
    green: ["#0a3d2a", "#1e8449", "#27ae60", "#2ecc71", "#a9dfbf"],
    purple: ["#2c1a4a", "#6c3483", "#9b59b6", "#bb8fce", "#e8daef"],
    orange: ["#7e5109", "#d68910", "#e67e22", "#f1c40f", "#f9e79f"],
    cyan: ["#0a3d3d", "#148f77", "#1abc9c", "#76d7c4", "#d1f2eb"],
  },
};
