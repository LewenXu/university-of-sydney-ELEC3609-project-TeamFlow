import { useCallback, useEffect, useRef, useState } from 'react'
import { FiActivity, FiDownload, FiFilter, FiSearch, FiShield } from 'react-icons/fi'
import api, { errorMessage, isCanceled } from '../../api/client.js'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'

export default function AdminAudit() {
  const [filters, setFilters] = useState({ q: '', action: '', page: 1, page_size: 20 })
  const [draftQuery, setDraftQuery] = useState('')
  const [exportScope, setExportScope] = useState('all')
  const [exporting, setExporting] = useState(false)
  const [exportError, setExportError] = useState('')
  const exportRequest = useRef(null)
  useEffect(() => () => exportRequest.current?.abort(), [])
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

  const exportCsv = async () => {
    if (exportRequest.current) return
    const controller = new AbortController()
    exportRequest.current = controller
    setExporting(true)
    setExportError('')
    const scope = exportScope
    try {
      const { data } = await api.get('/admin/audit/export/', {
        responseType: 'blob',
        params: { ...filters, page: payload.page, scope },
        signal: controller.signal,
      })
      if (controller.signal.aborted) return
      const url = URL.createObjectURL(data)
      const link = document.createElement('a')
      link.href = url
      link.download = `teamflow-audit-${scope}.csv`
      document.body.appendChild(link)
      link.click()
      link.remove()
      window.setTimeout(() => URL.revokeObjectURL(url), 0)
    } catch (error) {
      if (!isCanceled(error) && !controller.signal.aborted) {
        setExportError(
          errorMessage(error, 'The complete audit CSV could not be exported. Please try again.'),
        )
      }
    } finally {
      if (exportRequest.current === controller) exportRequest.current = null
      if (!controller.signal.aborted) setExporting(false)
    }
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
            <p>
              Choose all records, filtered results or the current page. Every CSV includes full
              details.
            </p>
          </div>
          <div className="audit-export-controls">
            <label htmlFor="audit-export-scope">Export scope</label>
            <select
              id="audit-export-scope"
              value={exportScope}
              onChange={(event) => setExportScope(event.target.value)}
              disabled={exporting}
            >
              <option value="all">All records</option>
              <option value="filtered">All filtered results</option>
              <option value="page">Current page (with filters)</option>
            </select>
            <button
              className="button subtle"
              type="button"
              onClick={exportCsv}
              disabled={exporting}
            >
              <FiDownload /> {exporting ? 'Exporting CSV…' : 'Export CSV'}
            </button>
          </div>
        </div>
        {exportError && (
          <InlineAlert type="error" onClose={() => setExportError('')}>
            {exportError}
          </InlineAlert>
        )}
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
              <span role="cell" className="json-details" title={JSON.stringify(event.details)}>
                {JSON.stringify(event.details)}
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
