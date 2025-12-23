import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import { UpdateDialog } from '../UpdateDialog'

describe('UpdateDialog', () => {
  const mockUpdateInfo = {
    version: '0.1.4',
    currentVersion: '0.1.3',
    releaseNotes: 'New features and bug fixes',
    releaseDate: '2024-01-01',
  }

  const defaultProps = {
    isOpen: true,
    updateInfo: mockUpdateInfo,
    isInstalling: false,
    onInstall: vi.fn(),
    onDismiss: vi.fn(),
  }

  it('should not render when isOpen is false', () => {
    render(<UpdateDialog {...defaultProps} isOpen={false} />)

    expect(screen.queryByText(/update available/i)).not.toBeInTheDocument()
  })

  it('should render update dialog when isOpen is true', () => {
    render(<UpdateDialog {...defaultProps} />)

    expect(screen.getByText(/update available/i)).toBeInTheDocument()
  })

  it('should display version information', () => {
    render(<UpdateDialog {...defaultProps} />)

    expect(screen.getByText(/0\.1\.4/)).toBeInTheDocument()
    expect(screen.getByText(/0\.1\.3/)).toBeInTheDocument()
  })

  it('should display release notes', () => {
    render(<UpdateDialog {...defaultProps} />)

    expect(screen.getByText(/new features and bug fixes/i)).toBeInTheDocument()
  })

  it('should call onInstall when install button is clicked', () => {
    const onInstall = vi.fn()
    render(<UpdateDialog {...defaultProps} onInstall={onInstall} />)

    const installButton = screen.getByRole('button', { name: /install|update now/i })
    fireEvent.click(installButton)

    expect(onInstall).toHaveBeenCalledTimes(1)
  })

  it('should call onDismiss when dismiss button is clicked', () => {
    const onDismiss = vi.fn()
    render(<UpdateDialog {...defaultProps} onDismiss={onDismiss} />)

    // Use the specific aria-label we set for the Later button
    const dismissButton = screen.getByRole('button', { name: /skip update/i })
    fireEvent.click(dismissButton)

    expect(onDismiss).toHaveBeenCalledTimes(1)
  })

  it('should disable install button while installing', () => {
    render(<UpdateDialog {...defaultProps} isInstalling={true} />)

    // Use the specific aria-label we set for the downloading state
    const installButton = screen.getByRole('button', { name: /downloading update/i })
    expect(installButton).toBeDisabled()
  })

  it('should show loading state while installing', () => {
    render(<UpdateDialog {...defaultProps} isInstalling={true} />)

    expect(screen.getByText(/downloading|installing/i)).toBeInTheDocument()
  })

  it('should not render when updateInfo is null', () => {
    render(<UpdateDialog {...defaultProps} updateInfo={null} />)

    expect(screen.queryByText(/update available/i)).not.toBeInTheDocument()
  })

  it('should be accessible with proper ARIA attributes', () => {
    render(<UpdateDialog {...defaultProps} />)

    const dialog = screen.getByRole('dialog')
    expect(dialog).toBeInTheDocument()
    expect(dialog).toHaveAttribute('aria-modal', 'true')
  })

  it('should close when clicking outside the dialog (optional behavior)', () => {
    const onDismiss = vi.fn()
    render(<UpdateDialog {...defaultProps} onDismiss={onDismiss} />)

    // Click on the backdrop
    const backdrop = screen.getByTestId('update-dialog-backdrop')
    fireEvent.click(backdrop)

    expect(onDismiss).toHaveBeenCalledTimes(1)
  })
})
