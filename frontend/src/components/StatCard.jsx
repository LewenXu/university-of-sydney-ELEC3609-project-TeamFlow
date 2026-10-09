export default function StatCard({ icon, label, value, hint, tone = 'blue' }) {
  return (
    <article className={`stat-card tone-${tone}`}>
      <span className="stat-icon">{icon}</span>
      <div>
        <p>{label}</p>
        <strong>{value ?? '—'}</strong>
        {hint && <small>{hint}</small>}
      </div>
    </article>
  )
}
