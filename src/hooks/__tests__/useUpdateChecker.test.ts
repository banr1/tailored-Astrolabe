import { describe, it, expect, vi, beforeEach } from 'vitest'
import { renderHook, act, waitFor } from '@testing-library/react'
import { useUpdateChecker } from '../useUpdateChecker'

// Mock the Tauri updater module
const mockCheck = vi.fn()
const mockDownloadAndInstall = vi.fn()

vi.mock('@tauri-apps/plugin-updater', () => ({
  check: () => mockCheck(),
}))

vi.mock('@tauri-apps/api/app', () => ({
  getVersion: () => Promise.resolve('0.1.3'),
}))

describe('useUpdateChecker', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('should initialize with correct default state', () => {
    mockCheck.mockResolvedValue(null)

    const { result } = renderHook(() => useUpdateChecker())

    expect(result.current.isChecking).toBe(false)
    expect(result.current.updateAvailable).toBe(false)
    expect(result.current.updateInfo).toBe(null)
    expect(result.current.error).toBe(null)
  })

  it('should detect when update is available', async () => {
    const mockUpdate = {
      version: '0.1.4',
      currentVersion: '0.1.3',
      body: 'New features and bug fixes',
      date: '2024-01-01',
      downloadAndInstall: mockDownloadAndInstall,
    }
    mockCheck.mockResolvedValue(mockUpdate)

    const { result } = renderHook(() => useUpdateChecker())

    await act(async () => {
      await result.current.checkForUpdate()
    })

    await waitFor(() => {
      expect(result.current.updateAvailable).toBe(true)
      expect(result.current.updateInfo).toEqual({
        version: '0.1.4',
        currentVersion: '0.1.3',
        releaseNotes: 'New features and bug fixes',
        releaseDate: '2024-01-01',
      })
    })
  })

  it('should return no update when already on latest version', async () => {
    mockCheck.mockResolvedValue(null)

    const { result } = renderHook(() => useUpdateChecker())

    await act(async () => {
      await result.current.checkForUpdate()
    })

    await waitFor(() => {
      expect(result.current.updateAvailable).toBe(false)
      expect(result.current.updateInfo).toBe(null)
    })
  })

  it('should handle errors gracefully', async () => {
    mockCheck.mockRejectedValue(new Error('Network error'))

    const { result } = renderHook(() => useUpdateChecker())

    await act(async () => {
      await result.current.checkForUpdate()
    })

    await waitFor(() => {
      expect(result.current.error).toBe('Network error')
      expect(result.current.updateAvailable).toBe(false)
    })
  })

  it('should set isChecking to true while checking', async () => {
    let resolveCheck: (value: null) => void
    mockCheck.mockReturnValue(new Promise((resolve) => {
      resolveCheck = resolve
    }))

    const { result } = renderHook(() => useUpdateChecker())

    act(() => {
      result.current.checkForUpdate()
    })

    expect(result.current.isChecking).toBe(true)

    await act(async () => {
      resolveCheck!(null)
    })

    await waitFor(() => {
      expect(result.current.isChecking).toBe(false)
    })
  })

  it('should be able to install update', async () => {
    const mockUpdate = {
      version: '0.1.4',
      currentVersion: '0.1.3',
      body: 'New features',
      date: '2024-01-01',
      downloadAndInstall: mockDownloadAndInstall,
    }
    mockCheck.mockResolvedValue(mockUpdate)
    mockDownloadAndInstall.mockResolvedValue(undefined)

    const { result } = renderHook(() => useUpdateChecker())

    await act(async () => {
      await result.current.checkForUpdate()
    })

    await act(async () => {
      await result.current.installUpdate()
    })

    expect(mockDownloadAndInstall).toHaveBeenCalled()
  })

  it('should dismiss update notification', async () => {
    const mockUpdate = {
      version: '0.1.4',
      currentVersion: '0.1.3',
      body: 'New features',
      date: '2024-01-01',
      downloadAndInstall: mockDownloadAndInstall,
    }
    mockCheck.mockResolvedValue(mockUpdate)

    const { result } = renderHook(() => useUpdateChecker())

    await act(async () => {
      await result.current.checkForUpdate()
    })

    expect(result.current.updateAvailable).toBe(true)

    act(() => {
      result.current.dismissUpdate()
    })

    expect(result.current.updateAvailable).toBe(false)
  })

  it('should skip update check in non-Tauri environment', async () => {
    // Temporarily remove __TAURI_INTERNALS__
    const originalTauriInternals = (window as any).__TAURI_INTERNALS__
    delete (window as any).__TAURI_INTERNALS__

    const { result } = renderHook(() => useUpdateChecker())

    await act(async () => {
      await result.current.checkForUpdate()
    })

    expect(mockCheck).not.toHaveBeenCalled()
    expect(result.current.updateAvailable).toBe(false)

    // Restore
    ;(window as any).__TAURI_INTERNALS__ = originalTauriInternals
  })
})
