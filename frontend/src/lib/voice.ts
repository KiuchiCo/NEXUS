import { useSyncExternalStore } from 'react'
import { auth } from './api'

type VoiceState = { speaking: boolean; level: number; agentSlug: string }
let state: VoiceState = { speaking: false, level: 0, agentSlug: 'orchestrator' }
const listeners = new Set<() => void>()
let audio: HTMLAudioElement | undefined
let audioUrl: string | undefined
let audioContext: AudioContext | undefined
let frame = 0
let lastLevelUpdate = 0
const publish = (next: VoiceState) => { state = next; listeners.forEach(listener => listener()) }
const subscribe = (listener: () => void) => { listeners.add(listener); return () => listeners.delete(listener) }

export function useVoiceState() {
  return useSyncExternalStore(subscribe, () => state, () => state)
}

export function stopSpeech() {
  cancelAnimationFrame(frame)
  if (audio) { audio.pause(); audio.src = ''; audio = undefined }
  if (audioUrl) { URL.revokeObjectURL(audioUrl); audioUrl = undefined }
  publish({ ...state, speaking: false, level: 0 })
}

export async function speak(text: string, agentSlug: string) {
  stopSpeech()
  const response = await fetch('/api/voice/synthesize', {
    method: 'POST',
    headers: { Authorization: `Bearer ${auth.token}`, 'Content-Type': 'application/json' },
    body: JSON.stringify({ text, agent_slug: agentSlug }),
  })
  if (!response.ok) {
    let message = 'Speech could not be generated.'
    try { message = (await response.json()).detail ?? message } catch { /* use the generic message */ }
    throw new Error(message)
  }
  const blob = await response.blob()
  if (!blob.size) throw new Error('Fish Audio returned an empty recording.')
  const url = URL.createObjectURL(blob)
  audioUrl = url
  const player = new Audio(url)
  audio = player
  try {
    audioContext ??= new AudioContext()
    const source = audioContext.createMediaElementSource(player)
    const analyser = audioContext.createAnalyser()
    analyser.fftSize = 256
    source.connect(analyser)
    analyser.connect(audioContext.destination)
    await audioContext.resume()
    const samples = new Uint8Array(analyser.fftSize)
    const update = () => {
      if (audio !== player) return
      analyser.getByteTimeDomainData(samples)
      let sum = 0
      for (const sample of samples) { const n = (sample - 128) / 128; sum += n * n }
      const now = performance.now()
      if (now - lastLevelUpdate >= 80) {
        lastLevelUpdate = now
        publish({ speaking: true, level: Math.min(1, Math.sqrt(sum / samples.length) * 3.2), agentSlug })
      }
      frame = requestAnimationFrame(update)
    }
    player.onplay = () => { publish({ speaking: true, level: 0, agentSlug }); frame = requestAnimationFrame(update) }
    player.onended = () => { if (audio === player) stopSpeech() }
    player.onerror = () => { if (audio === player) stopSpeech() }
    await player.play()
  } catch (error) {
    if (audio === player) stopSpeech()
    throw error
  }
}
