import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { currentUser, login, logout, refreshAccess } from '../services/api/auth.api'
import { subscribeToSessionEnd } from '../services/api/client'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const [session, setSession] = useState({ phase: 'loading' })

  const restore = useCallback(async (active = () => true) => {
    setSession({ phase: 'loading' })
    try {
      await refreshAccess()
      const user = await currentUser()
      if (active()) setSession({ phase: 'authenticated', user })
    } catch (error) {
      if (active()) setSession(error.status === 401
        ? { phase: 'anonymous' }
        : { phase: 'unavailable', message: error.message })
    }
  }, [])

  useEffect(() => {
    let mounted = true
    const unsubscribe = subscribeToSessionEnd(() => {
      if (mounted) setSession({ phase: 'anonymous' })
    })
    restore(() => mounted)
    return () => {
      mounted = false
      unsubscribe()
    }
  }, [restore])

  async function signIn(credentials) {
    await login(credentials)
    try {
      setSession({ phase: 'authenticated', user: await currentUser() })
    } catch (error) {
      if (error.status !== 401) setSession({ phase: 'unavailable', message: error.message })
      throw error
    }
  }

  return <AuthContext.Provider value={{ ...session, restore, signIn, signOut: logout }}>{children}</AuthContext.Provider>
}

export function useAuth() {
  return useContext(AuthContext)
}
