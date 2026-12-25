import { useEffect, useState } from 'react'
import { Feedback, Loading } from '../../../components/shared/Feedback'
import { getStudentFilterOptions } from '../../../services/api/students.api'

export default function StudentFilters({ value, change }) {
  const [options, setOptions] = useState(null)
  const [error, setError] = useState('')
  const [attempt, retry] = useState(0)

  useEffect(() => {
    const controller = new AbortController()
    setError('')
    getStudentFilterOptions(controller.signal).then(data => {
      if (!controller.signal.aborted) setOptions(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [attempt])

  if (error) return <div className="filters"><Feedback message={error} action={() => retry(number => number + 1)} /></div>
  if (!options) return <div className="filters"><Loading label="Loading filters…" /></div>
  const sections = options.sections.filter(section =>
    (!value.class_id || String(section.class_id) === value.class_id) &&
    (!value.year_id || String(section.year_id) === value.year_id)
  )
  return <div className="filters form-grid" role="group" aria-label="Filter students">
    <label>School year<select value={value.year_id ?? ''} onChange={event => change({ ...value, year_id: event.target.value, section_id: '' })}>
      <option value="">All school years</option>
      {options.years.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
    </select></label>
    <label>Class<select value={value.class_id ?? ''} onChange={event => change({ ...value, class_id: event.target.value, section_id: '' })}>
      <option value="">All classes</option>
      {options.classes.map(row => <option key={row.id} value={row.id}>{row.name}</option>)}
    </select></label>
    <label>Section<select value={value.section_id ?? ''} onChange={event => change({ ...value, section_id: event.target.value })}>
      <option value="">All sections</option>
      {sections.map(row => <option key={row.id} value={row.id}>{row.label}</option>)}
    </select></label>
    <label>Status<select value={value.active ?? ''} onChange={event => change({ ...value, active: event.target.value })}>
      <option value="">All statuses</option>
      <option value="true">Active</option>
      <option value="false">Inactive</option>
    </select></label>
  </div>
}
