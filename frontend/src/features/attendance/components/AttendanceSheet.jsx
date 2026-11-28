import { useEffect, useState } from 'react'
import { CalendarCheck, Check } from 'lucide-react'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import { schoolDate } from '../../../components/shared/format'
import { attendanceOptions } from '../../../pages/attendance/AttendancePage'
import { listAttendance, listRoster, listSections, saveAttendance } from '../../../services/api/attendance.api'

export default function AttendanceSheet() {
  const [sections, setSections] = useState(null)
  const [section, setSection] = useState('')
  const [date, setDate] = useState(schoolDate)
  const [revision, reload] = useState(0)
  const [error, setError] = useState('')
  const [sheet, setSheet] = useState(null)
  const [values, setValues] = useState({})
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    listSections(controller.signal).then(rows => {
      if (!controller.signal.aborted) setSections(rows)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [revision])

  useEffect(() => {
    setSheet(null)
    setSaved(false)
    if (!section || !date) return
    setError('')
    const controller = new AbortController()
    Promise.all([listRoster(section, controller.signal), listAttendance(section, date, controller.signal)])
      .then(([roster, records]) => {
        if (controller.signal.aborted) return
        setValues(Object.fromEntries(records.map(row => [row.enrollment, row.status])))
        setSheet(roster.filter(row => row.joined_on <= date))
      }).catch(failure => {
        if (!controller.signal.aborted) setError(failure.message)
      })
    return () => controller.abort()
  }, [section, date, revision])

  async function submit(event) {
    event.preventDefault()
    setError('')
    setSaved(false)
    setPending(true)
    try {
      const entries = sheet.filter(row => values[row.id]).map(row => ({ enrollment: row.id, status: values[row.id] }))
      await saveAttendance({ section: Number(section), date, entries })
      setSaved(true)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setPending(false)
    }
  }

  return <form className="panel attendance-sheet" onSubmit={submit}>
    <div className="panel-heading"><div><h2>Class register</h2><p>Choose a section and mark each student's attendance.</p></div><CalendarCheck size={23} /></div>
    <div className="filters form-grid">
      <label>Section<select value={section} onChange={event => setSection(event.target.value)} disabled={!sections || pending}>
        <option value="">Select a section</option>
        {sections?.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
      </select></label>
      <label>Date<input type="date" value={date} required max={schoolDate()} disabled={pending} onChange={event => setDate(event.target.value)} /></label>
    </div>
    {error && <Feedback message={error} action={!sheet ? () => reload(value => value + 1) : undefined} />}
    {(!sections || section && date && !sheet) && !error && <Loading />}
    {sections?.length === 0 && <div className="empty">No sections available.</div>}
    {sheet?.length === 0 && <div className="empty">No active enrollments on this date.</div>}
    {sheet?.length > 0 && <>
      <div className="sheet-toolbar"><span>{sheet.length} enrolled</span><button className="button secondary" type="button" disabled={pending}
        onClick={() => { setSaved(false); setValues(Object.fromEntries(sheet.map(row => [row.id, 'present']))) }}>Mark all present</button></div>
      <div className="table-scroll"><table><thead><tr><th scope="col">Student</th><th scope="col">Status</th></tr></thead><tbody>
        {sheet.map(row => <tr key={row.id}><td>{row.student_name}</td><td><select aria-label={'Status for ' + row.student_name} value={values[row.id] ?? ''} disabled={pending}
          onChange={event => { setSaved(false); setValues(previous => ({ ...previous, [row.id]: event.target.value })) }}>
          <option value="" disabled>Select status</option>
          {attendanceOptions.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
        </select></td></tr>)}
      </tbody></table></div>
      <div className="sheet-toolbar">
        <span role="status">{saved && <><Check size={17} /> Attendance saved</>}</span>
        <button className="button primary" disabled={pending || !sheet.some(row => values[row.id])}>{pending ? 'Saving…' : 'Save attendance'}</button>
      </div>
    </>}
  </form>
}
