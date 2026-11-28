import { describe, expect, it } from 'vitest'
import { ago, hrefFor, md } from './format'

describe('md', () => {
  it('escapes HTML before formatting (no injection from model output)', () => {
    const out = md('<img src=x onerror=alert(1)> **bold**')
    expect(out).not.toContain('<img')
    expect(out).toContain('&lt;img')
    expect(out).toContain('<strong>bold</strong>')
  })
  it('turns [type#id] citations into in-app links', () => {
    expect(md('see [memory#12]')).toContain('href="/memory?open=12"')
    expect(md('see [decision#3]')).toContain('href="/decisions?open=3"')
  })
  it('renders lists and code blocks', () => {
    const out = md('- a\n- b\n\n```py\nx = 1\n```')
    expect(out).toContain('<ul><li>a</li><li>b</li></ul>')
    expect(out).toContain('<pre><code>x = 1')
  })
})

describe('helpers', () => {
  it('hrefFor maps record types to routes', () => {
    expect(hrefFor('project', 4)).toBe('/projects/4')
    expect(hrefFor('agent', 2)).toBe('/agents/2')
    expect(hrefFor('topic', 1)).toBeNull()
    expect(hrefFor('memory', null)).toBeNull()
  })
  it('ago formats relative times', () => {
    expect(ago(new Date().toISOString())).toBe('just now')
    expect(ago(new Date(Date.now() - 5 * 60000).toISOString())).toBe('5m ago')
    expect(ago(null)).toBe('—')
  })
})
