import { useMutation } from '@tanstack/react-query'
import { useLocation, useNavigate } from 'react-router-dom'
import { availableAgent, resolveAgent, summonTarget, type RegistryAgent } from './agentIdentity'
import { api } from './api'

export function useSummoning(currentSlug = 'orchestrator') {
  const navigate = useNavigate()
  const { pathname } = useLocation()
  const summon = useMutation({
    mutationFn: async (target: string) => {
      const match = resolveAgent(target, await api.get<RegistryAgent[]>('/agents'))
      if (!match) throw new Error(`No unique agent matches “${target}”. Check the names in Agent HQ.`)
      if (!availableAgent(match)) throw new Error(`${match.name} is unavailable for handover. Check its status in Agent HQ.`)
      if (match.slug === currentSlug && (currentSlug !== 'orchestrator' || pathname === '/')) throw new Error(`You’re already with ${match.name}.`)
      return match
    },
    onSuccess: match => {
      const central = match.slug === 'orchestrator'
      navigate(central ? '/' : `/agents/${match.id}`, {
        state: { handover: central ? 'Returned to the J.A.R.V.I.S. Command Centre.' : `Switched to ${match.name}. Open a conversation or assign a task below.` },
      })
    },
  })

  return {
    busy: summon.isPending,
    error: summon.error?.message,
    reset: summon.reset,
    switchTo: summon.mutate,
    handle(text: string) {
      const target = summonTarget(text)
      if (!target) return false
      summon.mutate(target)
      return true
    },
  }
}
