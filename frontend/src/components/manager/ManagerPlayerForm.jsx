import { useEffect, useRef } from 'react'
import { FiSave, FiPlus, FiX } from 'react-icons/fi'
import AccessibleModal from '../AccessibleModal.jsx'
import InlineAlert from '../InlineAlert.jsx'

export default function ManagerPlayerForm({
  player,
  form,
  error,
  busy,
  disabled,
  onChange,
  onClose,
  onSubmit,
}) {
  const errorRef = useRef(null)
  useEffect(() => {
    if (error && !busy) errorRef.current?.focus()
  }, [error, busy])
  return (
    <AccessibleModal labelledBy="sign-player-title" onClose={onClose} onSubmit={onSubmit}>
      <button
        type="button"
        className="modal-close"
        aria-label="Close dialog"
        disabled={disabled}
        onClick={onClose}
      >
        <FiX />
      </button>
      <span className="eyebrow">{player ? 'PLAYER DETAILS' : 'NEW SIGNING'}</span>
      <h2 id="sign-player-title">{player ? 'Edit player' : 'Add player to waitlist'}</h2>
      <p>
        {player
          ? 'Edit your club’s player. Injured, suspended or released players are removed from the active five but remain signed.'
          : 'New players start Active and stay signed when moved between the waitlist and active five.'}
      </p>
      {error && (
        <div ref={errorRef} tabIndex={-1}>
          <InlineAlert type="error">{error}</InlineAlert>
        </div>
      )}
      <div className="form-grid">
        <label>
          First name
          <input
            required
            maxLength="80"
            disabled={disabled}
            value={form.first_name}
            onChange={(event) => onChange('first_name', event.target.value)}
          />
        </label>
        <label>
          Last name
          <input
            required
            maxLength="80"
            disabled={disabled}
            value={form.last_name}
            onChange={(event) => onChange('last_name', event.target.value)}
          />
        </label>
        <label>
          Position
          <select
            disabled={disabled}
            value={form.position}
            onChange={(event) => onChange('position', event.target.value)}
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
            step="1"
            min="1"
            max="99"
            disabled={disabled}
            value={form.jersey_number}
            onChange={(event) => onChange('jersey_number', event.target.value)}
          />
        </label>
        {player && (
          <label>
            Status
            <select
              disabled={disabled}
              value={form.status}
              onChange={(event) => onChange('status', event.target.value)}
            >
              {['ACTIVE', 'INJURED', 'SUSPENDED', 'RELEASED'].map((status) => (
                <option key={status}>{status}</option>
              ))}
            </select>
          </label>
        )}
      </div>
      <div className="modal-actions">
        <button type="button" className="button subtle" onClick={onClose} disabled={disabled}>
          Cancel
        </button>
        <button className="button primary" disabled={disabled}>
          {player ? <FiSave /> : <FiPlus />}{' '}
          {busy ? 'Saving…' : player ? 'Save changes' : 'Sign player'}
        </button>
      </div>
    </AccessibleModal>
  )
}
