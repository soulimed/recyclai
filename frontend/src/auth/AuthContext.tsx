import {
  createContext,
  useCallback,
  useContext,
  useMemo,
  useState,
  type ReactNode,
} from 'react'

import { API_BASE } from '../api/client'

export type AuthUser = {
  id: string
  email: string
  full_name: string | null
  role: string
  is_active: boolean
}

type AuthState = {
  user: AuthUser | null
  accessToken: string | null
  refreshToken: string | null
  login: (email: string, password: string) => Promise<void>
  bootstrap: (email: string, password: string, fullName?: string) => Promise<void>
  logout: () => Promise<void>
  authFetch: (input: string, init?: RequestInit) => Promise<Response>
}

const STORAGE_KEY = 'recyclai.auth'

type Stored = {
  user: AuthUser
  accessToken: string
  refreshToken: string
}

const AuthContext = createContext<AuthState | null>(null)

function loadStored(): Stored | null {
  try {
    const raw = localStorage.getItem(STORAGE_KEY)
    if (!raw) return null
    return JSON.parse(raw) as Stored
  } catch {
    return null
  }
}

function saveStored(value: Stored | null) {
  if (!value) localStorage.removeItem(STORAGE_KEY)
  else localStorage.setItem(STORAGE_KEY, JSON.stringify(value))
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const initial = loadStored()
  const [user, setUser] = useState<AuthUser | null>(initial?.user ?? null)
  const [accessToken, setAccessToken] = useState<string | null>(initial?.accessToken ?? null)
  const [refreshToken, setRefreshToken] = useState<string | null>(initial?.refreshToken ?? null)

  const persist = useCallback((next: Stored | null) => {
    saveStored(next)
    setUser(next?.user ?? null)
    setAccessToken(next?.accessToken ?? null)
    setRefreshToken(next?.refreshToken ?? null)
  }, [])

  const applyTokenResponse = useCallback(
    async (response: Response) => {
      if (!response.ok) {
        let detail = response.statusText
        try {
          const body = await response.json()
          detail = body.detail ?? detail
        } catch {
          /* ignore */
        }
        throw new Error(typeof detail === 'string' ? detail : 'Authentication failed')
      }
      const body = await response.json()
      persist({
        user: body.user,
        accessToken: body.access_token,
        refreshToken: body.refresh_token,
      })
    },
    [persist],
  )

  const login = useCallback(
    async (email: string, password: string) => {
      const response = await fetch(`${API_BASE}/api/v1/auth/login`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password }),
      })
      await applyTokenResponse(response)
    },
    [applyTokenResponse],
  )

  const bootstrap = useCallback(
    async (email: string, password: string, fullName?: string) => {
      const response = await fetch(`${API_BASE}/api/v1/auth/bootstrap`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, full_name: fullName }),
      })
      await applyTokenResponse(response)
    },
    [applyTokenResponse],
  )

  const logout = useCallback(async () => {
    try {
      await fetch(`${API_BASE}/api/v1/auth/logout`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: refreshToken }),
      })
    } finally {
      persist(null)
    }
  }, [persist, refreshToken])

  const authFetch = useCallback(
    async (input: string, init: RequestInit = {}) => {
      const headers = new Headers(init.headers || {})
      if (accessToken) headers.set('Authorization', `Bearer ${accessToken}`)
      let response = await fetch(input, { ...init, headers })
      if (response.status === 401 && refreshToken) {
        const refreshed = await fetch(`${API_BASE}/api/v1/auth/refresh`, {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ refresh_token: refreshToken }),
        })
        if (refreshed.ok) {
          const body = await refreshed.json()
          persist({
            user: body.user,
            accessToken: body.access_token,
            refreshToken: body.refresh_token,
          })
          headers.set('Authorization', `Bearer ${body.access_token}`)
          response = await fetch(input, { ...init, headers })
        } else {
          persist(null)
        }
      }
      return response
    },
    [accessToken, persist, refreshToken],
  )

  const value = useMemo(
    () => ({ user, accessToken, refreshToken, login, bootstrap, logout, authFetch }),
    [user, accessToken, refreshToken, login, bootstrap, logout, authFetch],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used within AuthProvider')
  return ctx
}
