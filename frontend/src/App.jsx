import { lazy } from 'react'
import RoutePage from './components/RoutePage.jsx'
import { Navigate, Route, Routes } from 'react-router-dom'
import AdminShell from './components/AdminShell.jsx'
import ManagerShell from './components/ManagerShell.jsx'
import PublicLayout from './components/PublicLayout.jsx'
import { RequireAdmin, RequireManager, RequireSupporter } from './components/RouteGuards.jsx'

const AdminAnnouncements = lazy(() => import('./pages/admin/AdminAnnouncements.jsx'))
const AdminAudit = lazy(() => import('./pages/admin/AdminAudit.jsx'))
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard.jsx'))
const AdminLogin = lazy(() => import('./pages/admin/AdminLogin.jsx'))
const AdminPlayers = lazy(() => import('./pages/admin/AdminPlayers.jsx'))
const AdminTeams = lazy(() => import('./pages/admin/AdminTeams.jsx'))
const AdminUsers = lazy(() => import('./pages/admin/AdminUsers.jsx'))
const ManagerDashboard = lazy(() => import('./pages/manager/ManagerDashboard.jsx'))
const RosterManagement = lazy(() => import('./pages/manager/RosterManagement.jsx'))
const TeamAssignment = lazy(() => import('./pages/manager/TeamAssignment.jsx'))
const ExploreTeams = lazy(() => import('./pages/public/ExploreTeams.jsx'))
const Home = lazy(() => import('./pages/public/Home.jsx'))
const Login = lazy(() => import('./pages/public/Login.jsx'))
const NotFound = lazy(() => import('./pages/public/NotFound.jsx'))
const Profile = lazy(() => import('./pages/public/Profile.jsx'))
const Register = lazy(() => import('./pages/public/Register.jsx'))
const TeamDetail = lazy(() => import('./pages/public/TeamDetail.jsx'))
const UserDashboard = lazy(() => import('./pages/public/UserDashboard.jsx'))

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route
          index
          element={
            <RoutePage>
              <Home />
            </RoutePage>
          }
        />
        <Route
          path="teams"
          element={
            <RoutePage>
              <ExploreTeams />
            </RoutePage>
          }
        />
        <Route
          path="teams/:slug"
          element={
            <RoutePage>
              <TeamDetail />
            </RoutePage>
          }
        />
        <Route
          path="login"
          element={
            <RoutePage>
              <Login />
            </RoutePage>
          }
        />
        <Route
          path="register"
          element={
            <RoutePage>
              <Register />
            </RoutePage>
          }
        />
        <Route
          path="dashboard"
          element={
            <RequireSupporter>
              <RoutePage>
                <UserDashboard />
              </RoutePage>
            </RequireSupporter>
          }
        />
        <Route
          path="profile"
          element={
            <RequireSupporter>
              <RoutePage>
                <Profile />
              </RoutePage>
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
        <Route
          index
          element={
            <RoutePage>
              <ManagerDashboard />
            </RoutePage>
          }
        />
        <Route
          path="roster"
          element={
            <RoutePage>
              <RosterManagement />
            </RoutePage>
          }
        />
        <Route
          path="assignment"
          element={
            <RoutePage>
              <TeamAssignment />
            </RoutePage>
          }
        />
      </Route>

      <Route
        path="control/login"
        element={
          <RoutePage>
            <AdminLogin />
          </RoutePage>
        }
      />
      <Route
        path="control"
        element={
          <RequireAdmin>
            <AdminShell />
          </RequireAdmin>
        }
      >
        <Route
          index
          element={
            <RoutePage>
              <AdminDashboard />
            </RoutePage>
          }
        />
        <Route
          path="teams"
          element={
            <RoutePage>
              <AdminTeams />
            </RoutePage>
          }
        />
        <Route
          path="players"
          element={
            <RoutePage>
              <AdminPlayers />
            </RoutePage>
          }
        />
        <Route
          path="users"
          element={
            <RoutePage>
              <AdminUsers />
            </RoutePage>
          }
        />
        <Route
          path="announcements"
          element={
            <RoutePage>
              <AdminAnnouncements />
            </RoutePage>
          }
        />
        <Route
          path="audit"
          element={
            <RoutePage>
              <AdminAudit />
            </RoutePage>
          }
        />
      </Route>

      <Route
        path="404"
        element={
          <RoutePage>
            <NotFound />
          </RoutePage>
        }
      />
      <Route
        path="*"
        element={
          <RoutePage>
            <NotFound />
          </RoutePage>
        }
      />
    </Routes>
  )
}
