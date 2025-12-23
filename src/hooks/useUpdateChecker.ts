'use client'

import { useState, useCallback, useRef } from 'react'
import { check, type Update } from '@tauri-apps/plugin-updater'

export interface UpdateInfo {
  version: string
  currentVersion: string
  releaseNotes: string
  releaseDate: string
}

interface UseUpdateCheckerReturn {
  isChecking: boolean
  updateAvailable: boolean
  updateInfo: UpdateInfo | null
  error: string | null
  checkForUpdate: () => Promise<void>
  installUpdate: () => Promise<void>
  dismissUpdate: () => void
}

// Check if running in Tauri environment
function isTauri(): boolean {
  return typeof window !== 'undefined' && !!(window as any).__TAURI_INTERNALS__
}

export function useUpdateChecker(): UseUpdateCheckerReturn {
  const [isChecking, setIsChecking] = useState(false)
  const [updateAvailable, setUpdateAvailable] = useState(false)
  const [updateInfo, setUpdateInfo] = useState<UpdateInfo | null>(null)
  const [error, setError] = useState<string | null>(null)

  // Store the update object for later installation
  const updateRef = useRef<Update | null>(null)

  const checkForUpdate = useCallback(async () => {
    // Skip if not in Tauri environment
    if (!isTauri()) {
      console.log('[UpdateChecker] Not in Tauri environment, skipping update check')
      return
    }

    console.log('[UpdateChecker] Starting update check...')
    setIsChecking(true)
    setError(null)

    try {
      const update = await check()
      console.log('[UpdateChecker] Check result:', update)

      if (update) {
        console.log('[UpdateChecker] Update available:', update.version)
        updateRef.current = update
        setUpdateAvailable(true)
        setUpdateInfo({
          version: update.version,
          currentVersion: update.currentVersion,
          releaseNotes: update.body || '',
          releaseDate: update.date || '',
        })
      } else {
        console.log('[UpdateChecker] No update available')
        setUpdateAvailable(false)
        setUpdateInfo(null)
      }
    } catch (err) {
      console.error('[UpdateChecker] Error checking for updates:', err)
      setError(err instanceof Error ? err.message : 'Failed to check for updates')
      setUpdateAvailable(false)
    } finally {
      setIsChecking(false)
    }
  }, [])

  const installUpdate = useCallback(async () => {
    if (!updateRef.current) {
      return
    }

    try {
      await updateRef.current.downloadAndInstall()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to install update')
    }
  }, [])

  const dismissUpdate = useCallback(() => {
    setUpdateAvailable(false)
    setUpdateInfo(null)
    updateRef.current = null
  }, [])

  return {
    isChecking,
    updateAvailable,
    updateInfo,
    error,
    checkForUpdate,
    installUpdate,
    dismissUpdate,
  }
}
