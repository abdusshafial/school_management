import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { Feedback, Loading } from '../../components/shared/Feedback'
import PageHeader from '../../components/shared/PageHeader'
import StudentRecord from '../../features/students/components/StudentRecord'
import { listAllRecords } from '../../services/api/client'
import { getStudent } from '../../services/api/students.api'

export default function StudentDetailPage() {
  const { id } = useParams()
  const [attempt, retry] = useState(0)
  const [data, setData] = useState(null)
  const [message, setMessage] = useState('')
  useEffect(() => {
    const controller = new AbortController()
    setData(null)
    setMessage('')
    Promise.all([getStudent(id, controller.signal), listAllRecords('enrollments/', { student: id }, controller.signal)])
      .then(([student, enrollments]) => { if (!controller.signal.aborted) setData({ student, enrollments }) })
      .catch(error => { if (!controller.signal.aborted) setMessage(error.message) })
    return () => controller.abort()
  }, [id, attempt])
  return <>
    <Link className="text-link" to="/students/directory">Student directory</Link>
    {message ? <Feedback message={message} action={() => retry(value => value + 1)} /> : !data ? <Loading /> :
      <><PageHeader title={data.student.full_name} /><StudentRecord {...data} /></>}
  </>
}
