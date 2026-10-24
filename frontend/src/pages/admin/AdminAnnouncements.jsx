import { useCallback, useState } from 'react'
import { FiArchive, FiEdit3, FiPlus, FiRadio, FiSend, FiTrash2, FiX } from 'react-icons/fi'
import api, { ensureCsrf, errorMessage } from '../../api/client.js'
import AccessibleModal from '../../components/AccessibleModal.jsx'
import EmptyState from '../../components/EmptyState.jsx'
import InlineAlert from '../../components/InlineAlert.jsx'
import LoadError from '../../components/LoadError.jsx'
import PageLoader from '../../components/PageLoader.jsx'
import RefreshError from '../../components/RefreshError.jsx'
import Pagination from '../../components/Pagination.jsx'
import useApiResource from '../../hooks/useApiResource.js'

const blank = { title: '', body: '', status: 'DRAFT' }

export default function AdminAnnouncements() {
  const [page, setPage] = useState(1)
  const [status, setStatus] = useState('')
  const [form, setForm] = useState(blank)
  const [showForm, setShowForm] = useState(false)
  const [editingAnnouncement, setEditingAnnouncement] = useState(null)
  const [formError, setFormError] = useState('')
  const [notice, setNotice] = useState(null)
  const [busy, setBusy] = useState(false)
  const requestAnnouncements = useCallback(
    async (signal) => {
      const { data } = await api.get('/admin/announcements/', { params: { page, status }, signal })
      return data
    },
    [page, status],
  )
  const {
    data: payload,
    error,
    refreshError,
    loading,
    retry,
    refresh,
  } = useApiResource(requestAnnouncements, 'Announcements could not be loaded.')

  const actionsDisabled = busy || loading || Boolean(refreshError)

  const openForm = (item = null) => {
    setEditingAnnouncement(item)
    setForm(item ? { title: item.title, body: item.body, status: item.status } : blank)
    setFormError('')
    setShowForm(true)
  }
  const closeForm = () => {
    if (busy) return
    setShowForm(false)
    setEditingAnnouncement(null)
    setForm(blank)
    setFormError('')
  }
  const save = async (event) => {
    event.preventDefault()
    if (busy) return
    setBusy(true)
    setFormError('')
    setNotice(null)
    try {
      await ensureCsrf()
      const values = { ...form, title: form.title.trim(), body: form.body.trim() }
      if (editingAnnouncement) {
        await api.patch(`/admin/announcements/${editingAnnouncement.id}/`, values)
      } else {
        await api.post('/admin/announcements/', values)
      }
      setShowForm(false)
      setEditingAnnouncement(null)
      setForm(blank)
      setNotice({
        type: 'success',
        text: editingAnnouncement
          ? 'Announcement changes saved.'
          : form.status === 'PUBLISHED'
            ? 'Announcement published.'
            : 'Draft saved.',
      })
      await refresh()
    } catch (err) {
      setFormError(errorMessage(err, 'The announcement could not be saved. Please try again.'))
    } finally {
      setBusy(false)
    }
  }
  const statusChange = async (item, next) => {
    setBusy(true)
    try {
      await ensureCsrf()
      await api.patch(`/admin/announcements/${item.id}/`, { status: next })
      setNotice({ type: 'success', text: `Announcement ${next.toLowerCase()}.` })
      await refresh()
    } catch (err) {
      setNotice({ type: 'error', text: errorMessage(err) })
    } finally {
      setBusy(false)
    }
  }
  const remove = async (item) => {
    if (!window.confirm(`Delete “${item.title}”? This cannot be undone.`)) return
    setBusy(true)
    setNotice(null)
    try {
      await ensureCsrf()
      await api.delete(`/admin/announcements/${item.id}/`)
      setNotice({ type: 'success', text: 'Announcement deleted.' })
      await refresh()
    } catch (err) {
      setNotice({
        type: 'error',
        text: errorMessage(err, 'The announcement could not be deleted.'),
      })
    } finally {
      setBusy(false)
    }
  }
  const chooseStatus = (next) => {
    setStatus(next)
    setPage(1)
  }
  if (error) return <LoadError message={error} onRetry={retry} />
  if (!payload) return <PageLoader label="Loading communications" />

  return (
    <div>
      <div className="admin-actions-row">
        <div className="admin-tabs">
          <button
            className={!status ? 'active' : ''}
            aria-pressed={!status}
            onClick={() => chooseStatus('')}
          >
            All updates <span>{payload.count}</span>
          </button>
          <button
            className={status === 'PUBLISHED' ? 'active' : ''}
            aria-pressed={status === 'PUBLISHED'}
            onClick={() => chooseStatus('PUBLISHED')}
          >
            Published
          </button>
          <button
            className={status === 'DRAFT' ? 'active' : ''}
            aria-pressed={status === 'DRAFT'}
            onClick={() => chooseStatus('DRAFT')}
          >
            Drafts
          </button>
          <button
            className={status === 'ARCHIVED' ? 'active' : ''}
            aria-pressed={status === 'ARCHIVED'}
            onClick={() => chooseStatus('ARCHIVED')}
          >
            Archived
          </button>
        </div>
        <button
          className="button admin-primary"
          onClick={() => openForm()}
          disabled={actionsDisabled}
        >
          <FiPlus /> New announcement
        </button>
      </div>
      {notice && (
        <InlineAlert type={notice.type} onClose={() => setNotice(null)}>
          {notice.text}
        </InlineAlert>
      )}
      <RefreshError message={refreshError} onRetry={refresh} loading={loading} />
      {payload.results.length ? (
        <section className="announcement-admin-grid">
          {payload.results.map((item) => (
            <article className="announcement-admin-card" key={item.id}>
              <div className="announcement-top">
                <i className={`announcement-state ${item.status.toLowerCase()}`}>
                  <FiRadio />
                </i>
                <span className={`status-pill ${item.status.toLowerCase()}`}>
                  {item.status.toLowerCase()}
                </span>
              </div>
              <span className="eyebrow">ANNOUNCEMENT #{item.id}</span>
              <h2>{item.title}</h2>
              <p>{item.body}</p>
              <div className="announcement-meta">
                <span>By {item.author_name}</span>
                <span>
                  {new Date(item.published_at || item.created_at).toLocaleDateString('en-AU', {
                    day: 'numeric',
                    month: 'short',
                    year: 'numeric',
                  })}
                </span>
              </div>
              <div className="announcement-actions">
                <button
                  type="button"
                  className="small-action"
                  aria-label={`Edit ${item.title}`}
                  disabled={actionsDisabled}
                  onClick={() => openForm(item)}
                >
                  <FiEdit3 /> Edit
                </button>
                {item.status !== 'PUBLISHED' && (
                  <button
                    className="small-action primary"
                    disabled={actionsDisabled}
                    onClick={() => statusChange(item, 'PUBLISHED')}
                  >
                    <FiSend /> Publish
                  </button>
                )}
                {item.status !== 'ARCHIVED' && (
                  <button
                    className="small-action"
                    disabled={actionsDisabled}
                    onClick={() => statusChange(item, 'ARCHIVED')}
                  >
                    <FiArchive /> Archive
                  </button>
                )}
                <button
                  className="small-action danger"
                  disabled={actionsDisabled}
                  onClick={() => remove(item)}
                >
                  <FiTrash2 /> Delete
                </button>
              </div>
            </article>
          ))}
        </section>
      ) : (
        <EmptyState
          title="No announcements in this view"
          body="Choose another status or create a new announcement."
        />
      )}
      <Pagination
        page={payload.page}
        totalPages={payload.total_pages}
        count={payload.count}
        onChange={setPage}
      />
      {showForm && (
        <AccessibleModal
          className="announcement-modal"
          labelledBy="announcement-form-title"
          onClose={closeForm}
          onSubmit={save}
        >
          <button
            type="button"
            className="modal-close"
            aria-label="Close dialog"
            onClick={closeForm}
            disabled={actionsDisabled}
          >
            <FiX />
          </button>
          <span className="eyebrow">LEAGUE COMMUNICATIONS</span>
          <h2 id="announcement-form-title">
            {editingAnnouncement ? 'Edit announcement' : 'New announcement'}
          </h2>
          <p>Published messages appear immediately on the supporter homepage.</p>
          {formError && <InlineAlert type="error">{formError}</InlineAlert>}
          <label>
            Headline
            <input
              required
              maxLength="160"
              disabled={actionsDisabled}
              value={form.title}
              onChange={(event) => setForm({ ...form, title: event.target.value })}
              placeholder="Clear, specific update"
            />
          </label>
          <label>
            Message
            <textarea
              required
              rows="7"
              disabled={actionsDisabled}
              value={form.body}
              onChange={(event) => setForm({ ...form, body: event.target.value })}
              placeholder="What should members know?"
            />
          </label>
          <label>
            {editingAnnouncement ? 'Status' : 'Initial state'}
            <select
              disabled={actionsDisabled}
              value={form.status}
              onChange={(event) => setForm({ ...form, status: event.target.value })}
            >
              <option value="DRAFT">{editingAnnouncement ? 'Draft' : 'Save as draft'}</option>
              <option value="PUBLISHED">
                {editingAnnouncement ? 'Published' : 'Publish immediately'}
              </option>
              {editingAnnouncement && <option value="ARCHIVED">Archived</option>}
            </select>
          </label>
          <div className="modal-actions">
            <button
              type="button"
              className="button subtle"
              onClick={closeForm}
              disabled={actionsDisabled}
            >
              Cancel
            </button>
            <button className="button admin-primary" disabled={actionsDisabled}>
              {busy ? (
                'Saving…'
              ) : editingAnnouncement ? (
                <>
                  <FiEdit3 /> Save changes
                </>
              ) : form.status === 'PUBLISHED' ? (
                <>
                  <FiSend /> Publish now
                </>
              ) : (
                <>
                  <FiEdit3 /> Save draft
                </>
              )}
            </button>
          </div>
        </AccessibleModal>
      )}
    </div>
  )
}
