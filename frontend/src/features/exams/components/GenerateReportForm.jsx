import { useState } from 'react'
import { useExamOptions } from '../useExamOptions'
import { useNavigate } from 'react-router-dom'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import { calculateReportCard, listExamEnrollments, listExamSections, listExamSessions } from '../../../services/api/exams.api'

export default function GenerateReportForm() {
  const navigate = useNavigate()
  const [session, selectSession] = useState(null)
  const [section, setSection] = useState('')
  const [enrollment, setEnrollment] = useState('')
  const [pending, setPending] = useState(false)
  const [saveError, setSaveError] = useState('')
  const sessions = useExamOptions(listExamSessions)
  const sections = useExamOptions(listExamSections, session)
  const enrollments = useExamOptions(listExamEnrollments, section)
  const failure = sessions.error ? sessions : sections.error ? sections : enrollments
  const loading = !failure.error && (
    !sessions.rows || (session && !sections.rows) || (section && !enrollments.rows)
  )
  const empty = sessions.rows?.length === 0 ? 'No exam sessions are available.' :
    sections.rows?.length === 0 ? 'No sections match this exam session.' :
    enrollments.rows?.length === 0 ? 'This section has no enrollments.' : ''

  async function submit(event) {
    event.preventDefault()
    if (pending || !session || !enrollment) return
    const publish = event.nativeEvent.submitter?.value === 'publish'
    if (publish) {
      const student = enrollments.rows?.find(row => String(row.id) === enrollment)
      if (!window.confirm('Publish ' + session.label + ' report card for ' + (student?.student_name ?? 'this student') + '?')) return
    }
    setPending(true)
    setSaveError('')
    try {
      const result = await calculateReportCard(session.id, { enrollment: Number(enrollment), publish })
      navigate('/exams/report-cards/' + result.id)
    } catch (error) {
      setSaveError(error.message)
    } finally {
      setPending(false)
    }
  }

  return <form className="panel report-builder" aria-busy={pending || loading} onSubmit={submit}>
    <div className="panel-heading"><div><h2>Calculate a report card</h2><p>Enter a score or absence for every paper before calculating.</p></div></div>
    <div className="filters report-filters">
      <label>Exam session<select value={session?.id ?? ''} required disabled={!sessions.rows || pending} onChange={event => {
        selectSession(sessions.rows.find(row => row.id === Number(event.target.value)) ?? null)
        setSection('')
        setEnrollment('')
        setSaveError('')
      }}>
        <option value="">Select an exam</option>
        {sessions.rows?.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
      </select></label>
      <label>Section<select value={section} required disabled={!session || !sections.rows || pending} onChange={event => {
        setSection(event.target.value)
        setEnrollment('')
        setSaveError('')
      }}>
        <option value="">Select a section</option>
        {sections.rows?.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
      </select></label>
      <label>Student<select value={enrollment} required disabled={!section || !enrollments.rows || pending} onChange={event => {
        setEnrollment(event.target.value)
        setSaveError('')
      }}>
        <option value="">Select a student</option>
        {enrollments.rows?.map(row => <option key={row.id} value={row.id}>
          {row.student_name}{row.student_number && ' · ID ' + row.student_number}{row.roll_no != null && ' · Roll ' + row.roll_no}
        </option>)}
      </select></label>
    </div>
    {enrollments.rows && <p className="report-builder-summary" role="status">{enrollments.rows.length} {enrollments.rows.length === 1 ? 'student' : 'students'} available in this section.</p>}
    {loading && <Loading label="Loading report card choices…" />}
    {empty && <p className="empty">{empty}</p>}
    {(saveError || failure.error) && <div role="alert"><Feedback message={saveError || failure.error} action={saveError ? undefined : failure.retry} /></div>}
    <div className="sheet-toolbar">
      <span role="status" aria-live="polite">{pending ? 'Calculating…' : ''}</span>
      <div className="result-actions">
        <button className="button secondary" type="submit" value="draft" disabled={pending || loading || !enrollment}>Calculate draft</button>
        <button className="button primary" type="submit" value="publish" disabled={pending || loading || !enrollment}>Publish result</button>
      </div>
    </div>
  </form>
}
