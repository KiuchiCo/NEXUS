import { useEffect, useState } from 'react'
import { useQueryClient } from '@tanstack/react-query'
import { auth } from './api'

type Ev = { channel: 'activity' | 'run'; type?: string; entity_type?: string; run_id?: number; conversation_id?: number; status?: string }

const ENTITY_KEYS: Record<string, string[]> = {
  memory: ['memories', 'memory'], task: ['tasks', 'task'], project: ['projects', 'project'], decision: ['decisions'],
  document: ['documents', 'document'], agent: ['agents'], agent_run: ['runs', 'agents'], approval: ['approvals'],
  workflow: ['workflows', 'workflow'], integration: ['integrations'],
}

/** One WebSocket for the whole app; pushes server events into the query cache. */
export function useRealtime(): boolean {
  const qc = useQueryClient()
  const [live, setLive] = useState(false)
  useEffect(() => {
    let ws: WebSocket | null = null, retry = 0, stopped = false, timer: number | undefined, dropped = false
    const connect = () => {
      if (!auth.token) return
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      ws = new WebSocket(`${proto}://${location.host}/api/ws`)
      // Token goes in the first message, not the URL: URLs end up in server access logs.
      ws.onopen = () => {
        ws?.send(JSON.stringify({ token: auth.token })); retry = 0; setLive(true)
        if (dropped) qc.invalidateQueries()  // catch up on changes made on other devices while this one was away
        dropped = false
      }
      ws.onclose = () => {
        setLive(false); dropped = true
        if (!stopped) timer = window.setTimeout(connect, Math.min(15000, 1000 * 2 ** retry++))
      }
      ws.onmessage = m => {
        const e: Ev = JSON.parse(m.data)
        const inv = (k: unknown[]) => qc.invalidateQueries({ queryKey: k })
        inv(['dashboard'])
        if (e.channel === 'activity') {
          inv(['activity']); inv(['notifications']); inv(['graph'])
          for (const k of ENTITY_KEYS[e.entity_type ?? ''] ?? []) inv([k])
          if (e.type?.startsWith('memory.')) inv(['memories'])
          if (e.type?.startsWith('document.') || e.type === 'integration.synced') inv(['documents'])
        } else {
          inv(['run', e.run_id]); inv(['runs'])
          if (e.conversation_id) inv(['conversation', e.conversation_id])
          if (e.status !== 'running') inv(['conversations'])
        }
      }
    }
    // Phones suspend sockets in the background; reconnect at once when the app comes back instead of waiting.
    const wake = () => {
      if (document.visibilityState === 'visible' && ws?.readyState !== WebSocket.OPEN && ws?.readyState !== WebSocket.CONNECTING) {
        clearTimeout(timer); retry = 0; connect()
      }
    }
    document.addEventListener('visibilitychange', wake)
    window.addEventListener('online', wake)
    connect()
    return () => { stopped = true; clearTimeout(timer); ws?.close(); document.removeEventListener('visibilitychange', wake); window.removeEventListener('online', wake) }
  }, [qc])
  return live
}
