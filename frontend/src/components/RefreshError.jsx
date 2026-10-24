import InlineAlert from './InlineAlert.jsx'


export default function RefreshError({ message, onRetry, loading = false }) {
  if (!message) return null
  return (
    <InlineAlert type="error">
      <span>The latest data could not be loaded. Displayed data may be out of date. {message}</span>
      <button className="button subtle" type="button" onClick={onRetry} disabled={loading}>
        Refresh data
      </button>
    </InlineAlert>
  )
}
