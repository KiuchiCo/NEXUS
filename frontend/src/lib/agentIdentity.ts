import { Bot, CircuitBoard, Cpu, Diamond, Globe2, Radar, Shield, TriangleAlert, Workflow } from 'lucide-react'
import type { CSSProperties } from 'react'

export type RegistryAgent = {
  id: number
  slug: string
  name: string
  role: string
  status: string
  lifecycle_state?: string
}

export const agentIdentities = {
  orchestrator: { name: 'JARVIS', color: '#ffc56b', glow: '#f88422', Icon: Cpu, links: [['Intelligence', '/intelligence'], ['Agent HQ', '/agents']] },
  planning: { name: 'FRIDAY', color: '#7ddaff', glow: '#2c9fff', Icon: Globe2, links: [['Tasks', '/tasks'], ['Projects', '/projects']] },
  research: { name: 'EDITH', color: '#d8b1ff', glow: '#ac64f0', Icon: Radar, links: [['Evidence library', '/documents'], ['Search knowledge', '/search']] },
  coding: { name: 'KAREN', color: '#8cf4b3', glow: '#30cc73', Icon: CircuitBoard, links: [['Codebase graph', '/graph'], ['Projects', '/projects']] },
  execution: { name: 'DUM-E', color: '#8deaff', glow: '#21c3ee', Icon: Workflow, links: [['Automations', '/workflows'], ['Live Operations', '/operations']] },
  security: { name: 'SENTRY', color: '#86f0f8', glow: '#24bed7', Icon: Shield, links: [['Security settings', '/settings?tab=security'], ['Audit trail', '/activity']] },
  analyst: { name: 'VISION', color: '#f4d4a0', glow: '#ba8df7', Icon: Diamond, links: [['Decisions', '/decisions'], ['Projects', '/projects']] },
  data: { name: 'ULTRON', color: '#ff8f93', glow: '#ed3448', Icon: TriangleAlert, links: [['Decisions', '/decisions'], ['Review queue', '/intelligence']] },
}

const other = { name: '', color: '#d1c5fa', glow: '#9f7aea', Icon: Bot, links: [['Shared knowledge', '/memory']] }

export function identity(slug: string) {
  return agentIdentities[slug as keyof typeof agentIdentities] ?? other
}

export function hudAccent(slug: string) {
  const { color, glow } = identity(slug)
  return { '--hud-accent': color, '--hud-glow': glow } as CSSProperties
}

export function isRosterAgent(agent: { slug: string }) {
  return Object.hasOwn(agentIdentities, agent.slug)
}

export function availableAgent(agent: RegistryAgent) {
  return agent.status === 'active' && (!agent.lifecycle_state || agent.lifecycle_state === 'active')
}

export function voiceAssignment(slug: string) {
  if (slug === 'security' || slug === 'execution') return 'Voice assignment pending'
  return isRosterAgent({ slug }) ? 'Voice model assigned' : 'No voice assignment'
}


const normalize = (text: string) => text.toLowerCase().replace(/[^a-z0-9]/g, '')
export const isSynth = (agent: { name: string; slug: string }) =>
  normalize(agent.name) === 'synth' || normalize(agent.slug) === 'synth'

// Recognise complete navigation commands. Ordinary questions and quoted commands stay in chat.
export function summonTarget(input: string): string | undefined {
  const text = input.trim().replace(/^[\w.-]+,\s+(?=(?:please\s+)?(?:bring|call|open|summon|switch|return|take|i\b))/i, '')
    .replace(/^please\s+|\s+please[.!?]*$/gi, '').replace(/[.!?]+$/, '')
  if (/^(?:return(?: to (?:j\.?a\.?r\.?v\.?i\.?s\.?|command cent(?:re|er)))?|i['’]m done with [\w. -]+)$/i.test(text)) return 'JARVIS'
  const match = /^(bring up|call up|open|summon|switch(?: me| back)? to|take me back to|i (?:want|would like) to speak (?:with|to))\s+([\w. -]+)$/i.exec(text)
  const target = match?.[2].trim()
  if (match?.[1].toLowerCase() === 'open' && target?.includes(' ')) return undefined
  return target
}

export function resolveAgent(target: string, agents: RegistryAgent[]) {
  const key = normalize(target)
  if (!key) return undefined
  const matches = agents.filter(agent => {
    if (isSynth(agent)) return false
    if (agent.slug === 'orchestrator' && ['commandcentre', 'commandcenter'].includes(key)) return true
    return [agent.name, identity(agent.slug).name, agent.slug].some(name => normalize(name) === key)
  })
  return matches.length === 1 ? matches[0] : undefined
}
