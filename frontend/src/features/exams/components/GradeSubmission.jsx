import { useEffect, useState } from 'react'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import { dateTimeLabel } from '../../../components/shared/format'
import Status from '../../../components/ui/Status'
import { configureGradeSheet, getGradeSheet, saveGradeDraft, transitionGradeSheet } from '../../../services/api/exams.api'
import GradeSheetSetup from './GradeSheetSetup'

const tones = { draft: 'neutral', submitted: 'warning', approved: 'positive', pending: 'warning', rejected: 'negative' }
const labels = { draft: 'Draft', submitted: 'Submitted', approved: 'Approved', pending: 'Pending', rejected: 'Rejected' }

function GradeStatus({ value }) {
  return <Status tone={tones[value]}>{labels[value]}</Status>
}

export default function GradeSubmission({ paper, onSaving, legacy, disabled }) {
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
        {sheet.can_configure && !setup && <button className="button secondary" disabled={disabled} onClick={() => showSetup(true)}>
          Configure grading
        </button>}
      </div>
    </div>
    {message && <div className="filters" role="status">{message}</div>}
    {error && <Feedback message={error} action={conflict ? reload : undefined} actionLabel="Reload sheet" />}
    {setup ? <GradeSheetSetup sheet={sheet} busy={busy} cancel={() => showSetup(false)}
      save={payload => run(configureGradeSheet, payload, 'Grading setup saved.')} /> :
      sheet.configured ? <GradeEntryTable key={sheet.revision} sheet={sheet} busy={busy}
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

function currentGrade(value, sheet) {
  if (value.absent) return { grade: 'Absent', point: 0, missing: [], invalid: [] }
  if (sheet.mode === 'rating') {
    const rating = sheet.criteria.find(item => item.label === value.rating)
    return rating ? { grade: rating.label, point: rating.passed ? Number(rating.point) : 0, missing: [], invalid: [] } :
      { missing: ['Observation rating'], invalid: [] }
  }
  const missing = []
  const invalid = []
  let total = 0
  sheet.criteria.forEach((item, index) => {
    const mark = value.marks[index]
    if (mark === '') missing.push(item.label)
    else if (!/^(?:\d+(?:\.\d{0,2})?|\.\d{1,2})$/.test(mark) || Number(mark) > Number(item.maximum)) invalid.push(index)
    else total += Math.round(Number(mark) * 100)
  })
  const maximum = Math.round(Number(sheet.max_marks) * 100)
  const percent = total * 100 / maximum
  const metrics = { total: (total / 100).toFixed(2), percent: percent.toFixed(2), missing, invalid }
  if (invalid.length || missing.length || !sheet.bands.length) return metrics
  const band = sheet.bands.find(item => total * 10000 >= Math.round(Number(item.minimum) * 100) * maximum)
  if (total < Math.round(Number(sheet.pass_marks) * 100)) return { ...metrics, grade: 'F', point: 0 }
  return { ...metrics, grade: band.letter, point: Number(band.point) }
}

function gradeAverage(points, weight) {
  return weight ? (points / weight + Number.EPSILON).toFixed(2) : '—'
}

function GradeEntryTable({ sheet, busy, save, transition }) {
  const initial = sheet.rows.map(row => entryValue(row, sheet))
  const [values, setValues] = useState(initial)
  const [reason, setReason] = useState('')
  const [confirmSubmit, setConfirmSubmit] = useState(false)
  const marks = sheet.mode === 'marks'
  const draft = sheet.status === 'draft'
  const pending = sheet.change_requests.find(request => request.status === 'pending')
  const preview = values.map(value => currentGrade(value, sheet))
  const changed = values.flatMap((value, index) => JSON.stringify(value) !== JSON.stringify(initial[index]) ? [index] : [])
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
    {sheet.rows.length === 0 ? <div className="empty">No eligible enrollments for this paper.</div> :
      <div className="table-scroll"><table>
        <thead><tr><th scope="col">Student</th><th scope="col">Roll</th>
          {marks ? sheet.criteria.map(item => <th scope="col" key={item.label}>{item.label} / {item.maximum}</th>) :
            <th scope="col">Observation rating</th>}
          <th scope="col">Absent</th>
          {marks && <><th scope="col">Total / {sheet.max_marks}</th><th scope="col">Percent</th></>}
          <th scope="col">Grade</th><th scope="col">Point</th><th scope="col">GPA preview</th><th scope="col">CGPA preview</th>
        </tr></thead>
        <tbody>{sheet.rows.map((row, index) => {
          const value = values[index]
          const grade = preview[index]
          const weight = grade.point == null ? 0 : Number(sheet.weight)
          const termWeight = Number(row.other_weight) + weight
          const termPoints = Number(row.other_points) + (grade.point ?? 0) * weight
          const accessible = row.student_name + ' (' + (row.roll_no ?? row.enrollment) + ')'
          return <tr key={row.enrollment}>
            <th scope="row">{row.student_name}
              {grade.missing.length > 0 && <small className="row-caption">Missing {grade.missing.join(', ')}</small>}
            </th>
            <td>{row.roll_no ?? '—'}</td>
            {marks ? sheet.criteria.map((item, component) => {
              const bad = grade.invalid.includes(component)
              return <td key={item.label}><input className="mark-input" type="number" min="0" step="0.01"
                aria-label={item.label + ' for ' + accessible} aria-invalid={bad || undefined}
                value={value.marks[component]} disabled={!draft || busy || value.absent}
                onChange={event => edit(index, { marks: value.marks.map((mark, i) => i === component ? event.target.value : mark) })} />
                {bad && <small className="grade-warning">Enter 0 to {item.maximum} with up to 2 decimals.</small>}</td>
            }) : <td><select aria-label={'Rating for ' + accessible} value={value.rating} disabled={!draft || busy || value.absent}
              onChange={event => edit(index, { rating: event.target.value })}>
              <option value="">Select rating</option>
              {sheet.criteria.map(item => <option key={item.label}>{item.label}</option>)}
            </select></td>}
            <td><input type="checkbox" aria-label={'Absent for ' + accessible} checked={value.absent} disabled={!draft || busy}
              onChange={event => edit(index, { absent: event.target.checked })} /></td>
            {marks && <><td>{grade.total ?? '—'}</td><td>{grade.percent != null ? grade.percent + '%' : '—'}</td></>}
            <td>{grade.grade ?? '—'}</td><td>{grade.point != null ? grade.point.toFixed(2) : '—'}</td>
            <td>{gradeAverage(termPoints, termWeight)}
              <small className="row-caption">{row.other_count + Number(weight > 0)} / {sheet.paper_count} papers</small></td>
            <td>{gradeAverage(termPoints + Number(row.history_points), termWeight + Number(row.history_weight))}</td>
          </tr>
        })}</tbody>
      </table></div>}
    {draft && <div className="sheet-toolbar grade-actions">
      <span role="status">{incomplete} incomplete · {changed.length} unsaved
        {!sheet.bands.length && ' · A complete grading scale is required'}</span>
      <div className="record-actions">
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
