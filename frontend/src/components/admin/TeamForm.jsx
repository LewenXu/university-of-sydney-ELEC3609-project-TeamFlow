import AccessibleModal from '../AccessibleModal.jsx'
import InlineAlert from '../InlineAlert.jsx'
import { FiSave, FiX } from 'react-icons/fi'

export default function TeamForm({
  dialog,
  statuses,
  form,
  formError,
  busy,
  actionsDisabled,
  onClose,
  onSubmit,
  onChange,
}) {
  return (
    <AccessibleModal labelledBy="team-dialog-title" onClose={onClose} onSubmit={onSubmit}>
      <button
        type="button"
        className="modal-close"
        aria-label="Close dialog"
        onClick={onClose}
        disabled={actionsDisabled}
      >
        <FiX />
      </button>
      <span className="eyebrow">CLUB DETAILS</span>
      <h2 id="team-dialog-title">{dialog.mode === 'edit' ? 'Edit team' : 'Create team'}</h2>
      <p>
        {dialog.mode === 'edit'
          ? 'Update club details and its availability in the league.'
          : 'Add a club, then appoint an eligible manager.'}
      </p>
      {formError && <InlineAlert type="error">{formError}</InlineAlert>}
      <div className="form-grid">
        <label>
          Local name
          <input
            name="local_name"
            required
            maxLength="80"
            value={form.local_name}
            onChange={onChange}
          />
        </label>
        <label>
          Team name
          <input
            name="team_name"
            required
            maxLength="80"
            value={form.team_name}
            onChange={onChange}
          />
        </label>
        <label>
          Founded year
          <input
            name="founded_year"
            type="number"
            step="1"
            min="1800"
            max="2100"
            value={form.founded_year}
            onChange={onChange}
          />
        </label>
        <label>
          Status
          <select name="status" required value={form.status} onChange={onChange}>
            {statuses.map((status) => (
              <option key={status} value={status}>
                {status[0] + status.slice(1).toLowerCase()}
              </option>
            ))}
          </select>
        </label>
        <label>
          Brand colour
          <div className="color-field">
            <input
              name="accent_color"
              required
              type="color"
              value={form.accent_color}
              onChange={onChange}
            />
            <span>{form.accent_color}</span>
          </div>
        </label>
        <label>
          URL slug (optional)
          <input
            name="slug"
            maxLength="180"
            pattern="[-a-zA-Z0-9_]+"
            value={form.slug}
            onChange={onChange}
            placeholder="Generated automatically"
          />
        </label>
        <label className="form-span">
          Description
          <textarea name="description" rows="4" value={form.description} onChange={onChange} />
        </label>
      </div>
      {dialog.team?.manager && (
        <p className="form-hint">
          Choosing Inactive or Archived removes the current manager assignment when you save.
        </p>
      )}
      <div className="modal-actions">
        <button
          type="button"
          className="button subtle"
          onClick={onClose}
          disabled={actionsDisabled}
        >
          Cancel
        </button>
        <button className="button admin-primary" disabled={actionsDisabled}>
          <FiSave /> {busy ? 'Saving…' : dialog.mode === 'edit' ? 'Save changes' : 'Create team'}
        </button>
      </div>
    </AccessibleModal>
  )
}
