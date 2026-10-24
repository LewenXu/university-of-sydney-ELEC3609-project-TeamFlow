import AccessibleModal from '../AccessibleModal.jsx'
import InlineAlert from '../InlineAlert.jsx'
import { FiEdit2, FiSave, FiX } from 'react-icons/fi'

export default function UserDialog({
  dialog,
  form,
  formError,
  busy,
  actionsDisabled,
  onClose,
  onSubmit,
  onChange,
  onEdit,
  onRoleChange,
}) {
  const title =
    dialog.mode === 'create'
      ? 'Create account'
      : dialog.mode === 'view'
        ? 'Account details'
        : 'Edit account'
  return (
    <AccessibleModal
      labelledBy="account-dialog-title"
      onClose={onClose}
      onSubmit={dialog.mode === 'view' ? (event) => event.preventDefault() : onSubmit}
    >
      <button
        type="button"
        className="modal-close"
        aria-label="Close dialog"
        onClick={onClose}
        disabled={actionsDisabled}
      >
        <FiX />
      </button>
      <span className="eyebrow">ACCOUNT MANAGEMENT</span>
      <h2 id="account-dialog-title">{title}</h2>
      {formError && <InlineAlert type="error">{formError}</InlineAlert>}
      {dialog.mode === 'view' ? (
        <>
          <dl className="account-details">
            {[
              ['Username', form.username],
              ['Email', form.email],
              ['First name', form.first_name],
              ['Last name', form.last_name],
              ['Phone', form.phone_number || 'Not provided'],
              ['Avatar colour', form.avatar_color],
              ['Role', form.role === 'USER' ? 'Supporter' : form.role.toLowerCase()],
              ['Status', form.is_active ? 'Active' : 'Inactive'],
            ].map(([label, value]) => (
              <div key={label}>
                <dt>{label}</dt>
                <dd>{value}</dd>
              </div>
            ))}
          </dl>
          <div className="modal-actions">
            <button type="button" className="button subtle" onClick={onClose}>
              Close
            </button>
            <button type="button" className="button admin-primary" onClick={onEdit}>
              <FiEdit2 /> Edit account
            </button>
          </div>
        </>
      ) : (
        <>
          <p>
            {dialog.mode === 'create'
              ? 'Create a supporter or manager account.'
              : 'Update the account’s personal details and role.'}
          </p>
          <div className="form-grid">
            {dialog.mode === 'create' && (
              <>
                <label>
                  Username
                  <input
                    name="username"
                    required
                    maxLength="150"
                    value={form.username}
                    onChange={onChange}
                    autoComplete="off"
                  />
                </label>
                <label>
                  Email
                  <input
                    name="email"
                    required
                    type="email"
                    maxLength="254"
                    value={form.email}
                    onChange={onChange}
                  />
                </label>
              </>
            )}
            <label>
              First name
              <input
                name="first_name"
                required={dialog.mode === 'create'}
                maxLength="150"
                value={form.first_name}
                onChange={onChange}
              />
            </label>
            <label>
              Last name
              <input
                name="last_name"
                required={dialog.mode === 'create'}
                maxLength="150"
                value={form.last_name}
                onChange={onChange}
              />
            </label>
            <label>
              Phone
              <input
                name="phone_number"
                maxLength="24"
                value={form.phone_number || ''}
                onChange={onChange}
              />
            </label>
            <label>
              Avatar colour
              <div className="color-field">
                <input
                  name="avatar_color"
                  type="color"
                  required
                  value={form.avatar_color}
                  onChange={onChange}
                />
                <span>{form.avatar_color}</span>
              </div>
            </label>
            <label>
              Role
              <select
                name="role"
                disabled={actionsDisabled}
                value={form.role}
                onChange={(event) => onRoleChange(event.target.value)}
              >
                <option value="USER">Supporter</option>
                <option value="MANAGER">Manager</option>
                {dialog.mode === 'edit' && <option value="ADMIN">Administrator</option>}
              </select>
            </label>
            {form.role === 'MANAGER' && (
              <label>
                Legacy manager ID
                <input
                  name="legacy_manager_id"
                  readOnly={dialog.mode === 'edit' && dialog.user.role === 'MANAGER'}
                  required
                  type="number"
                  step="1"
                  min="1"
                  value={form.legacy_manager_id}
                  onChange={onChange}
                />
              </label>
            )}
            {dialog.mode === 'edit' && (
              <p className="form-hint form-span">
                Role changes sign the account out. Switching a manager to another role removes their
                team appointment; the team and players are retained.
              </p>
            )}
            {dialog.mode === 'create' && (
              <>
                <label>
                  Password
                  <input
                    name="password"
                    required
                    minLength="8"
                    type="password"
                    autoComplete="new-password"
                    value={form.password}
                    onChange={onChange}
                  />
                </label>
                <label>
                  Confirm password
                  <input
                    name="password_confirm"
                    required
                    minLength="8"
                    type="password"
                    autoComplete="new-password"
                    value={form.password_confirm}
                    onChange={onChange}
                  />
                </label>
              </>
            )}
          </div>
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
              <FiSave />{' '}
              {busy ? 'Saving…' : dialog.mode === 'create' ? 'Create account' : 'Save changes'}
            </button>
          </div>
        </>
      )}
    </AccessibleModal>
  )
}
