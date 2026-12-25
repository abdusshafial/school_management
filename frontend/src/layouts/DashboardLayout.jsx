import { useEffect, useRef, useState } from 'react'
import { LogOut, Menu, X } from 'lucide-react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'
import Brand from '../components/shared/Brand'
import { Feedback } from '../components/shared/Feedback'
import { useAuth } from '../context/AuthProvider'
import { accountRoleLabels, navigation } from '../routes/navigation'

export default function DashboardLayout() {
  const { user, signOut } = useAuth()
  const [menu, setMenu] = useState(false)
  const menuButton = useRef(null)
  useEffect(() => {
    if (!menu) return
    function closeOnEscape(event) {
      if (event.key === 'Escape') {
        setMenu(false)
        menuButton.current?.focus()
      }
    }
    window.addEventListener('keydown', closeOnEscape)
    return () => window.removeEventListener('keydown', closeOnEscape)
  }, [menu])
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const location = useLocation()
  useEffect(() => {
    setMenu(false)
  }, [location.pathname])
  const name = navigation.find(item => item.to !== '/' && location.pathname.startsWith(item.to))?.label ?? 'Dashboard'

  async function endSession() {
    setPending(true)
    setError('')
    try {
      await signOut()
    } catch (failure) {
      setError(failure.message)
    } finally {
      setPending(false)
    }
  }

  return <div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside id="sidebar-navigation" className={'sidebar' + (menu ? ' sidebar-open' : '')}>
      <Link to="/" onClick={() => setMenu(false)}><Brand /></Link>
      <nav aria-label="Main navigation">
        {navigation.filter(item => !item.roles || item.roles.includes(user.role)).map(({ to, label, icon: Icon }) =>
          <NavLink key={to} to={to} end={to === '/'} onClick={() => setMenu(false)}><Icon size={19} />{label}</NavLink>
        )}
      </nav>
      <button className="sidebar-logout" onClick={endSession} disabled={pending}><LogOut size={19} />{pending ? 'Signing out…' : 'Sign out'}</button>
    </aside>
    {menu && <button className="mobile-overlay" aria-label="Close navigation" onClick={() => setMenu(false)} />}
    <div className="main-shell">
      <header className="topbar">
        <div className="topbar-start">
          <button ref={menuButton} className="icon-button mobile-menu" aria-label={menu ? 'Close menu' : 'Open menu'} aria-expanded={menu} aria-controls="sidebar-navigation" onClick={() => setMenu(!menu)}>{menu ? <X size={22} /> : <Menu size={22} />}</button>
          <span>{name}</span>
        </div>
        <div className="topbar-profile">
          <div className="avatar" aria-hidden="true">{user.full_name.trim().slice(0, 1).toUpperCase()}</div>
          <div><strong>{user.full_name}</strong><small>{accountRoleLabels[user.account_role ?? user.role]}</small></div>
        </div>
      </header>
      <main id="main-content" className="main-content" tabIndex={-1}>
        {error && <Feedback message={error} />}
        <Outlet />
      </main>
    </div>
  </div>
}
