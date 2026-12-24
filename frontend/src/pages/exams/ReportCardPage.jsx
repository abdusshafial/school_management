import { useEffect, useState } from 'react'
import { Printer } from 'lucide-react'
import { Link, useParams } from 'react-router-dom'
import { Feedback, Loading } from '../../components/shared/Feedback'
import ReportCard from '../../features/exams/components/ReportCard'
import { getReportCard } from '../../services/api/exams.api'

export default function ReportCardPage() {
  const { id } = useParams()
  const [data, setData] = useState(null)
  const [attempt, retry] = useState(0)
  useEffect(() => {
    const controller = new AbortController()
    getReportCard(id, controller.signal).then(result => {
      if (!controller.signal.aborted) setData({ id, result })
    }).catch(error => {
      if (!controller.signal.aborted) setData({ id, error: error.message })
    })
    return () => controller.abort()
  }, [id, attempt])

  const displayed = data?.id === id ? data : null
  return <>
    <div className="report-toolbar">
      <Link className="text-link" to="/exams/report-cards">All report cards</Link>
      {displayed?.result && <button type="button" className="button primary" aria-label="Print or save report card as PDF" onClick={() => window.print()}>
        <Printer size={17} />Print / Save PDF
      </button>}
    </div>
    {displayed?.error ? <div role="alert"><Feedback message={displayed.error} action={() => { setData(null); retry(value => value + 1) }} /></div> :
      displayed?.result ? <ReportCard result={displayed.result} /> : <Loading label="Loading report card…" />}
  </>
}
