import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { Search as SearchIcon } from 'lucide-react'
import { api } from '../lib/api'
import { ago, hrefFor } from '../lib/format'
import { Badge, Card, cx, EmptyState, ErrorState, Input, Loading, PageHeader, SectionTitle } from '../components/ui'

const TYPES = ['memory', 'document', 'project', 'task', 'decision', 'agent', 'conversation', 'entity', 'activity']

export default function SearchPage() {
  const [params, setParams] = useSearchParams()
  const [text, setText] = useState(params.get('q') ?? '')
  const q = params.get('q') ?? ''
  const types = (params.get('types') ?? '').split(',').filter(Boolean)
  useEffect(() => setText(q), [q])
  const r = useQuery({ queryKey: ['search', q, types.join()], queryFn: () => api.get('/search', { q, types: types.join(','), limit: 30 }), enabled: !!q })
  const toggle = (t: string) => {
    const next = types.includes(t) ? types.filter(x => x !== t) : [...types, t]
    setParams({ q, ...(next.length ? { types: next.join(',') } : {}) })
  }
  return (
    <>
      <PageHeader eyebrow="Unified retrieval" title="Search" description="Semantic, full-text and graph search across everything NEXUS knows, ranked by relevance, recency and importance." />
      <form onSubmit={e => { e.preventDefault(); setParams({ q: text, ...(types.length ? { types: types.join(',') } : {}) }) }} className="mb-4">
        <div className="relative"><SearchIcon className="absolute left-4 top-1/2 size-5 -translate-y-1/2 text-muted" />
          <Input autoFocus className="h-12 pl-12 text-[15px]" value={text} onChange={e => setText(e.target.value)} placeholder="Ask in your own words, e.g. “what did we decide about pricing?”" /></div>
      </form>
      <div className="mb-6 flex flex-wrap gap-1.5">
        {TYPES.map(t => <button key={t} onClick={() => toggle(t)} className={cx('rounded-full border px-3 py-1 text-[12.5px] capitalize transition-colors', types.includes(t) ? 'border-accent bg-accent-soft text-accent-ink' : 'border-line text-ink-2 hover:bg-sunken')}>{t}</button>)}
      </div>
      {!q ? <EmptyState icon={<SearchIcon className="size-7" />} title="Search your shared brain">Matches meaning as well as words, so you can search for ideas you only half remember.</EmptyState>
        : r.isLoading ? <Loading label="Searching" /> : r.isError ? <ErrorState error={r.error} /> : (
          <div className="grid gap-6 lg:grid-cols-[1fr_300px]">
            <div>
              <div className="mb-3 text-[12.5px] text-muted">{r.data.hits.length} results{r.data.embeddings.ok === false && ' · semantic search unavailable, showing full-text matches only'}</div>
              {!r.data.hits.length ? <EmptyState title="No matching records">Try different wording, or remove type filters.</EmptyState> : (
                <ul className="space-y-3">
                  {r.data.hits.map((h: any) => (
                    <li key={`${h.ref_type}${h.ref_id}`}><Link to={hrefFor(h.ref_type, h.ref_id) ?? '#'}>
                      <Card className="transition-colors hover:border-line-strong">
                        <div className="mb-1 flex items-center gap-2"><Badge tone="violet">{h.ref_type}</Badge><span className="truncate font-medium text-ink">{h.title}</span>
                          <span className="ml-auto shrink-0 text-[11.5px] text-muted" title={`semantic ${h.similarity} · keyword ${h.fts}`}>{h.match === 'sim+fts' ? 'meaning + words' : h.match === 'sim' ? 'meaning' : 'words'} · {Math.round(h.score * 100)}</span></div>
                        <p className="line-clamp-3 text-[13px] text-ink-2">{h.snippet}</p>
                        {h.chunk > 0 && <div className="mt-1 text-[11.5px] text-muted">from section {h.chunk + 1}</div>}
                      </Card>
                    </Link></li>
                  ))}
                </ul>
              )}
            </div>
            <div className="space-y-6">
              <Card><SectionTitle>Graph entities</SectionTitle>
                {!r.data.entities.length ? <p className="text-[13px] text-muted">None.</p> : <ul className="space-y-1.5">{r.data.entities.map((e: any) => (
                  <li key={e.id}><Link to={`/graph?focus=${e.id}`} className="flex items-center gap-2 text-[13px] hover:text-accent"><Badge>{e.kind}</Badge><span className="truncate">{e.label}</span></Link></li>))}</ul>}
              </Card>
              <Card><SectionTitle>Activity</SectionTitle>
                {!r.data.activity.length ? <p className="text-[13px] text-muted">None.</p> : <ul className="space-y-2">{r.data.activity.map((a: any) => (
                  <li key={a.id} className="text-[12.5px]"><div className="text-ink-2">{a.summary}</div><div className="text-muted">{a.type} · {ago(a.created_at)}</div></li>))}</ul>}
              </Card>
            </div>
          </div>
        )}
    </>
  )
}
