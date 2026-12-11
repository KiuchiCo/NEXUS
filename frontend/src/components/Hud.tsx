import { useEffect, useRef } from 'react'
import { AudioLines, ChevronRight } from 'lucide-react'
import { Link, useLocation } from 'react-router-dom'
import type { CSSProperties } from 'react'
import { Button } from './ui'
import { identity, voiceAssignment } from '../lib/agentIdentity'
import './hud.css'
import { stopSpeech, useVoiceState } from '../lib/voice'

const SIZE = 480
const CENTRE = 240
const CORE_Y = 203
const TAU = 2 * Math.PI

// Static orbital geometry. All displayed operational state lives in the surrounding panels.
function drawCore(canvas: HTMLCanvasElement, color: string, glow: string, slug: string) {
  const ctx = canvas.getContext('2d')
  if (!ctx) return
  const scale = Math.min(window.devicePixelRatio || 1, 2)
  canvas.width = canvas.height = SIZE * scale
  ctx.scale(scale, scale)
  const halo = ctx.createRadialGradient(CENTRE, CORE_Y, 22, CENTRE, CORE_Y, 222)
  halo.addColorStop(0, `${glow}44`)
  halo.addColorStop(0.48, `${glow}16`)
  halo.addColorStop(1, `${glow}00`)
  ctx.fillStyle = halo
  ctx.fillRect(0, 0, SIZE, SIZE)
  const arc = (radius: number, start = 0, end = TAU, opacity = .25, width = 1, ink = color) => {
    ctx.beginPath()
    ctx.arc(CENTRE, CORE_Y, radius, start, end)
    ctx.strokeStyle = ink
    ctx.globalAlpha = opacity
    ctx.lineWidth = width
    ctx.stroke()
  }

  for (const radius of [88, 99, 117, 132, 146, 161, 174, 184]) arc(radius)
  for (let tick = 0; tick < 144; tick++) {
    const angle = tick * TAU / 144
    const length = tick % 12 === 0 ? 11 : 4
    ctx.beginPath()
    ctx.moveTo(CENTRE + 166 * Math.cos(angle), CORE_Y + 166 * Math.sin(angle))
    ctx.lineTo(CENTRE + (166 + length) * Math.cos(angle), CORE_Y + (166 + length) * Math.sin(angle))
    ctx.globalAlpha = tick % 12 === 0 ? .8 : .4
    ctx.strokeStyle = color
    ctx.lineWidth = 1
    ctx.stroke()
  }

  ctx.shadowColor = glow
  ctx.shadowBlur = 13
  for (const [radius, angle, length] of [[117, .21, 1.5], [117, 3.2, 1.15], [133, -1.8, .8], [146, 2.6, 1.28], [161, -.9, .82], [161, 1.45, .44]]) {
    arc(radius, angle, angle + length, .93, 2.6)
  }
  ctx.shadowBlur = 0

  let seed = 7919
  const random = () => {
    seed = (seed * 16807) % 2147483647
    return seed / 2147483647
  }
  for (let i = 0; i < 1580; i++) {
    const angle = random() * TAU
    const radius = 50 + 135 * Math.pow(random(), .55)
    const x = CENTRE + Math.sin(angle) * radius
    const y = CORE_Y + Math.cos(angle) * radius
    const alpha = random()
    ctx.globalAlpha = alpha * (radius < 140 ? .72 : .38)
    ctx.fillStyle = i % 5 === 0 ? '#fff4dc' : i % 3 === 0 ? color : glow
    const width = alpha > .94 ? 2.3 : .8
    ctx.fillRect(x, y, width, width)
  }

  ctx.strokeStyle = color
  ctx.lineWidth = 1
  ctx.globalAlpha = .38
  for (const tilt of [-.4, .3, .92]) {
    ctx.beginPath()
    ctx.ellipse(CENTRE, CORE_Y, 111, 47, tilt, 0, TAU)
    ctx.stroke()
  }
  if (['data', 'analyst', 'coding'].includes(slug)) {
    const sides = slug === 'coding' ? 6 : 4
    ctx.beginPath()
    for (let point = 0; point <= sides; point++) {
      const angle = (point / sides - .25) * TAU
      ctx.lineTo(CENTRE + 73 * Math.cos(angle), CORE_Y + 90 * Math.sin(angle))
    }
    ctx.stroke()
  }

  for (let ring = 0; ring < 5; ring++) {
    ctx.beginPath()
    ctx.ellipse(CENTRE, 420 + ring * 2, 81 + ring * 22, 14 + ring * 2.5, 0, 0, TAU)
    ctx.globalAlpha = .84 - ring * .12
    ctx.shadowColor = glow
    ctx.shadowBlur = 10
    ctx.stroke()
  }
}

export function Hologram({ slug = 'orchestrator', compact = false }: { slug?: string; compact?: boolean }) {
  const canvas = useRef<HTMLCanvasElement>(null)
  const voice = useVoiceState()
  const { color, glow, Icon } = identity(slug)
  useEffect(() => {
    if (canvas.current) drawCore(canvas.current, color, glow, slug)
  }, [color, glow, slug])
  return (
    <div className={`hud-hologram${compact ? ' hud-hologram-compact' : ''}${voice.speaking && voice.agentSlug === slug ? ' hud-hologram-speaking' : ''}`} aria-hidden="true">
      <div className="hud-orbit" style={{
        transform: voice.speaking && voice.agentSlug === slug ? `rotate(${voice.level * 3}deg) scale(${1 + voice.level * .018})` : undefined,
        filter: voice.speaking && voice.agentSlug === slug ? `drop-shadow(0 0 ${8 + voice.level * 18}px ${glow})` : undefined,
      } as CSSProperties}>
        <canvas ref={canvas} width={SIZE} height={SIZE} />
        {slug !== 'orchestrator' && <Icon className="hud-core-emblem" strokeWidth={1} />}
      </div>
    </div>
  )
}

export function HandoverNotice() {
  const { state } = useLocation()
  const heading = useRef<HTMLParagraphElement>(null)
  const acknowledgement = typeof state?.handover === 'string' ? state.handover : ''
  useEffect(() => { if (acknowledgement) heading.current?.focus({ preventScroll: true }) }, [acknowledgement])
  return acknowledgement && <p ref={heading} tabIndex={-1} className="hud-notice" role="status">{acknowledgement}</p>
}

export function VoiceStatus({ slug = 'orchestrator' }: { slug?: string }) {
  const voice = useVoiceState()
  return (
    <div className="flex flex-wrap items-center gap-x-2">
      <details className="hud-voice text-xs text-muted">
        <summary className="flex cursor-pointer items-center gap-2 py-2">
          <AudioLines aria-hidden="true" className="size-4" /> {voice.speaking && voice.agentSlug === slug ? 'Speaking' : 'Fish Audio voice'}
        </summary>
        <p className="mb-2">{voiceAssignment(slug)} · Fish Audio text-to-speech. Microphone is off.</p>
      </details>
      {voice.speaking && <Button size="sm" variant="ghost" onClick={stopSpeech}>Stop speaking</Button>}
    </div>
  )
}

export function DomainLinks({ slug }: { slug: string }) {
  return <div className="flex flex-wrap gap-2">{identity(slug).links.map(([label, to]) =>
    <Link key={to} to={to} className="hud-shortcut">{label}<ChevronRight aria-hidden="true" className="size-3.5" /></Link>
  )}</div>
}
