import { Outlet } from 'react-router-dom'
import { BookOpen, CalendarCheck, ClipboardList, GraduationCap } from 'lucide-react'
import Brand from '../components/shared/Brand'

export default function AuthLayout() {
  return <main className="auth-layout">
    <aside className="auth-brand">
      <Brand />
      <div className="auth-illustration" aria-hidden="true">
        <div className="orbit orbit-one"></div><div className="orbit orbit-two"></div>
        <div className="art-main"><GraduationCap size={80} strokeWidth={1.2} /></div>
        <div className="art-icon art-book"><BookOpen size={26} /></div>
        <div className="art-icon art-calendar"><CalendarCheck size={25} /></div>
        <div className="art-icon art-clipboard"><ClipboardList size={26} /></div>
      </div>
      <div className="auth-intro"><h2>School management portal</h2><p>Access student records, attendance, exams, fees and school notices.</p></div>
    </aside>
    <section className="auth-content"><Outlet /></section>
  </main>
}
