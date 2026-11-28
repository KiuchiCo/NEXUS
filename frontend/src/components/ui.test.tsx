import { describe, expect, it, vi } from 'vitest'
import { fireEvent, render, screen } from '@testing-library/react'
import { Badge, Button, Confirm, Input, Select, StatusBadge, Toggle } from './ui'

describe('ui', () => {
  it('Button shows loading state and is disabled while loading', () => {
    render(<Button loading>Save</Button>)
    expect(screen.getByRole('button', { name: 'Save' })).toBeDisabled()
  })
  it('form controls are full width unless given a width class', () => {
    const { container } = render(<><Input aria-label="a" /><Select aria-label="b" className="w-40"><option>x</option></Select></>)
    expect(container.querySelector('input')!.className).toContain('w-full')
    expect(container.querySelector('select')!.className).not.toContain('w-full')
  })
  it('StatusBadge uses friendly labels', () => {
    render(<StatusBadge status="waiting_approval" />)
    expect(screen.getByText('needs approval')).toBeInTheDocument()
  })
  it('Toggle reports changes via switch role', () => {
    const on = vi.fn()
    render(<Toggle checked={false} onChange={on} label="Retain" />)
    fireEvent.click(screen.getByRole('switch'))
    expect(on).toHaveBeenCalledWith(true)
  })
  it('Confirm calls onConfirm', () => {
    const ok = vi.fn()
    render(<Confirm open onClose={() => {}} onConfirm={ok} title="Delete?">Sure?</Confirm>)
    fireEvent.click(screen.getByRole('button', { name: 'Delete' }))
    expect(ok).toHaveBeenCalled()
    render(<Badge tone="violet">x</Badge>)
  })
})
