import { useState } from 'react'
import {
  FiGrid,
  FiLogIn,
  FiMenu,
  FiShield,
  FiUser,
  FiUsers,
  FiX,
} from 'react-icons/fi'
import {
  Link,
  NavLink,
  Outlet,
  useNavigate,
} from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import InlineAlert from './InlineAlert.jsx'


export default function PublicLayout() {
  const [menuOpen, setMenuOpen] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const { user, logout } = useAuth()
  const navigate = useNavigate()

  const signOut = async () => {
    if (loggingOut) return

    setLoggingOut(true)
    setLogoutError('')

    try {
      await logout()
      setMenuOpen(false)
      navigate('/')
    } catch {
      setLogoutError(
        'Sign out could not be confirmed. Your session may still be active. Please try again.',
      )
    } finally {
      setLoggingOut(false)
    }
  }

  return (
    <div className="site-shell">
      <header className="site-header">
        <Link
          to="/"
          className="brand"
          onClick={() => setMenuOpen(false)}
        >
          <span className="brand-mark">
            <i />
            <i />
            <i />
          </span>
          <span>
            <strong>TeamFlow</strong>
            <small>League operations</small>
          </span>
        </Link>

        <button
          className="menu-toggle"
          onClick={() => setMenuOpen((value) => !value)}
          aria-label="Toggle navigation"
        >
          {menuOpen ? <FiX /> : <FiMenu />}
        </button>

        <nav className={menuOpen ? 'site-nav open' : 'site-nav'}>
          <NavLink
            to="/teams"
            onClick={() => setMenuOpen(false)}
          >
            <FiUsers />
            Explore teams
          </NavLink>

          {user?.role === 'USER' && (
            <NavLink
              to="/dashboard"
              onClick={() => setMenuOpen(false)}
            >
              <FiGrid />
              My dashboard
            </NavLink>
          )}

          {user?.role === 'MANAGER' && (
            <NavLink
              to="/manager"
              onClick={() => setMenuOpen(false)}
            >
              <FiShield />
              Manager workspace
            </NavLink>
          )}

          {user?.role === 'ADMIN' && (
            <NavLink
              to="/control"
              onClick={() => setMenuOpen(false)}
            >
              <FiShield />
              Control panel
            </NavLink>
          )}

          {user ? (
            <div className="nav-user">
              <span
                className="avatar small"
                style={{ '--avatar': user.avatar_color }}
              >
                {user.display_name.slice(0, 2).toUpperCase()}
              </span>

              <span>
                <strong>{user.display_name}</strong>
                <small>{user.role.toLowerCase()}</small>
              </span>

              <button
                className="text-button"
                onClick={signOut}
                disabled={loggingOut}
                aria-busy={loggingOut}
              >
                {loggingOut ? 'Signing out…' : 'Sign out'}
              </button>
            </div>
          ) : (
            <div className="nav-actions">
              <Link className="button ghost" to="/login">
                <FiLogIn />
                Sign in
              </Link>

              <Link className="button primary" to="/register">
                <FiUser />
                Join TeamFlow
              </Link>
            </div>
          )}
        </nav>
      </header>

      <main>
        {logoutError && (
          <InlineAlert
            type="error"
            onClose={() => setLogoutError('')}
          >
            {logoutError}
          </InlineAlert>
        )}

        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="brand footer-brand">
          <span className="brand-mark">
            <i />
            <i />
            <i />
          </span>
          <span>
            <strong>TeamFlow</strong>
            <small>One league. Every connection.</small>
          </span>
        </div>

        <div className="footer-links">
          <Link to="/teams">Teams</Link>

          <a
            href="/services/league.xml"
            target="_blank"
            rel="noreferrer"
          >
            XML service
          </a>

          <a
            href="/services/league.soap"
            target="_blank"
            rel="noreferrer"
          >
            SOAP service
          </a>

          <Link to="/control/login">Administration</Link>
        </div>

        <p>
          © 2026 TeamFlow · Built for transparent, secure league operations.
        </p>
      </footer>
    </div>
  )
}