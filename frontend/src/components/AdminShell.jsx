import { useState } from 'react'
import {
  FiActivity,
  FiChevronLeft,
  FiGrid,
  FiLogOut,
  FiMenu,
  FiRadio,
  FiSettings,
  FiShield,
  FiUsers,
  FiUserCheck,
  FiX,
} from 'react-icons/fi'
import {
  NavLink,
  Outlet,
  useLocation,
  useNavigate,
} from 'react-router-dom'
import { useAuth } from './AuthContext.jsx'
import InlineAlert from './InlineAlert.jsx'


const navigation = [
  {
    to: '/control',
    end: true,
    icon: <FiGrid />,
    label: 'Overview',
  },
  {
    to: '/control/teams',
    icon: <FiShield />,
    label: 'Team management',
  },
  {
    to: '/control/players',
    icon: <FiUserCheck />,
    label: 'Player registry',
  },
  {
    to: '/control/users',
    icon: <FiUsers />,
    label: 'User accounts',
  },
  {
    to: '/control/announcements',
    icon: <FiRadio />,
    label: 'Announcements',
  },
  {
    to: '/control/audit',
    icon: <FiActivity />,
    label: 'Audit trail',
  },
]

const titleMap = {
  '/control': [
    'Operations overview',
    'Live platform health and activity',
  ],
  '/control/teams': [
    'Team management',
    'Clubs, status and manager ownership',
  ],
  '/control/players': [
    'Player registry',
    'Search, register and control roster status',
  ],
  '/control/users': [
    'User accounts',
    'Access, roles and account health',
  ],
  '/control/announcements': [
    'Announcements',
    'Publish updates to the supporter platform',
  ],
  '/control/audit': [
    'Audit trail',
    'Immutable record of privileged actions',
  ],
}

export default function AdminShell() {
  const [collapsed, setCollapsed] = useState(false)
  const [mobileOpen, setMobileOpen] = useState(false)
  const [loggingOut, setLoggingOut] = useState(false)
  const [logoutError, setLogoutError] = useState('')
  const { user, logout } = useAuth()
  const location = useLocation()
  const navigate = useNavigate()

  const title = titleMap[location.pathname] || [
    'Control panel',
    'TeamFlow administration',
  ]

  const today = new Intl.DateTimeFormat('en-AU', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  }).format(new Date()).toUpperCase()

  const signOut = async () => {
    if (loggingOut) return

    setLoggingOut(true)
    setLogoutError('')

    try {
      await logout()
      navigate('/control/login')
    } catch {
      setLogoutError(
        'Sign out could not be confirmed. Your session may still be active. Please try again.',
      )
    } finally {
      setLoggingOut(false)
    }
  }

  return (
    <div className={`admin-shell ${collapsed ? 'collapsed' : ''}`}>
      <aside
        className={`admin-sidebar ${mobileOpen ? 'mobile-open' : ''}`}
      >
        <div className="admin-brand">
          <span className="brand-mark">
            <i />
            <i />
            <i />
          </span>
          <span>
            <strong>TeamFlow</strong>
            <small>Administration</small>
          </span>
          <button
            onClick={() => setMobileOpen(false)}
            className="mobile-close"
            aria-label="Close menu"
          >
            <FiX />
          </button>
        </div>

        <div className="environment-pill">
          <span />
          Secure workspace
        </div>

        <nav>
          <small>OPERATIONS</small>

          {navigation.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              onClick={() => setMobileOpen(false)}
            >
              {item.icon}
              <span>{item.label}</span>
            </NavLink>
          ))}

          <small>SYSTEM</small>

          <a
            href="/api/health/"
            target="_blank"
            rel="noreferrer"
          >
            <FiSettings />
            <span>API health</span>
          </a>
        </nav>

        <div className="admin-profile">
          <span
            className="avatar"
            style={{ '--avatar': user.avatar_color }}
          >
            {user.display_name.slice(0, 2).toUpperCase()}
          </span>
          <span>
            <strong>{user.display_name}</strong>
            <small>League administrator</small>
          </span>
          <button
            onClick={signOut}
            disabled={loggingOut}
            aria-label={loggingOut ? 'Signing out' : 'Sign out'}
            aria-busy={loggingOut}
          >
            <FiLogOut />
          </button>
        </div>
      </aside>

      <section className="admin-workspace">
        <header className="admin-topbar">
          <button
            className="sidebar-toggle desktop"
            onClick={() => setCollapsed((value) => !value)}
            aria-label="Toggle sidebar"
          >
            <FiChevronLeft />
          </button>

          <button
            className="sidebar-toggle mobile"
            onClick={() => setMobileOpen(true)}
            aria-label="Open sidebar"
          >
            <FiMenu />
          </button>

          <div>
            <p>TeamFlow / Control panel</p>
            <h1>{title[0]}</h1>
            <span>{title[1]}</span>
          </div>

          <div className="topbar-actions">
            <span className="live-badge">
              <i />
              Role-secured session
            </span>
            <span className="topbar-date">{today}</span>
          </div>
        </header>

        <div className="admin-content">
          {logoutError && (
            <InlineAlert
              type="error"
              onClose={() => setLogoutError('')}
            >
              {logoutError}
            </InlineAlert>
          )}

          <Outlet />
        </div>
      </section>
    </div>
  )
}