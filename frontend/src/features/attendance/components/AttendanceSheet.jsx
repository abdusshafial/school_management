import { useEffect, useState } from 'react'
import { CalendarCheck, Check } from 'lucide-react'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import { schoolDate } from '../../../components/shared/format'
import { attendanceOptions } from '../statuses'
import { matchesStudent } from '../../students/matchesStudent'
import { getAttendanceRegister, listClasses, listSections, saveAttendance } from '../../../services/api/attendance.api'

const registerStatuses = [...attendanceOptions, { value: 'unmarked', label: 'Unmarked' }]

export default function AttendanceSheet() {
  const [options, setOptions] = useState(null)
  const [grade, setGrade] = useState('')
  const [section, setSection] = useState('')
  const [date, setDate] = useState(schoolDate)
  const [optionsAttempt, retryOptions] = useState(0)
  const [registerAttempt, retryRegister] = useState(0)
  const [optionError, setOptionError] = useState('')
  const [error, setError] = useState('')
  const [sheet, setSheet] = useState(null)
  const [values, setValues] = useState({})
  const [pending, setPending] = useState(false)
  const [saved, setSaved] = useState(false)
  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')

  useEffect(() => {
    const controller = new AbortController()
    setOptionError('')
    Promise.all([listClasses(controller.signal), listSections(controller.signal)]).then(([classes, sections]) => {
      const available = new Set(sections.map(row => row.grade))
      if (!controller.signal.aborted) setOptions({ classes: classes.filter(row => available.has(row.id)), sections })
    }).catch(failure => {
      if (!controller.signal.aborted) setOptionError(failure.message)
    })
    return () => controller.abort()
  }, [optionsAttempt])

  const availableSections = options?.sections.filter(row => String(row.grade) === grade)
  const selectedSection = availableSections?.find(row => String(row.id) === section)
  const today = schoolDate()
  const latestDate = selectedSection?.year_ends_on < today ? selectedSection.year_ends_on : today
  const futureSection = selectedSection?.year_starts_on > today
  const invalidDate = Boolean(selectedSection && date && (date < selectedSection.year_starts_on || date > latestDate))
  const canLoadRegister = Boolean(selectedSection && date && !futureSection && !invalidDate)

  useEffect(() => {
    if (!canLoadRegister) return
    const controller = new AbortController()
    getAttendanceRegister(section, date, controller.signal).then(data => {
      if (controller.signal.aborted) return
      setValues(Object.fromEntries(data.rows.map(row => [row.enrollment, row.status])))
      setSheet(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [section, date, registerAttempt, canLoadRegister])

  const rows = sheet?.rows ?? []
  const visibleRows = rows.filter(row => matchesStudent(row, search) &&
    (!statusFilter || (values[row.enrollment] || 'unmarked') === statusFilter))
  const summary = Object.fromEntries(registerStatuses.map(({ value }) => [value, 0]))
  for (const row of rows) summary[values[row.enrollment] || 'unmarked'] += 1
  const changes = rows.filter(row => values[row.enrollment] && values[row.enrollment] !== row.status)

  const hasChanges = changes.length > 0
  useEffect(() => {
    if (!hasChanges) return
    function warnBeforeUnload(event) {
      event.preventDefault()
      event.returnValue = ''
    }
    window.addEventListener('beforeunload', warnBeforeUnload)
    return () => window.removeEventListener('beforeunload', warnBeforeUnload)
  }, [hasChanges])

  function canChangeRegister() {
    return !changes.length || window.confirm('Discard unsaved attendance edits?')
  }

  function clearRegister() {
    setSearch('')
    setStatusFilter('')
    setSheet(null)
    setValues({})
    setSaved(false)
    setError('')
  }

  function chooseStatus(enrollment, status) {
    setSaved(false)
    setValues(previous => ({ ...previous, [enrollment]: status }))
  }

  async function submit(event) {
    event.preventDefault()
    if (pending || !changes.length) return
    setError('')
    setSaved(false)
    setPending(true)
    try {
      const entries = changes.map(row => ({ enrollment: row.enrollment, status: values[row.enrollment] }))
      await saveAttendance({ section: Number(section), date, entries })
      setSheet(previous => ({ ...previous, rows: rows.map(row => ({ ...row, status: values[row.enrollment] })) }))
      setSaved(true)
    } catch (failure) {
      setError(failure.message)
    } finally {
      setPending(false)
    }
  }

  return <form className="panel attendance-sheet" onSubmit={submit}>
    <div className="panel-heading"><div><h2>Class register</h2><p>Select a class, section and date.</p></div><CalendarCheck size={23} /></div>
    <div className="filters report-filters">
      <label>Class<select value={grade} disabled={!options || pending} onChange={event => {
        if (!canChangeRegister()) return
        clearRegister()
        setGrade(event.target.value)
        setSection('')
      }}>
        <option value="">Select a class</option>
        {options?.classes.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
      </select></label>
      <label>Section<select value={section} disabled={!grade || pending} onChange={event => {
        if (!canChangeRegister()) return
        clearRegister()
        const next = availableSections?.find(row => String(row.id) === event.target.value)
        setSection(event.target.value)
        if (!next) return
        if (next.year_starts_on > today) setDate('')
        else {
          const latest = next.year_ends_on < today ? next.year_ends_on : today
          if (!date || date < next.year_starts_on || date > latest) setDate(latest)
        }
      }}>
        <option value="">Select a section</option>
        {availableSections?.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
      </select></label>
      <label>Date<input type="date" value={date} required min={selectedSection?.year_starts_on}
        max={latestDate} disabled={pending || futureSection} aria-invalid={invalidDate || undefined}
        aria-describedby={invalidDate ? "register-date-error" : undefined} onChange={event => {
        if (!canChangeRegister()) return
        clearRegister()
        setDate(event.target.value)
      }} /></label>
    </div>
    {futureSection && <div className="empty">The selected school year has yet to start.</div>}
    {invalidDate && <p id="register-date-error" className="field-error" role="alert">
      Choose a date within the selected school year on or before today.
    </p>}
    {optionError && <Feedback message={optionError} action={() => retryOptions(value => value + 1)} />}
    {error && <Feedback message={error} action={!sheet ? () => { clearRegister(); retryRegister(value => value + 1) } : undefined} />}
    {(!options && !optionError || canLoadRegister && !sheet && !error) && <Loading />}
    {options?.sections.length === 0 && <div className="empty">No sections available.</div>}
    {sheet && rows.length === 0 && <div className="empty">No eligible enrollments on this date.</div>}
    {rows.length > 0 && <>
      <dl className="attendance-summary" aria-label="Attendance summary">
        <div><dt>Enrolled</dt><dd>{rows.length}</dd></div>
        {registerStatuses.map(({ value, label }) => <div key={value} data-status={value}><dt>{label}</dt><dd>{summary[value]}</dd></div>)}
      </dl>
      <div className="filters">
        <label>Find student<input type="search" placeholder="Name, student ID or roll" value={search}
          onChange={event => setSearch(event.target.value)}
          onKeyDown={event => { if (event.key === 'Enter') event.preventDefault() }} />
          <small role="status">{visibleRows.length} of {rows.length} students shown</small>
        </label>
        <label>Status<select value={statusFilter} onChange={event => setStatusFilter(event.target.value)}>
          <option value="">All statuses</option>
          {registerStatuses.map(({ value, label }) => <option key={value} value={value}>{label}</option>)}
        </select></label>
      </div>
      <div className="sheet-toolbar">
        <span role="status" aria-live="polite">{changes.length} unsaved</span>
        <div className="record-actions">
          {changes.length > 0 && <button className="button secondary" type="button" disabled={pending} onClick={() => {
            setValues(Object.fromEntries(rows.map(row => [row.enrollment, row.status])))
            setError('')
          }}>Discard edits</button>}
          <button className="button secondary" type="button" disabled={pending || !summary.unmarked} onClick={() => {
            setSaved(false)
            setValues(previous => Object.fromEntries(rows.map(row => [row.enrollment, previous[row.enrollment] || 'present'])))
          }}>Mark all unmarked present</button>
        </div>
      </div>
      {visibleRows.length === 0 ? <div className="empty">No students match your filters.</div> : <div className="table-scroll"><table>
        <thead><tr><th scope="col">Student</th><th scope="col">Status</th></tr></thead>
        <tbody>{visibleRows.map(row => <tr key={row.enrollment}>
          <td><strong>{row.student_name}</strong><small className="row-caption">{row.student_number}{row.roll_no != null && ' · Roll ' + row.roll_no}</small></td>
          <td><div className="status-toggles" role="group" aria-label={'Attendance for ' + row.student_name + ' (' + row.student_number + ')'}>
            {attendanceOptions.map(({ value, label }) => <button key={value} type="button" data-status={value}
              aria-pressed={values[row.enrollment] === value} disabled={pending}
              onClick={() => chooseStatus(row.enrollment, value)}>{label}</button>)}
            {values[row.enrollment] !== row.status && <button type="button" disabled={pending}
              aria-label={'Undo attendance edit for ' + row.student_name + ' (' + row.student_number + ')'}
              onClick={() => chooseStatus(row.enrollment, row.status)}>Undo</button>}
          </div></td>
        </tr>)}</tbody>
      </table></div>}
      <div className="sheet-toolbar">
        <span role="status">{saved && <><Check size={17} /> Attendance saved</>}</span>
        <button className="button primary" disabled={pending || !changes.length}>{pending ? 'Saving…' : 'Save attendance'}</button>
      </div>
    </>}
  </form>
}
