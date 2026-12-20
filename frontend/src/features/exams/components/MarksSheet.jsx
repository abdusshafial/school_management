import { useEffect, useState } from 'react'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import Status from '../../../components/ui/Status'
import GradeSubmission from './GradeSubmission'
import { getMarksSheet, listExamPapers, saveMarksSheet } from '../../../services/api/exams.api'

function markValue(row) {
  return { status: row.status ?? '', marks: row.marks ?? '' }
}

function sameMark(a, b) {
  return a.status === b.status && (a.marks === b.marks || (a.marks !== '' && b.marks !== '' && Number(a.marks) === Number(b.marks)))
}

export default function MarksSheet() {
  const [papers, setPapers] = useState(null)
  const [selection, setSelection] = useState('')
  const [saving, setSaving] = useState(false)
  const [dirty, setDirty] = useState(false)
  const [attempt, retry] = useState(0)
  const [error, setError] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    listExamPapers(controller.signal).then(data => {
      if (!controller.signal.aborted) setPapers(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [attempt])

  useEffect(() => {
    if (!dirty) return
    function warnBeforeUnload(event) {
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', warnBeforeUnload)
    return () => window.removeEventListener('beforeunload', warnBeforeUnload)
  }, [dirty])

  return <section className="panel">
    <div className="panel-heading"><div><h2>Grade submission</h2><p>Choose a paper to enter or review grades for its section.</p></div></div>
    <div className="filters form-grid">
      <label>Exam paper<select value={selection} onChange={event => {
        if (dirty && !window.confirm('Discard unsaved grade changes?')) return
        setDirty(false)
        setSelection(event.target.value)
      }} disabled={!papers || saving}>
        <option value="">Select a paper</option>
        {papers?.map(paper => <option key={paper.id} value={paper.id}>
          {[paper.session_title || paper.title, paper.subject_name, paper.section_label].join(' · ')}
        </option>)}
      </select></label>
    </div>
    {error ? <Feedback message={error} action={() => retry(value => value + 1)} /> :
      !papers ? <Loading /> : papers.length === 0 && <div className="empty">No exam papers scheduled.</div>}
    {selection && <GradeSubmission key={selection} paper={selection} onSaving={setSaving} disabled={saving} dirty={dirty} onDirty={setDirty}
      legacy={<PaperMarks paper={selection} onSaving={setSaving} onDirty={setDirty} />} />}
  </section>
}

function PaperMarks({ paper, onSaving, onDirty }) {
  const [sheet, setSheet] = useState(null)
  const [values, setValues] = useState({})
  const [error, setError] = useState('')
  const [attempt, retry] = useState(0)
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    getMarksSheet(paper, controller.signal).then(data => {
      if (controller.signal.aborted) return
      setSheet(data)
      setValues(Object.fromEntries(data.rows.map(row => [row.enrollment, markValue(row)])))
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [paper, attempt])

  function edit(enrollment, value) {
    setSaved(0)
    setValues(previous => ({ ...previous, [enrollment]: value }))
  }

  const changes = sheet?.rows.filter(row => !row.locked && !sameMark(values[row.enrollment], markValue(row))) ?? []

  useEffect(() => {
    onDirty(changes.length > 0)
    return () => onDirty(false)
  }, [changes.length, onDirty])

  async function submit(event) {
    event.preventDefault()
    if (pending || !changes.length) return
    setPending(true)
    onSaving(true)
    setSaved(0)
    setError('')
    try {
      const entries = changes.map(row => {
        const value = values[row.enrollment]
        return { enrollment: row.enrollment, status: value.status, marks: value.status === 'absent' ? null : value.marks }
      })
      const response = await saveMarksSheet({ paper: Number(paper), entries })
      const savedRows = new Map(entries.map(row => [row.enrollment, row]))
      setSheet(previous => ({ ...previous, rows: previous.rows.map(row => ({ ...row, ...savedRows.get(row.enrollment) })) }))
      setValues(previous => ({
        ...previous,
        ...Object.fromEntries(entries.map(row => [row.enrollment, markValue(row)])),
      }))
      setSaved(response.saved)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setPending(false)
      onSaving(false)
    }
  }

  if (!sheet) return error ? <Feedback message={error} action={() => retry(value => value + 1)} /> : <Loading />
  if (!sheet.rows.length) return <div className="empty">No eligible enrollments for this paper.</div>
  return <form className="marks-form" onSubmit={submit}>
    <div className="sheet-toolbar">
      <span>{sheet.subject_name} · {sheet.section_label}</span><span>Maximum {sheet.max_marks}</span>
    </div>
    {error && <Feedback message={error} />}
    <div className="table-scroll"><table>
      <thead><tr><th scope="col">Student</th><th scope="col">Roll</th><th scope="col">Marks</th><th scope="col">Attendance</th></tr></thead>
      <tbody>{sheet.rows.map(row => {
        const value = values[row.enrollment]
        return <tr key={row.enrollment}>
          <td>{row.student_name}</td><td>{row.roll_no ?? '—'}</td>
          <td><input className="mark-input" type="number" min="0" max={sheet.max_marks} step="0.01"
            aria-label={'Marks for ' + row.student_name} value={value.status === 'absent' ? '' : value.marks}
            disabled={row.locked || pending || value.status === 'absent'} required={value.status === 'scored'}
            onChange={event => {
              const marks = event.target.value
              edit(row.enrollment, { status: marks || row.status ? 'scored' : '', marks })
            }} /></td>
          <td>{row.locked ? <><Status>Published</Status>{value.status === 'absent' && <small className="row-caption">Absent</small>}</> :
            <label className="marks-absent">
              <input type="checkbox" checked={value.status === 'absent'} disabled={pending}
                aria-label={'Absent for ' + row.student_name}
                onChange={event => edit(row.enrollment, {
                  ...value,
                  status: event.target.checked ? 'absent' : value.marks || row.status ? 'scored' : '',
                })} />
              Absent
            </label>}</td>
        </tr>
      })}</tbody>
    </table></div>
    <div className="sheet-toolbar">
      <span role="status">{saved ? saved + ' saved' : changes.length + ' unsaved'}</span>
      <button className="button primary" disabled={pending || !changes.length}>{pending ? 'Saving…' : 'Save marks'}</button>
    </div>
  </form>
}
