import { useState } from 'react'

const emptyItem = mode => mode === 'marks'
  ? { label: '', maximum: '' } : { label: '', point: '', passed: true }

export default function GradeSheetSetup({ sheet, busy, save, cancel }) {
  const [mode, setMode] = useState(sheet.mode ?? 'marks')
  const [criteria, setCriteria] = useState(sheet.criteria ?? [emptyItem('marks')])
  const marks = mode === 'marks'
  const maximum = criteria.reduce((sum, item) => sum + Math.round(Number(item.maximum || 0) * 100), 0)
  const wrongTotal = marks && maximum !== Math.round(Number(sheet.max_marks) * 100)

  function update(index, value) {
    setCriteria(items => items.map((item, i) => i === index ? { ...item, ...value } : item))
  }

  return <form className="record-form" onSubmit={event => {
    event.preventDefault()
    if (!wrongTotal) save({ mode, criteria })
  }}>
    <h3>Grading setup</h3>
    <div className="form-grid">
      <label>Assessment method<select value={mode} disabled={busy} onChange={event => {
        setMode(event.target.value)
        setCriteria([emptyItem(event.target.value)])
      }}>
        <option value="marks">Marks distribution</option>
        <option value="rating">Observation ratings</option>
      </select></label>
    </div>
    <div className="table-scroll"><table>
      <thead><tr><th scope="col">{marks ? 'Component' : 'Rating'}</th>
        <th scope="col">{marks ? 'Maximum marks' : 'Grade point'}</th>
        {!marks && <th scope="col">Pass</th>}<th scope="col">Actions</th></tr></thead>
      <tbody>{criteria.map((item, index) => <tr key={index}>
        <td><input aria-label={(marks ? 'Component ' : 'Rating ') + (index + 1)}
          value={item.label} required maxLength={80} disabled={busy}
          onChange={event => update(index, { label: event.target.value })} /></td>
        <td>{marks ? <input aria-label={'Maximum marks ' + (index + 1)} type="number" min="0.01"
          step="0.01" required value={item.maximum} disabled={busy} max={sheet.max_marks}
          onChange={event => update(index, { maximum: event.target.value })} /> :
          <input aria-label={'Grade point ' + (index + 1)} type="number" min="0" step="0.01"
            required value={item.point} disabled={busy} onChange={event => update(index, { point: event.target.value })} />}</td>
        {!marks && <td><input aria-label={'Passing rating ' + (index + 1)} type="checkbox"
          checked={item.passed} disabled={busy} onChange={event => update(index, { passed: event.target.checked })} /></td>}
        <td><button type="button" className="button secondary" disabled={busy || criteria.length === 1}
          onClick={() => setCriteria(items => items.filter((_, i) => i !== index))}>Remove</button></td>
      </tr>)}</tbody>
    </table></div>
    {marks && <p role="status">Allocated {(maximum / 100).toFixed(2)} of {sheet.max_marks} marks.</p>}
    <div className="report-toolbar">
      <button type="button" className="button secondary" disabled={busy || criteria.length === 20}
        onClick={() => setCriteria(items => [...items, emptyItem(mode)])}>{marks ? 'Add component' : 'Add rating'}</button>
      <div className="record-actions">
        <button type="button" className="button secondary" disabled={busy} onClick={cancel}>Cancel</button>
        <button className="button primary" disabled={busy || wrongTotal}>Save setup</button>
      </div>
    </div>
  </form>
}
