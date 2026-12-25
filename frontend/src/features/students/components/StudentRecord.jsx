import Status from '../../../components/ui/Status'
import { dateLabel } from '../../../components/shared/format'

export default function StudentRecord({ student, enrollments }) {
  return <>
    <section className="panel profile-panel" aria-label="Student profile">
      <dl>
        <div><dt>Student ID</dt><dd>{student.student_number}</dd></div>
        {Object.hasOwn(student, 'date_of_birth') && <div><dt>Date of birth</dt><dd>{dateLabel(student.date_of_birth)}</dd></div>}
        <div><dt>Class</dt><dd>{student.placement?.class_name ?? '—'}</dd></div>
        <div><dt>Section</dt><dd>{student.placement?.section_name ?? '—'}</dd></div>
        <div><dt>School year</dt><dd>{student.placement?.year_name ?? '—'}</dd></div>
        <div><dt>Roll number</dt><dd>{student.placement?.roll_no ?? '—'}</dd></div>
        <div><dt>Status</dt><dd><Status tone={student.is_active ? 'positive' : 'neutral'}>{student.is_active ? 'Active' : 'Inactive'}</Status></dd></div>
      </dl>
    </section>
    <section className="panel" aria-label="Enrollment history">
      <div className="panel-heading"><h2>Enrollment history</h2></div>
      {enrollments.length === 0 ? <div className="empty">No enrollments yet.</div> :
        <ul className="activity-list">{enrollments.map(row => <li key={row.id}>
          <div><strong>{row.section_label}</strong><small>Joined {dateLabel(row.joined_on)}{row.roll_no != null && ' · Roll ' + row.roll_no}</small></div>
          <Status tone={row.is_active ? 'positive' : 'neutral'}>{row.is_active ? 'Active' : 'Inactive'}</Status>
        </li>)}</ul>}
    </section>
  </>
}
