import { Navigate, Route, Routes } from 'react-router-dom'
import AdminShell from './components/AdminShell.jsx'
import ManagerShell from './components/ManagerShell.jsx'
import PublicLayout from './components/PublicLayout.jsx'
import { RequireAdmin, RequireManager, RequireSupporter } from './components/RouteGuards.jsx'
import AdminAnnouncements from './pages/admin/AdminAnnouncements.jsx'
import AdminAudit from './pages/admin/AdminAudit.jsx'
import AdminDashboard from './pages/admin/AdminDashboard.jsx'
import AdminLogin from './pages/admin/AdminLogin.jsx'
import AdminPlayers from './pages/admin/AdminPlayers.jsx'
import AdminTeams from './pages/admin/AdminTeams.jsx'
import AdminUsers from './pages/admin/AdminUsers.jsx'
import ManagerDashboard from './pages/manager/ManagerDashboard.jsx'
import RosterManagement from './pages/manager/RosterManagement.jsx'
import TeamAssignment from './pages/manager/TeamAssignment.jsx'
import ExploreTeams from './pages/public/ExploreTeams.jsx'
import Home from './pages/public/Home.jsx'
import Login from './pages/public/Login.jsx'
import NotFound from './pages/public/NotFound.jsx'
import Profile from './pages/public/Profile.jsx'
import Register from './pages/public/Register.jsx'
import TeamDetail from './pages/public/TeamDetail.jsx'
import UserDashboard from './pages/public/UserDashboard.jsx'

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route index element={<Home />} />
        <Route path="teams" element={<ExploreTeams />} />
        <Route path="teams/:slug" element={<TeamDetail />} />
        <Route path="login" element={<Login />} />
        <Route path="register" element={<Register />} />
        <Route
          path="dashboard"
          element={
            <RequireSupporter>
              <UserDashboard />
            </RequireSupporter>
          }
        />
        <Route
          path="profile"
          element={
            <RequireSupporter>
              <Profile />
            </RequireSupporter>
          }
        />
      </Route>

      <Route
        path="manager"
        element={
          <RequireManager>
            <ManagerShell />
          </RequireManager>
        }
      >
        <Route index element={<ManagerDashboard />} />
        <Route path="roster" element={<RosterManagement />} />
        <Route path="assignment" element={<TeamAssignment />} />
      </Route>

      <Route path="control/login" element={<AdminLogin />} />
      <Route
        path="control"
        element={
          <RequireAdmin>
            <AdminShell />
          </RequireAdmin>
        }
      >
        <Route index element={<AdminDashboard />} />
        <Route path="teams" element={<AdminTeams />} />
        <Route path="players" element={<AdminPlayers />} />
        <Route path="users" element={<AdminUsers />} />
        <Route path="announcements" element={<AdminAnnouncements />} />
        <Route path="audit" element={<AdminAudit />} />
      </Route>

      <Route path="404" element={<NotFound />} />
      <Route path="*" element={<NotFound />} />
    </Routes>
  )
}
