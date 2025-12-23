'use client'

import { ArrowDownTrayIcon, XMarkIcon } from '@heroicons/react/24/outline'
import type { UpdateInfo } from '@/hooks/useUpdateChecker'

interface UpdateDialogProps {
  isOpen: boolean
  updateInfo: UpdateInfo | null
  isInstalling: boolean
  onInstall: () => void
  onDismiss: () => void
}

export function UpdateDialog({
  isOpen,
  updateInfo,
  isInstalling,
  onInstall,
  onDismiss,
}: UpdateDialogProps) {
  // Don't render if not open or no update info
  if (!isOpen || !updateInfo) {
    return null
  }

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/60 backdrop-blur-sm"
      data-testid="update-dialog-backdrop"
      onClick={onDismiss}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-labelledby="update-dialog-title"
        className="relative bg-gray-900 border border-white/10 rounded-xl shadow-2xl max-w-md w-full mx-4 overflow-hidden"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-white/10 bg-gradient-to-r from-cyan-500/10 to-purple-500/10">
          <div className="flex items-center justify-between">
            <h2
              id="update-dialog-title"
              className="text-lg font-semibold text-white flex items-center gap-2"
            >
              <ArrowDownTrayIcon className="w-5 h-5 text-cyan-400" />
              Update Available
            </h2>
            <button
              onClick={onDismiss}
              className="p-1 text-white/50 hover:text-white transition-colors rounded"
              aria-label="Dismiss"
            >
              <XMarkIcon className="w-5 h-5" />
            </button>
          </div>
        </div>

        {/* Content */}
        <div className="px-6 py-5 space-y-4">
          {/* Version info */}
          <div className="flex items-center justify-between text-sm">
            <div className="text-white/60">
              Current: <span className="text-white font-mono">{updateInfo.currentVersion}</span>
            </div>
            <div className="text-cyan-400 font-medium">
              <span className="text-white/40 mr-2">→</span>
              <span className="font-mono">{updateInfo.version}</span>
            </div>
          </div>

          {/* Release notes */}
          {updateInfo.releaseNotes && (
            <div className="bg-white/5 rounded-lg p-4 max-h-40 overflow-y-auto">
              <div className="text-xs text-white/40 mb-2">Release Notes</div>
              <p className="text-sm text-white/80 whitespace-pre-wrap">
                {updateInfo.releaseNotes}
              </p>
            </div>
          )}

          {/* Release date */}
          {updateInfo.releaseDate && (
            <div className="text-xs text-white/40">
              Released: {new Date(updateInfo.releaseDate).toLocaleDateString()}
            </div>
          )}
        </div>

        {/* Actions */}
        <div className="px-6 py-4 bg-white/5 flex gap-3 justify-end">
          <button
            onClick={onDismiss}
            disabled={isInstalling}
            className="px-4 py-2 text-sm text-white/60 hover:text-white hover:bg-white/10 rounded-lg transition-colors disabled:opacity-50"
            aria-label="Skip update"
          >
            Later
          </button>
          <button
            onClick={onInstall}
            disabled={isInstalling}
            className="px-4 py-2 text-sm bg-cyan-500 hover:bg-cyan-400 text-white font-medium rounded-lg transition-colors disabled:opacity-50 disabled:cursor-not-allowed flex items-center gap-2"
            aria-label={isInstalling ? 'Downloading update' : 'Update now'}
          >
            {isInstalling ? (
              <>
                <svg
                  className="animate-spin h-4 w-4"
                  xmlns="http://www.w3.org/2000/svg"
                  fill="none"
                  viewBox="0 0 24 24"
                >
                  <circle
                    className="opacity-25"
                    cx="12"
                    cy="12"
                    r="10"
                    stroke="currentColor"
                    strokeWidth="4"
                  />
                  <path
                    className="opacity-75"
                    fill="currentColor"
                    d="M4 12a8 8 0 018-8V0C5.373 0 0 5.373 0 12h4zm2 5.291A7.962 7.962 0 014 12H0c0 3.042 1.135 5.824 3 7.938l3-2.647z"
                  />
                </svg>
                Downloading...
              </>
            ) : (
              <>
                <ArrowDownTrayIcon className="w-4 h-4" />
                Update Now
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  )
}
