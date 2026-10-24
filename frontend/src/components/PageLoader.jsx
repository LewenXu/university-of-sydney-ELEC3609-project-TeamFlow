export default function PageLoader({ label = 'Loading TeamFlow' }) {
  return (
    <div className="page-loader" role="status" aria-live="polite">
      <span className="loader-mark">
        <i />
        <i />
        <i />
      </span>
      <span>{label}</span>
    </div>
  )
}
