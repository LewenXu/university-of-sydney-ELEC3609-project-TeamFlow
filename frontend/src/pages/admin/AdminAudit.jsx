import { useCallback, useState } from 'react'
import { FiActivity, FiDownload, FiFilter, FiSearch, FiShield } from 'react-icons/fi'
import api from '../../api/client.js'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'


export default function AdminAudit() {
  const [filters, setFilters] = useState({ q: '', action: '', page: 1, page_size: 20 })
  const [draftQuery, setDraftQuery] = useState('')
  const requestAudit = useCallback(async (signal) => {
    const { data } = await api.get('/admin/audit/', { params: filters, signal })
    return data
  }, [filters])
  const { data: payload, error, retry } = useApiResource(requestAudit, 'The audit trail could not be loaded.')
  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading audit trail" />

  const exportCsv = () => {
    const header = ['Timestamp', 'Actor', 'Action', 'Entity', 'Entity ID', 'IP address']
    const rows = payload.results.map((event) => [event.created_at, event.actor_name, event.action, event.entity_type, event.entity_id, event.ip_address || ''])
    const csv = [header, ...rows].map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(',')).join('\n')
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv' }))
    const link = document.createElement('a'); link.href = url; link.download = `teamflow-audit-page-${payload.page}.csv`; link.click(); URL.revokeObjectURL(url)
  }

  return (
    <div>
      <div className="audit-integrity-banner"><FiShield /><div><h3>Append-only operational evidence</h3><p>Privileged changes are recorded with actor, entity, time, origin and structured details.</p></div><span><i /> Integrity monitoring active</span></div>
      <section className="admin-panel table-panel">
        <div className="admin-actions-row embedded"><div><span className="eyebrow">SECURITY EVENTS</span><h2>Activity log</h2></div><button className="button subtle" onClick={exportCsv}><FiDownload /> Export page CSV</button></div>
        <form className="admin-filterbar" onSubmit={(event) => { event.preventDefault(); setFilters({ ...filters, q: draftQuery, page: 1 }) }}><label className="table-search"><FiSearch /><input value={draftQuery} onChange={(event) => setDraftQuery(event.target.value)} placeholder="Actor, entity or ID" /></label><select value={filters.action} onChange={(event) => setFilters({ ...filters, action: event.target.value, page: 1 })}><option value="">All action types</option><option value="ADMIN">Administrator actions</option><option value="MANAGER">Manager actions</option><option value="PLAYER">Player operations</option><option value="LOGIN">Authentication</option></select><button className="button admin-primary"><FiFilter /> Apply</button><button type="button" className="button subtle" onClick={() => { setDraftQuery(''); setFilters({ q: '', action: '', page: 1, page_size: 20 }) }}>Reset</button></form>
        <div className="admin-table audit-table"><div className="admin-tr admin-th"><span>Time</span><span>Actor</span><span>Action</span><span>Target</span><span>Details</span><span>Origin</span></div>{payload.results.map((event) => <div className="admin-tr" key={event.id}><span><b>{new Date(event.created_at).toLocaleDateString('en-AU')}</b><small>{new Date(event.created_at).toLocaleTimeString('en-AU')}</small></span><span className="person-cell"><i className="activity-mini"><FiActivity /></i><b>{event.actor_name}</b></span><span><i className="action-code">{event.action}</i></span><span><b>{event.entity_type}</b><small>#{event.entity_id || '—'}</small></span><span className="json-details">{Object.keys(event.details).length ? JSON.stringify(event.details) : '—'}</span><span>{event.ip_address || 'local'}</span></div>)}</div>
        <Pagination page={payload.page} totalPages={payload.total_pages} count={payload.count} onChange={(page) => setFilters({ ...filters, page })} />
      </section>
    </div>
  )
}
