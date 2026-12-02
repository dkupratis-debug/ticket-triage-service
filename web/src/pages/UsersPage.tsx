import { useEffect, useState } from 'react'
import { ApiError, listUsers } from '../api.ts'
import { useAuth } from '../auth.tsx'
import type { User } from '../types.ts'

export function UsersPage() {
  const { token, logout } = useAuth()
  const [users, setUsers] = useState<User[] | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (token === null) {
      return
    }
    let cancelled = false
    listUsers(token, logout)
      .then((rows) => {
        if (!cancelled) {
          setUsers(rows)
        }
      })
      .catch((caught: unknown) => {
        if (!cancelled && !(caught instanceof ApiError && caught.status === 401)) {
          setError(caught instanceof Error ? caught.message : 'Could not load users.')
        }
      })
    return () => {
      cancelled = true
    }
  }, [token, logout])

  return (
    <section>
      <h1>Users</h1>
      {error ? <p role="alert">{error}</p> : null}
      {users === null ? <p className="muted">Loading…</p> : null}
      {users ? (
        <table>
          <thead>
            <tr>
              <th>Email</th>
              <th>Role</th>
              <th>Active</th>
            </tr>
          </thead>
          <tbody>
            {users.map((user) => (
              <tr key={user.id}>
                <td>{user.email}</td>
                <td>{user.role}</td>
                <td>{user.is_active ? 'Yes' : 'No'}</td>
              </tr>
            ))}
          </tbody>
        </table>
      ) : null}
    </section>
  )
}
