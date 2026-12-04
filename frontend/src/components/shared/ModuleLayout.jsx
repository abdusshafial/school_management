import { NavLink, Outlet } from 'react-router-dom'
import PageHeader from './PageHeader'

export default function ModuleLayout({ title, description, tabs }) {
  return <>
    <PageHeader title={title} description={description} />
    {tabs && <nav className="tabs" aria-label={title}>{tabs.map(([route, label, { end = true } = {}]) => <NavLink key={route} end={end} to={route}>{label}</NavLink>)}</nav>}
    <Outlet />
  </>
}
