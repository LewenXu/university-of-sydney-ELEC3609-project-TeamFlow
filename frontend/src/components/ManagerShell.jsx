import { FiArrowLeft, FiGrid, FiRepeat, FiUsers } from 'react-icons/fi'
import { Link, NavLink, Outlet } from 'react-router-dom'

export default function ManagerShell() {
  return (
    <div className="manager-shell">
      <aside className="manager-sidebar">
        <Link to="/" className="brand inverse">
          <span className="brand-mark">
            <i />
            <i />
            <i />
          </span>
          <span>
            <strong>TeamFlow</strong>
            <small>Manager workspace</small>
          </span>
        </Link>
        <nav>
          <NavLink to="/manager" end>
            <FiGrid /> Overview
          </NavLink>
          <NavLink to="/manager/roster">
            <FiUsers /> Roster & lineup
          </NavLink>
          <NavLink to="/manager/assignment">
            <FiRepeat /> Team assignment
          </NavLink>
        </nav>
        <Link to="/" className="manager-back">
          <FiArrowLeft /> Back to supporter site
        </Link>
      </aside>
      <section className="manager-content">
        <Outlet />
      </section>
    </div>
  )
}
