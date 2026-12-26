import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, fetchMe, loginRequest } from './api.ts'
import type { User } from './types.ts'

const STORAGE_KEY = 'ticket_triage_token'

type Session = { token: string }

function readSession(): Session | null {
  try {
    const token = sessionStorage.getItem(STORAGE_KEY)
    return token ? { token } : null
  } catch {
    return null
  }
}

function persistSession(session: Session | null): void {
  try {
    if (session === null) sessionStorage.removeItem(STORAGE_KEY)
    else sessionStorage.setItem(STORAGE_KEY, session.token)
  } catch {
    // Browser storage is optional. Clearing memory must still work, even
    // though a denied removal can leave a previously persisted token behind.
  }
}

type AuthValue = {
  token: string | null
  user: User | null
  ready: boolean
  error: string | null
  retry: () => void
  login: (email: string, password: string) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(readSession)
  const activeSession = useRef(session)
  const loginGeneration = useRef(0)
  const token = session?.token ?? null
  const [user, setUser] = useState<User | null>(null)
  const [ready, setReady] = useState(token === null)
  const [error, setError] = useState<string | null>(null)
  const [attempt, setAttempt] = useState(0)

  useEffect(() => () => {
    // Leaving for the public walkthrough also abandons any pending login.
    // Do not let it overwrite storage owned by a later provider instance.
    loginGeneration.current += 1
  }, [])

  // Requests capture this session's callback. A late 401 can only invalidate
  // its own session, even if a later login happens to return the same token.
  const logout = useCallback(() => {
    if (activeSession.current !== session) return
    loginGeneration.current += 1
    activeSession.current = null
    setSession(null)
    setUser(null)
    setError(null)
    setReady(true)
    persistSession(null)
  }, [session])

  const retry = useCallback(() => {
    setError(null)
    setReady(false)
    setAttempt((value) => value + 1)
  }, [])

  useEffect(() => {
    if (session === null) {
      return
    }
    let cancelled = false
    fetchMe(session.token, () => {
      if (!cancelled) logout()
    })
      .then((me) => {
        if (!cancelled && activeSession.current === session) {
          setUser(me)
          setError(null)
        }
      })
      .catch((error: unknown) => {
        if (!cancelled && activeSession.current === session
            && !(error instanceof ApiError && error.status === 401)) {
          setError('Could not verify your session. Check your connection and try again.')
        }
      })
      .finally(() => {
        if (!cancelled && activeSession.current === session) {
          setReady(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [session, logout, attempt])

  const login = useCallback(async (email: string, password: string) => {
    const generation = ++loginGeneration.current
    const next = await loginRequest(email, password)
    if (generation !== loginGeneration.current) return
    const replacement = { token: next }
    activeSession.current = replacement
    setReady(false)
    setUser(null)
    setError(null)
    setSession(replacement)
    persistSession(replacement)
  }, [])

  const value = useMemo<AuthValue>(
    () => ({ token, user, ready, error, retry, login, logout }),
    [token, user, ready, error, retry, login, logout],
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
