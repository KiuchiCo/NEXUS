import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Shield } from 'lucide-react'
import { api } from '../lib/api'
import { Button, Dialog, Loading, useToast } from './ui'

type Approval = {
  title: string
  requested_by: string
  payload: Record<string, unknown>
  status: string
  dispatch_state: string | null
  result?: { error?: string }
}

type Decision = 'approve' | 'reject' | 'review'

export function ApprovalReview({ id }: { id: number }) {
  const [open, setOpen] = useState(false)
  const toast = useToast()
  const qc = useQueryClient()
  const path = `/approvals/${id}`
  const approval = useQuery({
    queryKey: ['approvals', id],
    queryFn: () => api.get<Approval>(path),
    enabled: open,
  })
  const decide = useMutation({
    mutationFn: (decision: Decision) => api.post<Approval>(`${path}/${decision}`),
    onSuccess: (result, decision) => {
      if (decision === 'review') {
        toast('Security Agent is reviewing this action')
        return
      }
      if (decision === 'reject') toast('Rejected')
      else if (result.dispatch_state === 'succeeded') toast('Approved and dispatched')
      else toast(result.result?.error ?? 'Approval saved. Inspect the dispatch receipt for its outcome.', 'error')
      setOpen(false)
      qc.invalidateQueries()
    },
    onError: (error: Error) => {
      toast(error.message, 'error')
      approval.refetch()
    },
  })
  const pending = approval.data?.status === 'pending'
  return (
    <>
      <Button size="sm" variant="ghost" onClick={() => setOpen(true)}>Review action</Button>
      {open && <Dialog open onClose={() => setOpen(false)} title={approval.data?.title ?? 'Review action'} footer={pending && <>
        <Button size="sm" variant="ghost" icon={<Shield className="size-3.5" />} disabled={decide.isPending}
          onClick={() => decide.mutate('review')}>Security review</Button>
        <Button size="sm" variant="ghost" disabled={decide.isPending} onClick={() => decide.mutate('reject')}>Reject</Button>
        <Button size="sm" variant="primary" disabled={decide.isPending} onClick={() => decide.mutate('approve')}>Approve</Button>
      </>}>
        {approval.isLoading && <Loading label="Loading action" />}
        {approval.error && <p role="alert" className="text-sm text-muted">{approval.error.message}</p>}
        {approval.data && <>
          <p className="mb-3 text-sm text-muted">Requested by {approval.data.requested_by}</p>
          <pre aria-label="Resolved action and arguments" className="max-h-80 overflow-auto whitespace-pre-wrap break-all rounded-md bg-sunken p-3 text-xs">
            {JSON.stringify(approval.data.payload, null, 2)}
          </pre>
          {!pending && <p className="mt-3 text-sm">{approval.data.result?.error ??
            (approval.data.dispatch_state ?? approval.data.status).replaceAll('_', ' ')}</p>}
        </>}
      </Dialog>}
    </>
  )
}
