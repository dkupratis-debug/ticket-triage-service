import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, fetchMe, loginRequest } from './api.ts'
import type { User } from './types.ts'

const STORAGE_KEY = 'ticket_triage_token'

type AuthValue = {
  token: string | null
  user: User | null
  ready: boolean
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [token, setToken] = useState<string | null>(() => sessionStorage.getItem(STORAGE_KEY))
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(token === null)

  useEffect(() => {
    if (token === null) {
      return
    }
    let cancelled = false
    fetchMe(token, () => {
      sessionStorage.removeItem(STORAGE_KEY)
      setToken(null)
    })
      .then((me) => {
        if (!cancelled) {
          setUser(me)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled && error instanceof ApiError && error.status === 401) {
          sessionStorage.removeItem(STORAGE_KEY)
          setToken(null)
          setUser(null)
        }
      })
      .finally(() => {
        if (!cancelled) {
          setReady(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [token])

  const logout = useCallback(() => {
    sessionStorage.removeItem(STORAGE_KEY)
    setToken(null)
    setUser(null)
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const next = await loginRequest(email, password)
    sessionStorage.setItem(STORAGE_KEY, next)
    setReady(false)
    setToken(next)
  }, [])

  const value = useMemo<AuthValue>(
    () => ({ token, user, ready, login, logout }),
    [token, user, ready, login, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// The hook shares this module with the provider so the context object stays private.
// eslint-disable-next-line react-refresh/only-export-components
export function useAuth(): AuthValue {
  const value = useContext(AuthContext)
  if (value === null) {
    throw new Error('useAuth must be used within AuthProvider')
  }
  return value
}
