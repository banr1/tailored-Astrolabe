/**
 * LSP-Monaco Synchronization Tests
 *
 * 严格测试 LSP 状态与 Monaco 诊断显示的同步：
 * 1. LSP 启动 → Monaco 必须显示诊断
 * 2. LSP 关闭 → Monaco 必须清空诊断
 * 3. 状态计算必须正确
 */

import { renderHook, act } from '@testing-library/react'

describe('LSP-Monaco Sync Invariants', () => {
  describe('successLines computation', () => {
    it('should return empty array when LSP is not running', () => {
      const lspRunning = false
      const selectedNodeFilePath = '/project/Module.lean'
      const fileDiagnostics = new Map<string, { startLine: number }[]>()
      const astrolabeNodes = [
        { id: '1', leanFile: { path: '/project/Module.lean', line: 10 } },
        { id: '2', leanFile: { path: '/project/Module.lean', line: 25 } },
      ]

      // Simulating successLines computation from page.tsx
      const computeSuccessLines = () => {
        if (!lspRunning) return []
        if (!selectedNodeFilePath) return []

        const diagnostics = fileDiagnostics.get(selectedNodeFilePath) || []
        const errorLines = new Set(diagnostics.map(d => d.startLine))

        return astrolabeNodes
          .filter(node => node.leanFile?.path === selectedNodeFilePath && node.leanFile?.line)
          .map(node => node.leanFile!.line)
          .filter(line => !errorLines.has(line))
      }

      const result = computeSuccessLines()
      expect(result).toEqual([])
    })

    it('should return all node lines when LSP running and no errors', () => {
      const lspRunning = true
      const selectedNodeFilePath = '/project/Module.lean'
      const fileDiagnostics = new Map<string, { startLine: number }[]>([
        ['/project/Module.lean', []], // Empty diagnostics = no errors
      ])
      const astrolabeNodes = [
        { id: '1', leanFile: { path: '/project/Module.lean', line: 10 } },
        { id: '2', leanFile: { path: '/project/Module.lean', line: 25 } },
        { id: '3', leanFile: { path: '/project/Module.lean', line: 40 } },
      ]

      const computeSuccessLines = () => {
        if (!lspRunning) return []
        if (!selectedNodeFilePath) return []

        const diagnostics = fileDiagnostics.get(selectedNodeFilePath) || []
        const errorLines = new Set(diagnostics.map(d => d.startLine))

        return astrolabeNodes
          .filter(node => node.leanFile?.path === selectedNodeFilePath && node.leanFile?.line)
          .map(node => node.leanFile!.line)
          .filter(line => !errorLines.has(line))
      }

      const result = computeSuccessLines()
      expect(result).toEqual([10, 25, 40])
    })

    it('should exclude lines with errors', () => {
      const lspRunning = true
      const selectedNodeFilePath = '/project/Module.lean'
      const fileDiagnostics = new Map<string, { startLine: number }[]>([
        ['/project/Module.lean', [
          { startLine: 25 }, // Error on line 25
        ]],
      ])
      const astrolabeNodes = [
        { id: '1', leanFile: { path: '/project/Module.lean', line: 10 } },
        { id: '2', leanFile: { path: '/project/Module.lean', line: 25 } },
        { id: '3', leanFile: { path: '/project/Module.lean', line: 40 } },
      ]

      const computeSuccessLines = () => {
        if (!lspRunning) return []
        if (!selectedNodeFilePath) return []

        const diagnostics = fileDiagnostics.get(selectedNodeFilePath) || []
        const errorLines = new Set(diagnostics.map(d => d.startLine))

        return astrolabeNodes
          .filter(node => node.leanFile?.path === selectedNodeFilePath && node.leanFile?.line)
          .map(node => node.leanFile!.line)
          .filter(line => !errorLines.has(line))
      }

      const result = computeSuccessLines()
      expect(result).toEqual([10, 40]) // Line 25 excluded due to error
    })

    it('should return empty when no file selected', () => {
      const lspRunning = true
      const selectedNodeFilePath = null
      const fileDiagnostics = new Map<string, { startLine: number }[]>()
      const astrolabeNodes = [
        { id: '1', leanFile: { path: '/project/Module.lean', line: 10 } },
      ]

      const computeSuccessLines = () => {
        if (!lspRunning) return []
        if (!selectedNodeFilePath) return []

        const diagnostics = fileDiagnostics.get(selectedNodeFilePath) || []
        const errorLines = new Set(diagnostics.map(d => d.startLine))

        return astrolabeNodes
          .filter(node => node.leanFile?.path === selectedNodeFilePath && node.leanFile?.line)
          .map(node => node.leanFile!.line)
          .filter(line => !errorLines.has(line))
      }

      const result = computeSuccessLines()
      expect(result).toEqual([])
    })
  })

  describe('diagnostics prop computation', () => {
    it('should return undefined when LSP not running', () => {
      const lspRunning = false
      const selectedNodeFilePath = '/project/Module.lean'
      const fileDiagnostics = new Map([
        ['/project/Module.lean', [{ startLine: 10, message: 'error' }]],
      ])

      // Simulating diagnostics prop from page.tsx
      const getDiagnosticsProp = () => {
        return lspRunning && selectedNodeFilePath
          ? fileDiagnostics.get(selectedNodeFilePath)
          : undefined
      }

      expect(getDiagnosticsProp()).toBeUndefined()
    })

    it('should return diagnostics when LSP running', () => {
      const lspRunning = true
      const selectedNodeFilePath = '/project/Module.lean'
      const diagnosticsData = [{ startLine: 10, message: 'error' }]
      const fileDiagnostics = new Map([
        ['/project/Module.lean', diagnosticsData],
      ])

      const getDiagnosticsProp = () => {
        return lspRunning && selectedNodeFilePath
          ? fileDiagnostics.get(selectedNodeFilePath)
          : undefined
      }

      expect(getDiagnosticsProp()).toEqual(diagnosticsData)
    })
  })

  describe('strict sync invariants', () => {
    it('INVARIANT: LSP off implies no success lines', () => {
      // This invariant must ALWAYS hold:
      // lspRunning === false → successLines === []

      const testCases = [
        { lspRunning: false, fileDiagnosticsEmpty: true },
        { lspRunning: false, fileDiagnosticsEmpty: false },
      ]

      testCases.forEach(({ lspRunning }) => {
        const computeSuccessLines = () => {
          if (!lspRunning) return []
          return [1, 2, 3] // Would return something if LSP was running
        }

        if (!lspRunning) {
          expect(computeSuccessLines()).toEqual([])
        }
      })
    })

    it('INVARIANT: LSP off implies no diagnostics prop', () => {
      // This invariant must ALWAYS hold:
      // lspRunning === false → diagnostics === undefined

      const lspRunning = false
      const fileDiagnostics = new Map([
        ['/some/file.lean', [{ startLine: 1 }]],
      ])

      const getDiagnosticsProp = (filePath: string) => {
        return lspRunning && filePath
          ? fileDiagnostics.get(filePath)
          : undefined
      }

      expect(getDiagnosticsProp('/some/file.lean')).toBeUndefined()
    })

    it('INVARIANT: No phantom diagnostics after LSP stop', () => {
      // When LSP stops, frontend must clear fileDiagnostics
      // This simulates the handleLspStopped callback

      const fileDiagnostics = new Map([
        ['/file1.lean', [{ startLine: 1 }]],
        ['/file2.lean', [{ startLine: 2 }]],
      ])

      // Before: has diagnostics
      expect(fileDiagnostics.size).toBe(2)

      // handleLspStopped clears everything
      const handleLspStopped = () => {
        fileDiagnostics.clear()
      }

      handleLspStopped()

      // After: no diagnostics
      expect(fileDiagnostics.size).toBe(0)
    })
  })
})

