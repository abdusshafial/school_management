import { useState } from 'react'
import { Eye, EyeOff } from 'lucide-react'
import { Navigate, useLocation } from 'react-router-dom'
import { Feedback, Loading } from '../../components/shared/Feedback'
import { useAuth } from '../../context/AuthProvider'

export default function LoginPage() {
  const auth = useAuth()
  const location = useLocation()
  const [visible, setVisible] = useState(false)
  const [capsLock, setCapsLock] = useState(false)
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const destination = location.state?.from
  if (auth.phase === 'authenticated') return <Navigate to={destination ?? '/'} replace />
  if (auth.phase === 'loading') return <Loading label="Checking your session…" />
  if (auth.phase === 'unavailable') return <Feedback message={auth.message} action={() => auth.restore()} />

  async function submit(event) {
    event.preventDefault()
    if (pending) return
    const { username, password } = Object.fromEntries(new FormData(event.currentTarget))
    if (!username.trim()) {
      setError('Enter your username.')
      return
    }
    setPending(true)
    setError('')
    try {
      await auth.signIn({ username: username.trim(), password })
    } catch (failure) {
      setError(failure.status === 401 ? 'Check your username and password.' : failure.message)
    } finally {
      setPending(false)
    }
  }

  return <div className="auth-form">
    <div className="auth-form-heading">
      <span className="auth-eyebrow">WELCOME BACK</span>
      <h1>Sign in</h1>
      <p>Use the account provided by your school to continue.</p>
    </div>
    <form onSubmit={submit}>
      <label htmlFor="login-username">Username<input id="login-username" name="username" autoComplete="username" autoCapitalize="none" autoFocus spellCheck={false}
        autoCorrect="off" required disabled={pending} /></label>
      <label htmlFor="login-password">Password<span className="password-field">
        <input id="login-password" name="password" type={visible ? 'text' : 'password'} autoComplete="current-password" required disabled={pending}
          aria-describedby={capsLock ? 'caps-lock-hint' : undefined}
          onKeyDown={event => setCapsLock(event.getModifierState('CapsLock'))}
          onKeyUp={event => setCapsLock(event.getModifierState('CapsLock'))}
          onBlur={() => setCapsLock(false)} />
        <button type="button" className="icon-button" aria-label={visible ? 'Hide password' : 'Show password'} aria-pressed={visible} onClick={() => setVisible(!visible)}>{visible ? <EyeOff size={18} /> : <Eye size={18} />}</button>
      </span>{capsLock && <small id="caps-lock-hint" role="status">Caps Lock is on.</small>}</label>
      {error && <Feedback message={error} />}
      <button className="button primary" disabled={pending}>{pending ? 'Signing in…' : 'Sign in'}</button>
    </form>
  </div>
}
