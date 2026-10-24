import { useCallback, useState } from 'react'
import { FiActivity, FiDownload, FiFilter, FiSearch, FiShield } from 'react-icons/fi'
import api from '../../api/client.js'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'
import { rowsToCsv } from '../../utils/csv.js'

export default function AdminAudit() {
  const [filters, setFilters] = useState({ q: '', action: '', page: 1, page_size: 20 })
  const [draftQuery, setDraftQuery] = useState('')
  const requestAudit = useCallback(
    async (signal) => {
      const { data } = await api.get('/admin/audit/', { params: filters, signal })
      return data
    },
    [filters],
  )
  const {
    data: payload,
    error,
    retry,
  } = useApiResource(requestAudit, 'The audit trail could not be loaded.')
  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading audit trail" />

  const exportCsv = () => {
    const header = ['Timestamp', 'Actor', 'Action', 'Entity', 'Entity ID', 'IP address']
    const rows = payload.results.map((event) => [
      event.created_at,
      event.actor_name,
      event.action,
      event.entity_type,
      event.entity_id,
      event.ip_address || '',
    ])
    const csv = rowsToCsv([header, ...rows])
    const url = URL.createObjectURL(new Blob([csv], { type: 'text/csv;charset=utf-8' }))
    const link = document.createElement('a')
    link.href = url
    link.download = `teamflow-audit-page-${payload.page}.csv`
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div>
      <div className="audit-integrity-banner">
        <FiShield />
        <div>
          <h3>Append-only operational evidence</h3>
          <p>
            Privileged changes are recorded with actor, entity, time, origin and structured details.
          </p>
        </div>
        <span>
          <i /> Integrity monitoring active
        </span>
      </div>
      <section className="admin-panel table-panel">
        <div className="admin-actions-row embedded">
          <div>
            <span className="eyebrow">SECURITY EVENTS</span>
            <h2>Activity log</h2>
          </div>
          <button className="button subtle" onClick={exportCsv}>
            <FiDownload /> Export page CSV
          </button>
        </div>
        <form
          className="admin-filterbar"
          onSubmit={(event) => {
            event.preventDefault()
            setFilters({ ...filters, q: draftQuery, page: 1 })
          }}
        >
          <label className="table-search">
            <FiSearch />
            <input
              aria-label="Search audit log"
              value={draftQuery}
              onChange={(event) => setDraftQuery(event.target.value)}
              placeholder="Actor, entity or ID"
            />
          </label>
          <select
            aria-label="Filter audit action"
            value={filters.action}
            onChange={(event) => setFilters({ ...filters, action: event.target.value, page: 1 })}
          >
            <option value="">All action types</option>
            <option value="ADMIN">Administrator actions</option>
            <option value="MANAGER">Manager actions</option>
            <option value="PLAYER">Player operations</option>
            <option value="LOGIN">Authentication</option>
          </select>
          <button className="button admin-primary">
            <FiFilter /> Apply
          </button>
          <button
            type="button"
            className="button subtle"
            onClick={() => {
              setDraftQuery('')
              setFilters({ q: '', action: '', page: 1, page_size: 20 })
            }}
          >
            Reset
          </button>
        </form>
        <div role="table" aria-label="Audit log" className="admin-table audit-table">
          <div role="row" className="admin-tr admin-th">
            <span role="columnheader">Time</span>
            <span role="columnheader">Actor</span>
            <span role="columnheader">Action</span>
            <span role="columnheader">Target</span>
            <span role="columnheader">Details</span>
            <span role="columnheader">Origin</span>
          </div>
          {payload.results.map((event) => (
            <div role="row" className="admin-tr" key={event.id}>
              <span role="cell">
                <b>{new Date(event.created_at).toLocaleDateString('en-AU')}</b>
                <small>{new Date(event.created_at).toLocaleTimeString('en-AU')}</small>
              </span>
              <span role="cell" className="person-cell">
                <i className="activity-mini">
                  <FiActivity />
                </i>
                <b>{event.actor_name}</b>
              </span>
              <span role="cell">
                <i className="action-code">{event.action}</i>
              </span>
              <span role="cell">
                <b>{event.entity_type}</b>
                <small>#{event.entity_id || '—'}</small>
              </span>
              <span role="cell" className="json-details">
                {Object.keys(event.details).length ? JSON.stringify(event.details) : '—'}
              </span>
              <span role="cell">{event.ip_address || 'local'}</span>
            </div>
          ))}
        </div>
        <Pagination
          page={payload.page}
          totalPages={payload.total_pages}
          count={payload.count}
          onChange={(page) => setFilters({ ...filters, page })}
        />
      </section>
    </div>
  )
}
