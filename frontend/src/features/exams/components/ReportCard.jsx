import Status from '../../../components/ui/Status'
import { dateTimeLabel } from '../../../components/shared/format'

function subjectPercentage(row) {
  if (row.mode === 'rating') return '—'
  if (row.status === 'absent') return '0.00%'
  const maximum = Number(row.max_marks)
  return maximum > 0 ? (Number(row.marks) / maximum * 100).toFixed(2) + '%' : '—'
}

export default function ReportCard({ result }) {
  const marked = result.breakdown.filter(row => row.mode !== 'rating')
  const maximum = marked.reduce((total, row) => total + Number(row.max_marks), 0)
  const absentCount = result.breakdown.filter(row => row.status === 'absent').length
  const percentage = result.percentage ?? (maximum > 0 ? (Number(result.total_marks) / maximum * 100).toFixed(2) : null)
  const cgpa = result.cgpa?.value != null ? result.cgpa.value + ' / ' + result.cgpa.scale : '—'

  return <article className="panel report-card" aria-labelledby="report-title">
    <header className="report-heading">
      <div><p>School Desk · {result.year_name}</p><h2 id="report-title">{result.exam_title} report card</h2></div>
      <Status tone={result.published_at ? 'positive' : 'warning'}>{result.published_at ? 'Published' : 'Draft'}</Status>
    </header>
    <dl className="report-metadata">
      <div><dt>Student</dt><dd>{result.student_name || '—'}</dd></div>
      <div><dt>Student ID</dt><dd>{result.student_number || '—'}</dd></div>
      <div><dt>Section</dt><dd>{result.section_label || '—'}</dd></div>
      <div><dt>Roll number</dt><dd>{result.roll_no ?? '—'}</dd></div>
      <div><dt>Grading scale</dt><dd>{result.grading_scale || '—'}</dd></div>
      <div><dt>{result.published_at ? 'Published' : 'Calculated'}</dt>
        <dd>{dateTimeLabel(result.published_at ?? result.calculated_at)}</dd></div>
    </dl>
    <div className="table-scroll report-table"><table>
      <caption className="report-table-caption">Subject marks and grades</caption>
      <thead><tr><th scope="col">Subject</th><th scope="col">Marks</th><th scope="col">Score %</th>
        <th scope="col">Pass mark</th><th scope="col">Grade</th><th scope="col">Point</th><th scope="col">Weight</th></tr></thead>
      <tbody>{result.breakdown.map(row => <tr key={row.paper_id}>
        <th scope="row">{row.subject_name}</th>
        <td>{row.status === 'absent' ? 'Absent' : row.mode === 'rating' ? '—' : row.marks + ' / ' + row.max_marks}</td>
        <td>{subjectPercentage(row)}</td>
        <td>{row.mode === 'rating' ? '—' : row.pass_marks}</td><td>{row.letter}</td><td>{row.point}</td><td>{row.weight}</td>
      </tr>)}</tbody>
    </table></div>
    <dl className="attendance-summary report-totals" aria-label="Result summary">
      {marked.length > 0 && <div><dt>Total marks</dt><dd>{result.total_marks} / {maximum.toLocaleString('en-BD')}</dd></div>}
      {percentage != null && <div><dt>Percentage</dt><dd>{percentage}%</dd></div>}
      <div><dt>Exam GPA</dt><dd>{result.gpa}</dd></div>
      <div><dt>CGPA</dt><dd>{cgpa}</dd></div>
      <div><dt>Absent papers</dt><dd>{absentCount}</dd></div>
      <div><dt>Result</dt><dd className={result.passed ? 'result-pass' : 'result-fail'}>{result.passed ? 'Passed' : 'Failed'}</dd></div>
    </dl>
    {result.cgpa && <p className="report-note">CGPA includes {result.cgpa.sessions} published {result.cgpa.sessions === 1 ? 'exam' : 'exams'} on the same point scale through this report’s publication date.</p>}
  </article>
}