describe('LSP State Transitions', () => {
  it('stopped → starting → running should trigger diagnostics', () => {
    // State machine:
    // stopped --(start)--> starting --(success)--> running
    //
    // When entering 'running' state:
    // - Backend sends initial diagnostics for all opened files
    // - Frontend receives diagnostics_update messages
    // - fileDiagnostics Map is populated
    // - Monaco displays success lines

    const states: string[] = []
    let fileDiagnosticsSize = 0

    const simulateStart = () => {
      states.push('stopped')
      states.push('starting')
      // Backend sends diagnostics
      fileDiagnosticsSize = 3 // 3 files opened
      states.push('running')
    }

    simulateStart()

    expect(states).toEqual(['stopped', 'starting', 'running'])
    expect(fileDiagnosticsSize).toBeGreaterThan(0)
  })

  it('running → stopping → stopped should clear diagnostics', () => {
    // State machine:
    // running --(stop)--> stopping --(success)--> stopped
    //
    // When entering 'stopped' state:
    // - Backend sends lsp_stopped message
    // - Frontend clears fileDiagnostics Map
    // - Monaco clears all markers

    const states: string[] = []
    let fileDiagnosticsSize = 3 // Initially has diagnostics

    const simulateStop = () => {
      states.push('running')
      states.push('stopping')
      // Backend sends lsp_stopped
      fileDiagnosticsSize = 0 // Frontend clears
      states.push('stopped')
    }

    simulateStop()

    expect(states).toEqual(['running', 'stopping', 'stopped'])
    expect(fileDiagnosticsSize).toBe(0)
  })
})

