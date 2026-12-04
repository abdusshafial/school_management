import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { Feedback } from '../../../components/shared/Feedback'
import { calculateReportCard, listExamEnrollments, listExamSections, listExamSessions } from '../../../services/api/exams.api'

export default function GenerateReportForm() {
  const navigate = useNavigate()
  const [session, selectSession] = useState(null)
  const [section, setSection] = useState('')
  const [enrollment, setEnrollment] = useState('')
  const [pending, setPending] = useState(false)
  const [saveError, setSaveError] = useState('')
  const sessions = useOptions(listExamSessions)
  const sections = useOptions(listExamSections, session)
  const enrollments = useOptions(listExamEnrollments, section)
  const failure = sessions.error ? sessions : sections.error ? sections : enrollments

  async function submit(event) {
    event.preventDefault()
    const publish = event.nativeEvent.submitter?.value === 'publish'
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

  return <form className="panel report-builder" onSubmit={submit}>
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
          {row.student_name}{row.roll_no != null && ' · Roll ' + row.roll_no}
        </option>)}
      </select></label>
    </div>
    {(saveError || failure.error) && <Feedback message={saveError || failure.error} action={saveError ? undefined : failure.retry} />}
    <div className="sheet-toolbar">
      <span>{pending ? 'Calculating…' : ''}</span>
      <div className="result-actions">
        <button className="button secondary" type="submit" value="draft" disabled={pending || !enrollment}>Calculate draft</button>
        <button className="button primary" type="submit" value="publish" disabled={pending || !enrollment}>Publish result</button>
      </div>
    </div>
  </form>
}

function useOptions(load, selection) {
  const [data, setData] = useState(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (selection === null || selection === '') return
    const controller = new AbortController()
    const pending = selection === undefined ? load(controller.signal) : load(selection, controller.signal)
    pending.then(rows => {
      if (!controller.signal.aborted) setData({ selection, attempt, rows })
    }).catch(error => {
      if (!controller.signal.aborted) setData({ selection, attempt, error: error.message })
    })
    return () => controller.abort()
  }, [load, selection, attempt])
  return {
    ...(data?.selection === selection && data?.attempt === attempt ? data : null),
    retry: () => setAttempt(value => value + 1),
  }
}
