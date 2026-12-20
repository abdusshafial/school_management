import { useEffect, useState } from 'react'
import ModuleLayout from '../../components/shared/ModuleLayout'
import { Feedback, Loading } from '../../components/shared/Feedback'
import { dateLabel, dateTimeLabel, schoolDate } from '../../components/shared/format'
import Status from '../../components/ui/Status'
import { office } from '../../routes/navigation'
import { apiRequest } from '../../services/api/client'
import { column, field, reference } from '../fields'

const intakes = 'admissions/intakes/'
const applications = 'admissions/applications/'
const statuses = {
  pending: { label: 'Pending', tone: 'warning' },
  verified: { label: 'Verified', tone: 'neutral', action: 'Verify' },
  approved: { label: 'Approved', tone: 'positive', action: 'Approve' },
  rejected: { label: 'Rejected', tone: 'negative', action: 'Reject' },
}

export default function AdmissionsPage() {
  return <ModuleLayout title="Admissions" description="Open classes for admission and review applications."
    tabs={[['setup', 'Admission setup'], ['applications', 'Applications']]} />
}

function ApplicationStatus({ status }) {
  const { label, tone } = statuses[status]
  return <Status tone={tone}>{label}</Status>
}

function ApplicationFilters({ value, change }) {
  return <div className="filters form-grid">
    <label>Status<select value={value.status ?? ''} onChange={event => change({ status: event.target.value })}>
      <option value="">All statuses</option>
      {Object.entries(statuses).map(([key, { label }]) => <option key={key} value={key}>{label}</option>)}
    </select></label>
  </div>
}

function ApplicationDetails({ id, refresh }) {
  const path = applications + id + '/'
  const [application, setApplication] = useState(null)
  const [photo, setPhoto] = useState('')
  const [loadError, setLoadError] = useState('')
  const [decisionError, setDecisionError] = useState('')
  const [retry, setRetry] = useState(0)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    let photoUrl
    Promise.all([
      apiRequest(path, { signal: controller.signal }),
      apiRequest(path + 'photo/', { signal: controller.signal, responseType: 'blob' }),
    ]).then(([record, blob]) => {
      if (controller.signal.aborted) return
      photoUrl = URL.createObjectURL(blob)
      setPhoto(photoUrl)
      setApplication(record)
    }).catch(error => {
      if (!controller.signal.aborted) setLoadError(error.message)
    })
    return () => {
      controller.abort()
      if (photoUrl) URL.revokeObjectURL(photoUrl)
    }
  }, [path, retry])

  async function decide(status) {
    if (saving) return
    if (['approved', 'rejected'].includes(status) &&
      !window.confirm(statuses[status].action + ' the application for ' + application.full_name + '?')) return
    setSaving(true)
    setDecisionError('')
    try {
      const result = await apiRequest(path + 'decision/', { method: 'PATCH', body: { status } })
      setApplication(current => ({ ...current, ...result }))
      refresh()
    } catch (error) {
      setDecisionError(error.message)
    } finally {
      setSaving(false)
    }
  }

  if (loadError) return <Feedback message={loadError} action={() => { setLoadError(''); setRetry(value => value + 1) }} />
  if (!application) return <Loading label="Loading application..." />

  return <div className="record-form">
    <img className="admission-photo" src={photo} alt="Applicant photo" />
    <dl className="form-grid admission-details">
      <div><dt>Applicant</dt><dd>{application.full_name}</dd></div>
      <div><dt>Intake</dt><dd>{application.intake_label}</dd></div>
      <div><dt>Date of birth</dt><dd>{dateLabel(application.date_of_birth)}</dd></div>
      <div><dt>Birth registration or ID number</dt><dd>{application.identity_number}</dd></div>
      <div><dt>Guardian</dt><dd>{application.guardian_name}</dd></div>
      <div><dt>Guardian phone</dt><dd>{application.guardian_phone}</dd></div>
      <div className="wide-field"><dt>Address</dt><dd>{application.address}</dd></div>
      <div><dt>Previous school</dt><dd>{application.previous_school || '—'}</dd></div>
      <div><dt>Status</dt><dd><ApplicationStatus status={application.status} /></dd></div>
    </dl>
    {decisionError && <Feedback message={decisionError} />}
    {application.next_statuses.length > 0 && <div className="dialog-actions" aria-busy={saving}>
      {saving && <span role="status">Saving decision.</span>}
      {application.next_statuses.map(status => <button key={status} type="button" disabled={saving}
        className={'button ' + (status === 'rejected' ? 'secondary' : 'primary')} onClick={() => decide(status)}>
        {statuses[status].action}
      </button>)}
    </div>}
  </div>
}

export const admissionRecords = {
  setup: {
    path: intakes, title: 'Admission setup', singular: 'intake', write: office, partialUpdate: true,
    columns: [
      column('year_name', 'School year'), column('class_name', 'Class'),
      column('is_open', 'Applications', row => <Status tone={row.is_open ? 'positive' : 'neutral'}>{row.is_open ? 'Open' : 'Closed'}</Status>),
    ],
    fields: [
      reference('year', 'School year', 'academic/years/', { fixed: true }),
      reference('class_level', 'Class', 'academic/classes/', { fixed: true }),
      field('is_open', 'Accept applications', { type: 'boolean' }),
    ],
  },
  applications: {
    path: applications, title: 'Admission applications', singular: 'application', write: office,
    edit: false, multipart: true, search: true, searchPlaceholder: 'Search by applicant name', filters: ApplicationFilters,
    details: (row, refresh) => <ApplicationDetails id={row.id} refresh={refresh} />,
    detailsLabel: 'Review', detailsTitle: 'Review application',
    columns: [
      column('full_name', 'Applicant'), column('intake_label', 'School year / class'),
      column('submitted_at', 'Submitted', row => dateTimeLabel(row.submitted_at)),
      column('status', 'Status', row => <ApplicationStatus status={row.status} />),
    ],
    fields: [
      reference('intake', 'School year / class', intakes, { query: { accepting: true }, emptyOptions: 'Open an intake in Admission setup' }),
      field('full_name', 'Student name', { maxLength: 150, trim: true }),
      field('date_of_birth', 'Date of birth', { type: 'date', max: schoolDate }),
      field('photo', 'Student photo', { type: 'file', accept: 'image/jpeg,image/png', maxBytes: 2 * 1024 * 1024, hint: 'JPEG or PNG, up to 2 MB.' }),
      field('identity_number', 'Birth registration or ID number', { maxLength: 40, trim: true }),
      field('guardian_name', 'Guardian name', { maxLength: 150, trim: true }),
      field('guardian_phone', 'Guardian phone', { type: 'tel', maxLength: 30, trim: true }),
      field('previous_school', 'Previous school (if applicable)', { required: false, maxLength: 200, trim: true }),
      field('address', 'Address', { type: 'textarea', maxLength: 500, trim: true }),
    ],
  },
}
