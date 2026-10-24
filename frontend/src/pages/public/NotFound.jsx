import { FiArrowLeft, FiCompass } from 'react-icons/fi'
import { Link } from 'react-router-dom'

export default function NotFound() {
  return (
    <div className="not-found">
      <span>404</span>
      <div className="club-monogram">
        <FiCompass />
      </div>
      <h1>That play went out of bounds.</h1>
      <p>The page you requested does not exist or has moved.</p>
      <Link className="button primary" to="/">
        <FiArrowLeft /> Return home
      </Link>
    </div>
  )
}
