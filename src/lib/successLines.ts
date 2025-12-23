/**
 * Calculate node status lines for Monaco Editor glyph margin
 *
 * Returns line numbers and their status for displaying icons.
 */

import type { AstrolabeNode } from '@/types/graph'

export interface NodeStatusLine {
  line: number
  status: 'proven' | 'sorry' | 'error' | 'stated' | 'unknown'
}

/**
 * Calculate which lines should show status decorations and what status
 *
 * @param lspRunning - Whether LSP is currently running
 * @param currentFilePath - Path of the file being displayed
 * @param nodes - All nodes from the graph
 * @returns Array of line numbers with their status
 */
export function calculateNodeStatusLines(
  lspRunning: boolean,
  currentFilePath: string | undefined,
  nodes: AstrolabeNode[]
): NodeStatusLine[] {
  // LSP 关闭时不显示任何验证状态
  if (!lspRunning) return []
  if (!currentFilePath) return []

  // 获取当前文件中所有节点的行号和状态
  return nodes
    .filter(node =>
      node.leanFile?.path === currentFilePath &&
      node.leanFile?.line
    )
    .map(node => ({
      line: node.leanFile!.line,
      status: node.status,
    }))
}

/**
 * Calculate which lines should show success (green checkmark) decorations
 * @deprecated Use calculateNodeStatusLines instead
 */
export function calculateSuccessLines(
  lspRunning: boolean,
  currentFilePath: string | undefined,
  nodes: AstrolabeNode[]
): number[] {
  return calculateNodeStatusLines(lspRunning, currentFilePath, nodes)
    .filter(n => n.status === 'proven')
    .map(n => n.line)
}
