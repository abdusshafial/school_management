import { useEffect, useMemo, useState } from 'react'
import Dialog from '../ui/Dialog'
import { Feedback, Loading } from './Feedback'
import { schoolDateTimeValue } from './format'
import { apiRequest, listAllRecords } from '../../services/api/client'

function initialValue(field, record) {
  const fallback = typeof field.default === 'function' ? field.default() : field.default
  const value = record?.[field.key] ?? fallback
  if (field.type === 'multi') return (value ?? []).map(String)
  if (field.type === 'boolean') return value ?? false
  if (field.type === 'file') return null
  if (field.type === 'datetime-local') return schoolDateTimeValue(value)
  return value == null ? '' : String(value)
}

function requestValue(field, value) {
  if (field.type === 'reference') return value ? Number(value) : null
  if (field.type === 'multi') return value.map(Number)
  if (field.type === 'datetime-local') return value ? value + ':00+06:00' : null
  if (field.type === 'date' && !value) return null
  if ((field.emptyAsNull || (field.type === 'number' && field.required === false)) && !value.trim()) return null
  if (field.trim) return value.trim()
  return value
}

export default function RecordForm({ resource, record, close, saved }) {
  const fields = useMemo(() => resource.fields.filter(field =>
    !record || (!field.fixed && (!field.visibleOnEdit || field.visibleOnEdit(record)))
  ), [resource, record])
  const [initialValues] = useState(() => Object.fromEntries(fields.map(field => [field.key, initialValue(field, record)])))
  const [values, setValues] = useState(initialValues)
  const [options, setOptions] = useState(null)
  const [attempt, retry] = useState(0)
  const [loadError, setLoadError] = useState('')
  const [saveError, setSaveError] = useState('')
  const [fieldErrors, setFieldErrors] = useState({})
  const [pending, setPending] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    setOptions(null)
    setLoadError('')
    Promise.all(fields.filter(field => field.from).map(async field => {
      const records = await listAllRecords(field.from, field.query, controller.signal)
      const available = field.filterOptions ? records.filter(field.filterOptions) : records
      return [field.key, available.map(row => ({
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
    setFieldErrors(previous => previous[key] ? { ...previous, [key]: undefined } : previous)
  }

  function requestClose() {
    if (pending) return
    const dirty = JSON.stringify(values) !== JSON.stringify(initialValues)
    if (!dirty || window.confirm('Discard unsaved record changes?')) close()
  }

  async function submit(event) {
    event.preventDefault()
    if (pending) return
    setSaveError('')
    const visible = fields.filter(field => record || !field.visibleIf || field.visibleIf(values))
    const invalid = {}
    for (const field of visible) {
      if (field.required !== false && ['text', 'textarea', 'tel'].includes(field.type ?? 'text') && !values[field.key].trim()) {
        invalid[field.key] = 'Enter ' + field.label.toLowerCase() + '.'
      }
      if (field.maxBytes && values[field.key]?.size > field.maxBytes) {
        invalid[field.key] = 'Choose a file within the stated size limit.'
      }
    }
    Object.assign(invalid, resource.validate?.(values))
    setFieldErrors(invalid)
    if (Object.keys(invalid).length) return
    const path = record ? resource.path + record.id + '/' : resource.path
    const changed = visible.filter(field => !record || !resource.partialUpdate ||
      JSON.stringify(requestValue(field, values[field.key])) !== JSON.stringify(requestValue(field, initialValues[field.key])))
    if (changed.length === 0) {
      close()
      return
    }
    const entries = changed.map(field => [field.key, requestValue(field, values[field.key])])
    let body = Object.fromEntries(entries)
    if (resource.multipart) {
      body = new FormData()
      for (const [key, value] of entries) {
        if (value != null) body.append(key, value)
      }
    }
    setPending(true)
    try {
      await apiRequest(path, { method: record ? 'PATCH' : 'POST', body })
      saved()
    } catch (error) {
      const errors = error.status === 400 ? Object.fromEntries(visible.flatMap(({ key }) => {
        const messages = error.data?.[key]
        return Array.isArray(messages) && messages.length && messages.every(message => typeof message === 'string')
          ? [[key, messages.join(' ')]] : []
      })) : {}
      setFieldErrors(errors)
      if (!Object.keys(errors).length || Object.keys(error.data ?? {}).some(key => !Object.hasOwn(errors, key))) {
        setSaveError(error.message)
      }
      setPending(false)
    }
  }

  return <Dialog title={(record ? 'Edit ' : 'Add ') + resource.singular} close={requestClose} busy={pending}>
    {loadError ? <Feedback message={loadError} action={() => retry(value => value + 1)} /> : options === null ? <Loading label="Loading form…" /> :
      <form className="record-form" onSubmit={submit}>
        <fieldset className="form-grid" disabled={pending}>
          {fields.filter(field => record || !field.visibleIf || field.visibleIf(values)).map(field => <FormField key={field.key} field={field} value={values[field.key]} options={options[field.key]} change={setValue} error={fieldErrors[field.key]} />)}
        </fieldset>
        {saveError && <Feedback message={saveError} />}
        <div className="dialog-actions">
          <button type="button" className="button secondary" disabled={pending} onClick={requestClose}>Cancel</button>
          <button className="button primary" disabled={pending}>{pending ? 'Saving…' : 'Save record'}</button>
        </div>
      </form>}
  </Dialog>
}

function FormField({ field, value, options, change, error }) {
  const { key, label, type = 'text', required = true } = field
  const invalid = error ? { 'aria-invalid': true, 'aria-describedby': key + '-error' } : {}
  const feedback = error && <small className="field-error" id={key + '-error'} role="alert">{error}</small>
  if (type === 'boolean') return <label className="checkbox-label"><input type="checkbox" checked={value} {...invalid} onChange={event => change(key, event.target.checked)} />{label}{feedback}</label>
  if (type === 'textarea') return <label className="wide-field">{label}<textarea {...invalid} rows={5} maxLength={field.maxLength} value={value} required={required} onChange={event => change(key, event.target.value)} />{feedback}</label>
  if (type === 'file') return <label>{label}<input {...invalid} type="file" accept={field.accept} required={required}
    onChange={event => change(key, event.target.files[0] ?? null)} />{field.hint && <small>{field.hint}</small>}{feedback}</label>
  if (type === 'select' || type === 'reference' || type === 'multi') {
    const multiple = type === 'multi'
    const choices = options ?? field.options ?? []
    const placeholder = choices.length === 0 && field.emptyOptions ? field.emptyOptions : required ? 'Select an option' : 'None'
    return <label>{label}<select {...invalid} value={value} multiple={multiple} required={required && !multiple}
      onChange={event => change(key, multiple ? Array.from(event.target.selectedOptions, option => option.value) : event.target.value)}>
      {!multiple && <option value="">{placeholder}</option>}
      {choices.map(option => <option key={option.value} value={option.value}>{option.label}</option>)}
    </select>{multiple && <small>Hold Ctrl or Command to select more than one.</small>}{feedback}</label>
  }
  return <label>{label}<input {...invalid} type={type} value={value} required={required} maxLength={field.maxLength} step={field.step}
    min={field.min} max={typeof field.max === 'function' ? field.max() : field.max} onChange={event => change(key, event.target.value)} />{type === 'datetime-local' && <small>Dhaka time</small>}{feedback}</label>
}
