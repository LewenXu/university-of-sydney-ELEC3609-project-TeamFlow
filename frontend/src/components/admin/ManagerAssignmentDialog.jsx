import AccessibleModal from '../AccessibleModal.jsx'
import InlineAlert from '../InlineAlert.jsx'
import { FiShield, FiX } from 'react-icons/fi'

export default function ManagerAssignmentDialog({
  assignment,
  eligibleManagers,
  formError,
  busy,
  actionsDisabled,
  onClose,
  onSubmit,
  onManagerChange,
}) {
  return (
    <AccessibleModal labelledBy="assignment-dialog-title" onClose={onClose} onSubmit={onSubmit}>
      <button
        type="button"
        className="modal-close"
        aria-label="Close dialog"
        onClick={onClose}
        disabled={actionsDisabled}
      >
        <FiX />
      </button>
      <span className="eyebrow">{assignment.team.display_name}</span>
      <h2 id="assignment-dialog-title">
        {assignment.team.manager ? 'Replace manager' : 'Assign manager'}
      </h2>
      <p>
        {assignment.team.manager
          ? `Current manager: ${assignment.team.manager.name}. Choose a replacement; the current appointment is retained if the replacement cannot be completed.`
          : 'Choose an active manager who does not currently have a team.'}
      </p>
      {formError && <InlineAlert type="error">{formError}</InlineAlert>}
      <label>
        Eligible manager
        <select
          required
          value={assignment.managerId}
          onChange={(event) => onManagerChange(event.target.value)}
        >
          <option value="">Select manager</option>
          {eligibleManagers.map((manager) => (
            <option key={manager.id} value={manager.id}>
              {manager.user.display_name} · #{manager.legacy_manager_id}
            </option>
          ))}
        </select>
      </label>
      {!eligibleManagers.length && (
        <p role="status">No eligible managers are currently available.</p>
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
        <button
          className="button admin-primary"
          disabled={actionsDisabled || !assignment.managerId}
        >
          <FiShield />{' '}
          {busy ? 'Updating…' : assignment.team.manager ? 'Confirm replacement' : 'Assign manager'}
        </button>
      </div>
    </AccessibleModal>
  )
}
