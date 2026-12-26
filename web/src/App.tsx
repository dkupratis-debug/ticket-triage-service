import type { ReactNode } from 'react'
import { BrowserRouter, Link, Navigate, Route, Routes, useLocation } from 'react-router'
import { AuthProvider, useAuth } from './auth.tsx'
import { routerBasename } from './basename.ts'
import { LoginPage } from './pages/LoginPage.tsx'
import { NewTicketPage } from './pages/NewTicketPage.tsx'
import { TicketDetailPage } from './pages/TicketDetailPage.tsx'
import { TicketListPage } from './pages/TicketListPage.tsx'
import { UsersPage } from './pages/UsersPage.tsx'
import { WalkthroughPage } from './pages/WalkthroughPage.tsx'

export function App() {
  return (
    <BrowserRouter basename={routerBasename(import.meta.env.BASE_URL)}>
      <AppRoutes />
    </BrowserRouter>
  )
}

export function AppRoutes() {
  const { pathname, search } = useLocation()
  if (pathname === '/' && new URLSearchParams(search).get('walkthrough') === '1') {
    return <WalkthroughPage />
  }

  return (
    <AuthProvider>
      <AccountRoutes />
    </AuthProvider>
  )
}

function AccountRoutes() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route
        path="/"
        element={
          <RequireAuth>
            <Shell>
              <TicketListPage />
            </Shell>
          </RequireAuth>
        }
      />
      <Route
        path="/tickets/new"
        element={
          <RequireAuth>
            <Shell>
              <NewTicketPage />
            </Shell>
          </RequireAuth>
        }
      />
      <Route
        path="/tickets/:id"
        element={
          <RequireAuth>
            <Shell>
              <TicketDetailPage />
            </Shell>
          </RequireAuth>
        }
      />
      <Route
        path="/users"
        element={
          <RequireAuth>
            <RequireAdmin>
              <Shell>
                <UsersPage />
              </Shell>
            </RequireAdmin>
          </RequireAuth>
        }
      />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  )
}

function RequireAuth({ children }: { children: ReactNode }) {
  const { token, ready, error, retry, logout } = useAuth()
  const location = useLocation()
  if (!ready) {
    return <p className="muted">Loading…</p>
  }
  if (token === null) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
  }
  if (error !== null) {
    return <main className="login">
      <section className="card">
        <h1>Check your session</h1>
        <p role="alert">{error}</p>
        <button type="button" onClick={retry}>Retry session check</button>
        <button type="button" className="button-quiet" onClick={logout}>Log out</button>
      </section>
    </main>
  }
  return children
}

function RequireAdmin({ children }: { children: ReactNode }) {
  const { user } = useAuth()
  if (user === null) {
    return <p className="muted">Loading…</p>
  }
  if (user.role !== 'admin') {
    return <Navigate to="/" replace />
  }
  return children
}

function Shell({ children }: { children: ReactNode }) {
  const { user, logout } = useAuth()
  return (
    <div className="shell">
      <header className="topbar">
        <Link className="brand" to="/">
          Ticket triage
        </Link>
        <nav>
          <Link to="/">Tickets</Link>
          <Link to="/tickets/new">New ticket</Link>
          {user?.role === 'admin' ? <Link to="/users">Users</Link> : null}
        </nav>
        <p className="who">
          {user ? (
            <>
              {user.email} <span className="role">{user.role}</span>
            </>
          ) : null}
          <button type="button" className="button-quiet" onClick={logout}>
            Log out
          </button>
        </p>
      </header>
      <main>{children}</main>
    </div>
  )
}
