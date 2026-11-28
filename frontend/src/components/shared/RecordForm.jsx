import { useEffect, useMemo, useState } from 'react'
import Dialog from '../ui/Dialog'
import { Feedback, Loading } from './Feedback'
import { schoolDateTimeValue } from './format'
import { apiRequest, listAllRecords } from '../../services/api/client'

function initialValue(field, record) {
  const value = record?.[field.key] ?? field.default
  if (field.type === 'multi') return (value ?? []).map(String)
  if (field.type === 'boolean') return value ?? false
  if (field.type === 'datetime-local') return schoolDateTimeValue(value)
  return value == null ? '' : String(value)
}

function requestValue(field, value) {
  if (field.type === 'reference') return value ? Number(value) : null
  if (field.type === 'multi') return value.map(Number)
  if (field.type === 'datetime-local') return value ? value + ':00+06:00' : null
  if (field.type === 'date' && !value) return null
  return value
}

export default function RecordForm({ resource, record, close, saved }) {
  const fields = useMemo(() => resource.fields.filter(field => !record || !field.fixed), [resource, record])
  const [values, setValues] = useState(() => Object.fromEntries(fields.map(field => [field.key, initialValue(field, record)])))
  const [options, setOptions] = useState(null)
  const [attempt, retry] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [saveError, setSaveError] = useState('')
  const [pending, setPending] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setOptions(null)
    setLoadError('')
    Promise.all(fields.filter(field => field.from).map(async field => {
      const records = await listAllRecords(field.from, field.query, controller.signal)
      return [field.key, records.map(row => ({
        value: String(row.id),
        label: field.labelFor ? field.labelFor(row) : row.label ?? row.name ?? row.full_name ?? row.id,
      }))]
    })).then(items => {
      if (!controller.signal.aborted) setOptions(Object.fromEntries(items))
    }).catch(error => {
      if (!controller.signal.aborted) setLoadError(error.message)
    })
    return () => controller.abort()
  }, [attempt, fields])

  function setValue(key, value) {
    setValues(previous => ({ ...previous, [key]: value }))
  }

  async function submit(event) {
    event.preventDefault()
    setPending(true)
    setSaveError('')
    const path = record ? resource.path + record.id + '/' : resource.path
    const body = Object.fromEntries(fields.map(field => [field.key, requestValue(field, values[field.key])]))
    try {
      await apiRequest(path, { method: record ? 'PATCH' : 'POST', body })
      saved()
    } catch (error) {
      setSaveError(error.message)
      setPending(false)
    }
  }

  return <Dialog title={(record ? 'Edit ' : 'Add ') + resource.singular} close={pending ? () => {} : close}>
    {loadError ? <Feedback message={loadError} action={() => retry(value => value + 1)} /> : options === null ? <Loading label="Loading form…" /> :
      <form className="record-form" onSubmit={submit}>
        <div className="form-grid">
          {fields.map(field => <FormField key={field.key} field={field} value={values[field.key]} options={options[field.key]} change={setValue} />)}
        </div>
        {saveError && <Feedback message={saveError} />}
        <div className="dialog-actions">
          <button type="button" className="button secondary" disabled={pending} onClick={close}>Cancel</button>
          <button className="button primary" disabled={pending}>{pending ? 'Saving…' : 'Save record'}</button>
        </div>
      </form>}
  </Dialog>
}

function FormField({ field, value, options, change }) {
  const { key, label, type = 'text', required = true } = field
  if (type === 'boolean') return <label className="checkbox-label"><input type="checkbox" checked={value} onChange={event => change(key, event.target.checked)} />{label}</label>
  if (type === 'textarea') return <label className="wide-field">{label}<textarea rows={5} maxLength={field.maxLength} value={value} required={required} onChange={event => change(key, event.target.value)} /></label>
  if (type === 'select' || type === 'reference' || type === 'multi') {
    const multiple = type === 'multi'
    return <label>{label}<select value={value} multiple={multiple} required={required && !multiple}
      onChange={event => change(key, multiple ? Array.from(event.target.selectedOptions, option => option.value) : event.target.value)}>
      {!multiple && <option value="">{required ? 'Select an option' : 'None'}</option>}
      {(options ?? field.options ?? []).map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>{multiple && <small>Hold Ctrl or Command to select more than one.</small>}</label>
  }
  return <label>{label}<input type={type} value={value} required={required} maxLength={field.maxLength} step={field.step}
    min={field.min} onChange={event => change(key, event.target.value)} />{type === 'datetime-local' && <small>Dhaka time</small>}</label>
}
