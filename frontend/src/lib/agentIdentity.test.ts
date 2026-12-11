import { describe, expect, it } from 'vitest'
import { availableAgent, resolveAgent, summonTarget } from './agentIdentity'

const roster = [
  { id: 1, slug: 'orchestrator', name: 'J.A.R.V.I.S.', role: 'Chief Intelligence Officer', status: 'active' },
  { id: 2, slug: 'research', name: 'E.D.I.T.H.', role: 'Intelligence Director', status: 'active' },
  { id: 3, slug: 'execution', name: 'D.U.M-E.', role: 'Automation Director', status: 'paused' },
  { id: 4, slug: 'synth', name: 'S.Y.N.T.H.', role: '', status: 'active' },
]

describe('agent summoning', () => {
  it.each([
    ['J.A.R.V.I.S., bring up EDITH.', 2],
    ['I want to speak with E.D.I.T.H.', 2],
    ['Switch me to D.U.M.-E.', 3],
    ['Take me back to JARVIS.', 1],
    ['JARVIS, return.', 1],
  ])('resolves %s through the registry', (command, id) => {
    expect(resolveAgent(summonTarget(command)!, roster)?.id).toBe(id)
  })

  it.each(['Open the latest project plan.', 'Can you open EDITH?', 'Summarise the phrase “bring up EDITH”.'])(
    'leaves ordinary requests in chat (%s)',
    command => expect(summonTarget(command)).toBeUndefined(),
  )

  it('refuses unavailable, excluded and ambiguous identities', () => {
    expect(availableAgent(roster[2])).toBe(false)
    expect(availableAgent({ ...roster[1], lifecycle_state: 'suspended' })).toBe(false)
    expect(resolveAgent('SYNTH', roster)).toBeUndefined()
    expect(resolveAgent('EDITH', [...roster, { ...roster[1], slug: 'custom', id: 5 }])).toBeUndefined()
  })
})
