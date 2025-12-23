import { describe, it, expect } from 'vitest'
import { calculateNodeStatusLines, calculateSuccessLines } from '../successLines'
import type { AstrolabeNode } from '@/types/graph'

// Helper to create a minimal AstrolabeNode for testing
function createNode(overrides: Partial<AstrolabeNode> & { id: string }): AstrolabeNode {
  return {
    id: overrides.id,
    name: overrides.name || overrides.id,
    kind: overrides.kind || 'theorem',
    status: overrides.status || 'unknown',
    leanFile: overrides.leanFile,
    defaultColor: '#fff',
    defaultSize: 1,
    defaultShape: 'sphere',
    pinned: false,
    visible: true,
    ...overrides,
  }
}

describe('calculateNodeStatusLines', () => {
  const testFilePath = '/project/Test.lean'

  describe('when LSP is not running', () => {
    it('should return empty array', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'proven',
          leanFile: { path: testFilePath, line: 10 },
        }),
      ]

      const result = calculateNodeStatusLines(false, testFilePath, nodes)
      expect(result).toEqual([])
    })
  })

  describe('when LSP is running', () => {
    it('should return line numbers with status for all nodes', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'proven',
          leanFile: { path: testFilePath, line: 10 },
        }),
        createNode({
          id: 'Test.theorem2',
          status: 'sorry',
          leanFile: { path: testFilePath, line: 20 },
        }),
      ]

      const result = calculateNodeStatusLines(true, testFilePath, nodes)
      expect(result).toEqual([
        { line: 10, status: 'proven' },
        { line: 20, status: 'sorry' },
      ])
    })

    it('should include sorry nodes with sorry status', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'sorry',
          leanFile: { path: testFilePath, line: 10 },
        }),
      ]

      const result = calculateNodeStatusLines(true, testFilePath, nodes)
      expect(result).toEqual([{ line: 10, status: 'sorry' }])
    })

    it('should only return nodes from the current file', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'proven',
          leanFile: { path: testFilePath, line: 10 },
        }),
        createNode({
          id: 'Other.theorem2',
          status: 'proven',
          leanFile: { path: '/project/Other.lean', line: 20 },
        }),
      ]

      const result = calculateNodeStatusLines(true, testFilePath, nodes)
      expect(result).toEqual([{ line: 10, status: 'proven' }])
    })

    it('should return empty array when currentFilePath is undefined', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'proven',
          leanFile: { path: testFilePath, line: 10 },
        }),
      ]

      const result = calculateNodeStatusLines(true, undefined, nodes)
      expect(result).toEqual([])
    })

    it('should skip nodes without leanFile', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'proven',
          // no leanFile
        }),
      ]

      const result = calculateNodeStatusLines(true, testFilePath, nodes)
      expect(result).toEqual([])
    })

    it('should skip nodes without line number', () => {
      const nodes = [
        createNode({
          id: 'Test.theorem1',
          status: 'proven',
          leanFile: { path: testFilePath, line: 0 }, // line 0 is falsy
        }),
      ]

      const result = calculateNodeStatusLines(true, testFilePath, nodes)
      expect(result).toEqual([])
    })
  })
})

describe('calculateSuccessLines (legacy)', () => {
  const testFilePath = '/project/Test.lean'

  it('should only return line numbers for proven nodes', () => {
    const nodes = [
      createNode({
        id: 'Test.theorem1',
        status: 'proven',
        leanFile: { path: testFilePath, line: 10 },
      }),
      createNode({
        id: 'Test.theorem2',
        status: 'sorry',
        leanFile: { path: testFilePath, line: 20 },
      }),
    ]

    const result = calculateSuccessLines(true, testFilePath, nodes)
    expect(result).toEqual([10])
  })
})
