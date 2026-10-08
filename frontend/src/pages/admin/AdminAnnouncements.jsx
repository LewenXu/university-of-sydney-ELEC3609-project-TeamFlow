import { useCallback, useState } from 'react'
import { FiArchive, FiEdit3, FiPlus, FiRadio, FiSend, FiTrash2, FiX } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import AccessibleModal from '../../components/AccessibleModal.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'


const blank = { title: '', body: '', status: 'DRAFT' }

export default function AdminAnnouncements() {
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const [form, setForm] = useState(blank)
  const [showForm, setShowForm] = useState(false)
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  const requestAnnouncements = useCallback(async (signal) => {
    const { data } = await api.get('/admin/announcements/', { params: { page, status }, signal })
    return data
  }, [page, status])
  const { data: payload, error, retry } = useApiResource(requestAnnouncements, 'Announcements could not be loaded.')

  const create = async (event) => {
    event.preventDefault(); setBusy(true)
    try { await ensureCsrf(); await api.post('/admin/announcements/', form); setShowForm(false); setForm(blank); setNotice({ type: 'success', text: form.status === 'PUBLISHED' ? 'Announcement published.' : 'Draft saved.' }); await retry() } catch (err) { setNotice({ type: 'error', text: errorMessage(err) }) } finally { setBusy(false) }
  }
  const statusChange = async (item, next) => {
    setBusy(true)
    try { await ensureCsrf(); await api.patch(`/admin/announcements/${item.id}/`, { status: next }); setNotice({ type: 'success', text: `Announcement ${next.toLowerCase()}.` }); await retry() } catch (err) { setNotice({ type: 'error', text: errorMessage(err) }) } finally { setBusy(false) }
  }
  const remove = async (item) => {
    if (!window.confirm(`Delete “${item.title}”? This cannot be undone.`)) return
    setBusy(true); setNotice(null)
    try { await ensureCsrf(); await api.delete(`/admin/announcements/${item.id}/`); setNotice({ type: 'success', text: 'Announcement deleted.' }); await retry() } catch (err) { setNotice({ type: 'error', text: errorMessage(err, 'The announcement could not be deleted.') }) } finally { setBusy(false) }
  }
  const chooseStatus = (next) => { setStatus(next); setPage(1) }
  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading communications" />

  return (
    <div>
      <div className="admin-actions-row"><div className="admin-tabs"><button className={!status ? 'active' : ''} aria-pressed={!status} onClick={() => chooseStatus('')}>All updates <span>{payload.count}</span></button><button className={status === 'PUBLISHED' ? 'active' : ''} aria-pressed={status === 'PUBLISHED'} onClick={() => chooseStatus('PUBLISHED')}>Published</button><button className={status === 'DRAFT' ? 'active' : ''} aria-pressed={status === 'DRAFT'} onClick={() => chooseStatus('DRAFT')}>Drafts</button><button className={status === 'ARCHIVED' ? 'active' : ''} aria-pressed={status === 'ARCHIVED'} onClick={() => chooseStatus('ARCHIVED')}>Archived</button></div><button className="button admin-primary" onClick={() => setShowForm(true)}><FiPlus /> New announcement</button></div>
      {notice && <InlineAlert type={notice.type} onClose={() => setNotice(null)}>{notice.text}</InlineAlert>}
      {payload.results.length ? <section className="announcement-admin-grid">{payload.results.map((item) => <article className="announcement-admin-card" key={item.id}><div className="announcement-top"><i className={`announcement-state ${item.status.toLowerCase()}`}><FiRadio /></i><span className={`status-pill ${item.status.toLowerCase()}`}>{item.status.toLowerCase()}</span></div><span className="eyebrow">ANNOUNCEMENT #{item.id}</span><h2>{item.title}</h2><p>{item.body}</p><div className="announcement-meta"><span>By {item.author_name}</span><span>{new Date(item.published_at || item.created_at).toLocaleDateString('en-AU', { day: 'numeric', month: 'short', year: 'numeric' })}</span></div><div className="announcement-actions">{item.status !== 'PUBLISHED' && <button className="small-action primary" disabled={busy} onClick={() => statusChange(item, 'PUBLISHED')}><FiSend /> Publish</button>}{item.status !== 'ARCHIVED' && <button className="small-action" disabled={busy} onClick={() => statusChange(item, 'ARCHIVED')}><FiArchive /> Archive</button>}<button className="small-action danger" disabled={busy} onClick={() => remove(item)}><FiTrash2 /> Delete</button></div></article>)}</section> : <EmptyState title="No announcements in this view" body="Choose another status or create a new announcement." />}
      <Pagination page={payload.page} totalPages={payload.total_pages} count={payload.count} onChange={setPage} />
      {showForm && <AccessibleModal className="announcement-modal" labelledBy="new-announcement-title" onClose={() => setShowForm(false)} onSubmit={create}><button type="button" className="modal-close" aria-label="Close dialog" onClick={() => setShowForm(false)}><FiX /></button><span className="eyebrow">LEAGUE COMMUNICATIONS</span><h2 id="new-announcement-title">New announcement</h2><p>Published messages appear immediately on the supporter homepage.</p><label>Headline<input required maxLength="160" value={form.title} onChange={(event) => setForm({ ...form, title: event.target.value })} placeholder="Clear, specific update" /></label><label>Message<textarea required rows="7" value={form.body} onChange={(event) => setForm({ ...form, body: event.target.value })} placeholder="What should members know?" /></label><label>Initial state<select value={form.status} onChange={(event) => setForm({ ...form, status: event.target.value })}><option value="DRAFT">Save as draft</option><option value="PUBLISHED">Publish immediately</option></select></label><div className="modal-actions"><button type="button" className="button subtle" onClick={() => setShowForm(false)}>Cancel</button><button className="button admin-primary" disabled={busy}>{form.status === 'PUBLISHED' ? <><FiSend /> Publish now</> : <><FiEdit3 /> Save draft</>}</button></div></AccessibleModal>}
    </div>
  )
}
