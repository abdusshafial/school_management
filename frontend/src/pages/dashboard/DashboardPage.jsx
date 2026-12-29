import { useEffect, useState } from 'react'
import { Bell, CalendarDays } from 'lucide-react'
import { Link } from 'react-router-dom'
import Dialog from '../../components/ui/Dialog'
import { Feedback, Loading } from '../../components/shared/Feedback'
import { dateLabel, schoolDate } from '../../components/shared/format'
import { useAuth } from '../../context/AuthProvider'
import { navigation } from '../../routes/navigation'
import { listRecords } from '../../services/api/client'

const metricPaths = {
  '/academic': ['academic/sections/', 'Sections'],
  '/students': ['students/', 'Students'],
  '/attendance': ['attendance/records/', 'Attendance records'],
  '/exams': ['exams/schedule/', 'Scheduled exams'],
  '/fees': ['fees/invoices/', 'Invoices'],
}

export default function DashboardPage() {
  const { user } = useAuth()
  const [data, setData] = useState(null)
  const [notice, setNotice] = useState(null)
  const [attempt, retry] = useState(0)
  const shortcuts = navigation.filter(item => item.to !== '/' && (!item.roles || item.roles.includes(user.role)))
  const metrics = shortcuts.filter(item => metricPaths[item.to])

  useEffect(() => {
    const controller = new AbortController()
    setData(null)
    const applicable = navigation.filter(item => metricPaths[item.to] && item.roles.includes(user.role))
    Promise.all([
      Promise.allSettled(applicable.map(item => listRecords(metricPaths[item.to][0], { page_size: 1 }, controller.signal))),
      Promise.allSettled([listRecords('communication/notices/', { page_size: 4, published: true }, controller.signal)]),
    ]).then(([summary, [notices]]) => {
      if (controller.signal.aborted) return
      setData({
        counts: Object.fromEntries(summary.map((result, index) => [applicable[index].to, result.value?.count])),
        notices: notices.value?.results,
        error: notices.status === 'rejected' || summary.some(result => result.status === 'rejected'),
      })
    })
    return () => controller.abort()
  }, [user.role, attempt])

  return <>
    <section className="welcome">
      <div><p className="welcome-date"><CalendarDays size={17} />{dateLabel(schoolDate())}</p><h1>Welcome, {user.full_name}</h1></div>
    </section>
    {data?.error && <Feedback message="Some dashboard data could not be loaded." action={() => retry(value => value + 1)} />}
    {metrics.length > 0 && <section className="metric-grid" aria-label="School activity">
      {metrics.map(({ to, icon: Icon }) => <Link to={to} className="panel metric" key={to}>
        <span className="metric-icon"><Icon size={20} /></span>
        <span className="metric-label">{metricPaths[to][1]}</span>
        <strong aria-label={data ? `${metricPaths[to][1]}: ${data.counts[to]?.toLocaleString() ?? 'Unavailable'}` : `Loading ${metricPaths[to][1].toLowerCase()}`}>
          {data ? data.counts[to]?.toLocaleString() ?? '\u2014' : <span aria-hidden="true">{"\u2026"}</span>}
        </strong>
      </Link>)}
    </section>}
    <div className="dashboard-grid">
      <section className="panel dashboard-notices">
        <div className="panel-heading"><h2><Bell size={20} />Recent notices</h2><Link className="text-link" to="/communication">View all</Link></div>
        {!data ? <Loading label="Loading notices…" /> : !data.notices ? <div className="empty">Notices are temporarily unavailable.</div> :
          data.notices.length === 0 ? <div className="empty"><Bell size={23} />No notices to show.</div> :
            <ul className="activity-list">{data.notices.map(item => <li key={item.id}>
              <div><button className="text-link notice-link" onClick={() => setNotice(item)}>{item.title}</button><small>{dateLabel(item.created_at)}</small></div>
            </li>)}</ul>}
      </section>
      <section className="panel">
        <div className="panel-heading"><h2>Quick access</h2></div>
        <nav className="quick-links" aria-label="Quick access">{shortcuts.map(({ to, label, icon: Icon }) => <Link key={to} to={to}><Icon size={19} />{label}</Link>)}</nav>
      </section>
    </div>
    {notice && <Dialog title={notice.title} close={() => setNotice(null)}><div className="notice-content">{notice.body}</div></Dialog>}
  </>
}
