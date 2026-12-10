import { describe, expect, it } from 'vitest'
import { prefixError } from './Projects'

describe('prefixError', () => {
  it('accepts plain names and the empty prefix', () => {
    for (const ok of ['SYNTH', 'AVEN.', 'Pocket Worlds', ''] ) expect(prefixError(ok)).toBeNull()
  })
  it('rejects what the server rejects', () => {
    for (const bad of ['A | B', 'x'.repeat(61), '[SYNTH]', 'SYNTH:', '---']) expect(prefixError(bad)).not.toBeNull()
  })
})
