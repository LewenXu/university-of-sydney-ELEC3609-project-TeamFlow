import { FiAlertCircle, FiCheckCircle, FiX } from 'react-icons/fi'

export default function InlineAlert({ type = 'info', children, onClose }) {
  return (
    <div className={`inline-alert ${type}`} role="alert">
      {type === 'success' ? <FiCheckCircle /> : <FiAlertCircle />}
      <span>{children}</span>
      {onClose && (
        <button onClick={onClose} aria-label="Close">
          <FiX />
        </button>
      )}
    </div>
  )
}
