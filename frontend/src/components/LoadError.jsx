import { FiAlertTriangle, FiRefreshCw } from 'react-icons/fi'


export default function LoadError({ message, onRetry }) {
  return (
    <div className="load-error" role="alert">
      <FiAlertTriangle />
      <h2>We couldn't load this page</h2>
      <p>{message}</p>
      <button className="button primary" type="button" onClick={onRetry}>
        <FiRefreshCw /> Try again
      </button>
    </div>
  )
}
