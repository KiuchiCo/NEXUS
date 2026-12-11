import { useEffect, useState } from 'react'
import { Navigate, Route, Routes } from 'react-router-dom'
import { useQuery, useQueryClient } from '@tanstack/react-query'
import { api, auth } from './lib/api'
import { Loading } from './components/ui'
import Shell from './components/Shell'
import Login from './pages/Login'
import Home from './pages/Home'
import Intelligence from './pages/Intelligence'
import MemoryPage from './pages/Memory'
import Projects, { ProjectDetail } from './pages/Projects'
import Tasks from './pages/Tasks'
import Decisions from './pages/Decisions'
import Documents from './pages/Documents'
import SearchPage from './pages/Search'
import GraphPage from './pages/Graph'
import Agents, { AgentDetail } from './pages/Agents'
import Workflows from './pages/Workflows'
import Activity from './pages/Activity'
import { AgentNetwork, LiveOperations, SystemIntelligence } from './pages/Operations'
import Connections from './pages/Connections'
import Settings from './pages/Settings'

export default function App() {
  const [token, setToken] = useState(auth.token)
  const qc = useQueryClient()
  useEffect(() => {
    const out = () => { setToken(null); qc.clear() }
    window.addEventListener('nexus:logout', out)
    return () => window.removeEventListener('nexus:logout', out)
  }, [qc])
  const me = useQuery({ queryKey: ['me', token], queryFn: () => api.get('/auth/me'), enabled: !!token })

  if (!token) return <Login onAuthed={t => { auth.set(t); setToken(t) }} />
  if (me.isLoading) return <Loading label="Opening J.A.R.V.I.S." className="justify-center pt-[30vh]" />
  if (me.isError) return <Login onAuthed={t => { auth.set(t); setToken(t) }} />

  return (
    <Shell user={me.data} onLogout={() => { auth.clear(); setToken(null); qc.clear() }}>
      <Routes>
        <Route path="/" element={<Home />} />
        <Route path="/intelligence" element={<Intelligence />} />
        <Route path="/intelligence/:id" element={<Intelligence />} />
        <Route path="/memory" element={<MemoryPage />} />
        <Route path="/projects" element={<Projects />} />
        <Route path="/projects/:id" element={<ProjectDetail />} />
        <Route path="/tasks" element={<Tasks />} />
        <Route path="/decisions" element={<Decisions />} />
        <Route path="/documents" element={<Documents />} />
        <Route path="/search" element={<SearchPage />} />
        <Route path="/graph" element={<GraphPage />} />
        <Route path="/agents" element={<Agents />} />
        <Route path="/agents/:id" element={<AgentDetail />} />
        <Route path="/workflows" element={<Workflows />} />
        <Route path="/agent-network" element={<AgentNetwork />} />
        <Route path="/operations" element={<LiveOperations />} />
        <Route path="/system-intelligence" element={<SystemIntelligence />} />
        <Route path="/activity" element={<Activity />} />
        <Route path="/connections" element={<Connections />} />
        <Route path="/settings" element={<Settings />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </Shell>
  )
}
