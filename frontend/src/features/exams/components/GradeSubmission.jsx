import { useEffect, useId, useState } from 'react'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import { dateTimeLabel } from '../../../components/shared/format'
import Status from '../../../components/ui/Status'
import { configureGradeSheet, getGradeSheet, saveGradeDraft, transitionGradeSheet } from '../../../services/api/exams.api'
import GradeSheetSetup from './GradeSheetSetup'
import { matchesStudent } from '../../students/matchesStudent'
import { currentGrade, previewAverages } from '../gradePreview'

const tones = { draft: 'neutral', submitted: 'warning', approved: 'positive', pending: 'warning', rejected: 'negative' }
const labels = { draft: 'Draft', submitted: 'Submitted', approved: 'Approved', pending: 'Pending', rejected: 'Rejected' }

function GradeStatus({ value }) {
  return <Status tone={tones[value]}>{labels[value]}</Status>
}

export default function GradeSubmission({ paper, onSaving, legacy, disabled, dirty, onDirty }) {
  const [sheet, setSheet] = useState(null)
  const [attempt, retry] = useState(0)
  const [setup, showSetup] = useState(false)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [conflict, setConflict] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    getGradeSheet(paper, controller.signal).then(data => {
      if (!controller.signal.aborted) setSheet(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [paper, attempt])

  function reload() {
    if (dirty && !window.confirm('Discard unsaved grade changes?')) return
    setError('')
    setMessage('')
    setSheet(null)
    setConflict(false)
    showSetup(false)
    retry(value => value + 1)
  }

  async function run(operation, payload, success) {
    setBusy(true)
    onSaving(true)
    setError('')
    setMessage('')
    setConflict(false)
    try {
      setSheet(await operation(paper, { revision: sheet.revision, ...payload }))
      setMessage(success)
      showSetup(false)
    } catch (failure) {
      setError(failure.message)
      setConflict(failure.status === 409)
    } finally {
      setBusy(false)
      onSaving(false)
    }
  }

  if (!sheet) return error ? <Feedback message={error} action={reload} /> : <Loading />
  return <>
    <div className="sheet-toolbar">
      <span>{sheet.subject_name} · {sheet.section_label}</span>
      <div className="record-actions">
        {sheet.configured && <GradeStatus value={sheet.status} />}
        {sheet.can_configure && !setup && <button className="button secondary" disabled={disabled} onClick={() => {
          if (!dirty || window.confirm('Discard unsaved grade changes?')) showSetup(true)
        }}>
          Configure grading
        </button>}
      </div>
    </div>
    {message && <div className="filters" role="status">{message}</div>}
    {error && <Feedback message={error} action={conflict ? reload : undefined} actionLabel="Reload sheet" />}
    {setup ? <GradeSheetSetup sheet={sheet} busy={busy} onDirty={onDirty} cancel={() => {
      if (!dirty || window.confirm('Discard unsaved grading setup changes?')) showSetup(false)
    }}
      save={payload => run(configureGradeSheet, payload, 'Grading setup saved.')} /> :
      sheet.configured ? <GradeEntryTable key={sheet.revision} sheet={sheet} busy={busy} onDirty={onDirty}
        save={entries => run(saveGradeDraft, { entries }, 'Draft saved.')}
        transition={(action, reason = '') => run(transitionGradeSheet, { action, reason }, {
          submit: 'Grade sheet submitted and locked.', approve: 'Grade sheet approved.',
          request_unlock: 'Grade change request sent.', approve_unlock: 'Grade sheet unlocked.',
          reject_unlock: 'Grade change request declined.',
        }[action])} /> : legacy}
  </>
}

function entryValue(row, sheet) {
  return {
    marks: sheet.mode === 'marks' ? sheet.criteria.map((_, index) => row.marks[index] ?? '') : [],
    rating: row.rating,
    absent: row.absent,
  }
}

function GradeEntryTable({ sheet, busy, save, transition, onDirty }) {
  const errorPrefix = useId()
  const initial = sheet.rows.map(row => entryValue(row, sheet))
  const [values, setValues] = useState(initial)
  const [reason, setReason] = useState('')
  const [confirmSubmit, setConfirmSubmit] = useState(false)
  const [search, setSearch] = useState('')
  const marks = sheet.mode === 'marks'
  const draft = sheet.status === 'draft'
  const pending = sheet.change_requests.find(request => request.status === 'pending')
  const preview = values.map(value => currentGrade(value, sheet))
  const visibleRows = sheet.rows.map((row, index) => ({ row, index })).filter(({ row }) => matchesStudent(row, search))
  const changed = values.flatMap((value, index) => JSON.stringify(value) !== JSON.stringify(initial[index]) ? [index] : [])
  useEffect(() => {
    onDirty(changed.length > 0)
    return () => onDirty(false)
  }, [changed.length, onDirty])

  const invalid = preview.some(row => row.invalid.length)
  const incomplete = preview.filter(row => row.missing.length).length
  const canSubmit = !busy && !invalid && !incomplete && !changed.length
    && sheet.rows.length > 0 && sheet.bands.length > 0

  function edit(index, data) {
    setConfirmSubmit(false)
    setValues(items => items.map((item, position) => position === index ? { ...item, ...data } : item))
  }

  function saveDraft() {
    const entries = changed.map(index => ({
      enrollment: sheet.rows[index].enrollment, absent: values[index].absent, rating: values[index].rating,
      marks: values[index].marks.map(value => value === '' ? null : value),
    }))
    save(entries)
  }

  return <div className="marks-form">
    {sheet.rows.length > 0 && <div className="filters">
      <label>Find student<input type="search" placeholder="Name, student ID or roll" value={search}
        onChange={event => setSearch(event.target.value)} />
        <small role="status">{visibleRows.length} of {sheet.rows.length} students shown</small>
      </label>
    </div>}
    {sheet.rows.length === 0 ? <div className="empty">No eligible enrollments for this paper.</div> :
      visibleRows.length === 0 ? <div className="empty">No students match your search.</div> :
      <div className="table-scroll"><table>
        <thead><tr><th scope="col">Student</th><th scope="col">Roll</th>
          {marks ? sheet.criteria.map(item => <th scope="col" key={item.label}>{item.label} / {item.maximum}</th>) :
            <th scope="col">Observation rating</th>}
          <th scope="col">Absent</th>
          {marks && <><th scope="col">Total / {sheet.max_marks}</th><th scope="col">Percent</th></>}
          <th scope="col">Grade</th><th scope="col">Point</th><th scope="col">GPA preview</th><th scope="col">CGPA preview</th>
        </tr></thead>
        <tbody>{visibleRows.map(({ row, index }) => {
          const value = values[index]
          const grade = preview[index]
          const averages = previewAverages(row, grade.point, sheet.weight)
          const accessible = row.student_name + ' (' + (row.roll_no ?? row.enrollment) + ')'
          return <tr key={row.enrollment}>
            <th scope="row">{row.student_name}
              {row.student_number && <small className="row-caption">{row.student_number}</small>}
              {grade.missing.length > 0 && <small className="row-caption">Missing {grade.missing.join(', ')}</small>}
            </th>
            <td>{row.roll_no ?? '—'}</td>
            {marks ? sheet.criteria.map((item, component) => {
              const bad = grade.invalid.includes(component)
              const errorId = `${errorPrefix}-${row.enrollment}-${component}`
              return <td key={item.label}><input className="mark-input" type="number" min="0" max={item.maximum} step="0.01"
                aria-label={item.label + ' for ' + accessible} aria-invalid={bad || undefined}
                aria-describedby={bad ? errorId : undefined}
                value={value.marks[component]} disabled={!draft || busy || value.absent}
                onChange={event => edit(index, { marks: value.marks.map((mark, i) => i === component ? event.target.value : mark) })} />
                {bad && <small id={errorId} className="grade-warning">Enter 0 to {item.maximum} with up to 2 decimals.</small>}</td>
            }) : <td><select aria-label={'Rating for ' + accessible} value={value.rating} disabled={!draft || busy || value.absent}
              onChange={event => edit(index, { rating: event.target.value })}>
              <option value="">Select rating</option>
              {sheet.criteria.map(item => <option key={item.label}>{item.label}</option>)}
            </select></td>}
            <td><input type="checkbox" aria-label={'Absent for ' + accessible} checked={value.absent} disabled={!draft || busy}
              onChange={event => edit(index, { absent: event.target.checked })} /></td>
            {marks && <><td>{grade.total ?? '—'}</td><td>{grade.percent != null ? grade.percent + '%' : '—'}</td></>}
            <td>{grade.grade ?? '—'}</td><td>{grade.point != null ? grade.point.toFixed(2) : '—'}</td>
            <td>{averages.gpa}
              <small className="row-caption">{averages.paperCount} / {sheet.paper_count} papers</small></td>
            <td>{averages.cgpa}</td>
          </tr>
        })}</tbody>
      </table></div>}
    {draft && <div className="sheet-toolbar grade-actions">
      <span role="status">{incomplete} incomplete · {changed.length} unsaved
        {!sheet.bands.length && ' · A complete grading scale is required'}</span>
      <div className="record-actions">
        {changed.length > 0 && <button className="button secondary" disabled={busy} onClick={() => {
          setValues(initial)
          setConfirmSubmit(false)
        }}>Discard edits</button>}
        <button className="button secondary" disabled={busy || invalid || !changed.length} onClick={saveDraft}>Save as Draft</button>
        {confirmSubmit ? <>
          <button className="button secondary" disabled={busy} onClick={() => setConfirmSubmit(false)}>Cancel</button>
          <button className="button primary" disabled={!canSubmit}
            onClick={() => transition('submit')}>Confirm and lock</button>
        </> : <button className="button primary" disabled={!canSubmit}
          onClick={() => setConfirmSubmit(true)}>Submit Grade Sheet</button>}
      </div>
    </div>}
    {!draft && <div className="record-form">
      <p>{sheet.status === 'approved' ? 'Approved grades are locked.' : 'Submitted grades are locked.'}</p>
      <dl className="report-metadata">
        {sheet.submitted_at && <div><dt>Submitted</dt><dd>{sheet.submitted_by ?? 'Former staff member'}
          <small className="row-caption">{dateTimeLabel(sheet.submitted_at)}</small></dd></div>}
        {sheet.approved_at && <div><dt>Approved</dt><dd>{sheet.approved_by ?? 'Former staff member'}
          <small className="row-caption">{dateTimeLabel(sheet.approved_at)}</small></dd></div>}
      </dl>
      {pending && <p><strong>Pending change request</strong><br />{pending.reason}</p>}
      {sheet.can_approve && <div className="record-actions">
        {pending ? <>
          <button className="button primary" disabled={busy} onClick={() => transition('approve_unlock')}>Approve unlock</button>
          <button className="button secondary" disabled={busy} onClick={() => transition('reject_unlock')}>Decline request</button>
        </> : sheet.status === 'submitted' &&
          <button className="button primary" disabled={busy} onClick={() => transition('approve')}>Approve grade sheet</button>}
      </div>}
      {sheet.can_request_unlock && <form className="grade-unlock" onSubmit={event => {
        event.preventDefault()
        if (reason.trim()) transition('request_unlock', reason.trim())
      }}>
        <label>Reason for grade change<textarea rows={2} value={reason} maxLength={500} required
          disabled={busy} onChange={event => setReason(event.target.value)} /></label>
        <button className="button secondary" disabled={busy || !reason.trim()}>Request unlock</button>
      </form>}
      {!pending && !sheet.can_request_unlock && <p>Published report cards lock this sheet.</p>}
    </div>}
    {sheet.change_requests.length > 0 && <details className="record-form">
      <summary>Grade change history</summary>
      <ul className="grade-history">{sheet.change_requests.map(request => <li key={request.id}>
        <GradeStatus value={request.status} /> {request.requested_by} · {dateTimeLabel(request.requested_at)}
        <div>{request.reason}</div>
        {request.reviewed_at && <small>{request.reviewed_by} · {dateTimeLabel(request.reviewed_at)}</small>}
      </li>)}</ul>
    </details>}
  </div>
}