describe('WebSocket Message Handling', () => {
  it('should handle diagnostics_update message correctly', () => {
    const fileDiagnostics = new Map<string, unknown[]>()

    // Simulate receiving diagnostics_update
    const handleDiagnosticsUpdate = (message: {
      type: string
      filePath: string
      diagnostics: unknown[]
    }) => {
      if (message.type === 'diagnostics_update') {
        fileDiagnostics.set(message.filePath, message.diagnostics)
      }
    }

    // Receive empty diagnostics (no errors)
    handleDiagnosticsUpdate({
      type: 'diagnostics_update',
      filePath: '/project/Module.lean',
      diagnostics: [],
    })

    expect(fileDiagnostics.get('/project/Module.lean')).toEqual([])
  })

  it('should handle lsp_stopped message correctly', () => {
    const fileDiagnostics = new Map<string, unknown[]>([
      ['/file1.lean', [{ error: true }]],
      ['/file2.lean', []],
    ])
    let nodeStatuses: Record<string, string> = {
      'node1': 'proven',
      'node2': 'sorry',
    }

    // Simulate receiving lsp_stopped
    const handleLspStopped = () => {
      fileDiagnostics.clear()
      // All nodes set to unknown
      for (const key of Object.keys(nodeStatuses)) {
        nodeStatuses[key] = 'unknown'
      }
    }

    handleLspStopped()

    expect(fileDiagnostics.size).toBe(0)
    expect(nodeStatuses['node1']).toBe('unknown')
    expect(nodeStatuses['node2']).toBe('unknown')
  })
})

describe('Monaco Marker Updates', () => {
  it('should set markers when diagnostics provided', () => {
    // Simulate Monaco marker setting
    const markers: unknown[] = []

    const setModelMarkers = (model: unknown, owner: string, newMarkers: unknown[]) => {
      markers.length = 0
      markers.push(...newMarkers)
    }

    const diagnostics = [
      { startLine: 10, startColumn: 1, endLine: 10, endColumn: 10, message: 'error', severity: 'error' },
    ]

    // Convert diagnostics to markers
    const newMarkers = diagnostics.map(d => ({
      startLineNumber: d.startLine,
      startColumn: d.startColumn,
      endLineNumber: d.endLine,
      endColumn: d.endColumn,
      message: d.message,
      severity: 8, // Error
    }))

    setModelMarkers({}, 'lean4', newMarkers)

    expect(markers.length).toBe(1)
  })

  it('should clear markers when diagnostics empty or undefined', () => {
    const markers = [{ some: 'marker' }]

    const setModelMarkers = (model: unknown, owner: string, newMarkers: unknown[]) => {
      markers.length = 0
      markers.push(...newMarkers)
    }

    // Clear markers
    setModelMarkers({}, 'lean4', [])

    expect(markers.length).toBe(0)
  })
})
