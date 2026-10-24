import AccessibleModal from '../AccessibleModal.jsx'
import InlineAlert from '../InlineAlert.jsx'
import { FiUserCheck, FiX } from 'react-icons/fi'

export default function PlayerForm({
  editingPlayer,
  form,
  teams,
  formError,
  busy,
  actionsDisabled,
  onClose,
  onSubmit,
  onFieldChange,
}) {
  return (
    <AccessibleModal labelledBy="player-form-title" onClose={onClose} onSubmit={onSubmit}>
      <button
        type="button"
        className="modal-close"
        aria-label="Close dialog"
        onClick={onClose}
        disabled={actionsDisabled}
      >
        <FiX />
      </button>
      <span className="eyebrow">PLAYER REGISTRY</span>
      <h2 id="player-form-title">{editingPlayer ? 'Edit player' : 'Register player'}</h2>
      <p>
        {editingPlayer
          ? 'Update player details. Changing the team or making a player inactive returns them to the waitlist.'
          : 'Administrators may register a player to any club or leave them unassigned.'}
      </p>
      {formError && <InlineAlert type="error">{formError}</InlineAlert>}
      <div className="form-grid">
        <label>
          First name
          <input
            required
            maxLength="80"
            disabled={actionsDisabled}
            value={form.first_name}
            onChange={(event) => onFieldChange('first_name', event.target.value)}
          />
        </label>
        <label>
          Last name
          <input
            required
            maxLength="80"
            disabled={actionsDisabled}
            value={form.last_name}
            onChange={(event) => onFieldChange('last_name', event.target.value)}
          />
        </label>
        <label>
          Team
          <select
            value={form.team}
            disabled={actionsDisabled}
            onChange={(event) => onFieldChange('team', event.target.value)}
          >
            <option value="">Free agent</option>
            {teams.map((team) => (
              <option value={team.id} key={team.id}>
                {team.display_name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Position
          <select
            value={form.position}
            disabled={actionsDisabled}
            onChange={(event) => onFieldChange('position', event.target.value)}
          >
            {['Fullback', 'Wing', 'Centre', 'Halfback', 'Forward'].map((position) => (
              <option key={position}>{position}</option>
            ))}
          </select>
        </label>
        <label>
          Jersey number
          <input
            type="number"
            min="1"
            max="99"
            step="1"
            disabled={actionsDisabled}
            value={form.jersey_number}
            onChange={(event) => onFieldChange('jersey_number', event.target.value)}
          />
        </label>
        <label>
          Status
          <select
            value={form.status}
            disabled={actionsDisabled}
            onChange={(event) => onFieldChange('status', event.target.value)}
          >
            {['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((value) => (
              <option key={value}>{value}</option>
            ))}
          </select>
        </label>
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
          <FiUserCheck /> {busy ? 'Saving…' : editingPlayer ? 'Save changes' : 'Register player'}
        </button>
      </div>
    </AccessibleModal>
  )
}
