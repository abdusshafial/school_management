import { useEffect, useState } from 'react'
import { FileText, Pencil, Plus, Search } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthProvider'
import { listRecords } from '../../services/api/client'
import Dialog from '../ui/Dialog'
import { Feedback, Loading } from './Feedback'
import RecordForm from './RecordForm'

const pageSize = 25

export default function RecordsPage(props) {
  return <Records key={props.resource.path} {...props} />
}

function Records({ resource }) {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [revision, reload] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [editor, edit] = useState(null)
  const [details, showDetails] = useState(null)
  const canWrite = resource.write?.includes(user.role)

  useEffect(() => {
    const controller = new AbortController()
    setResult(null)
    setError('')
    const params = { page, page_size: pageSize, search: query }
    const request = resource.list ? resource.list(params, controller.signal) : listRecords(resource.path, params, controller.signal)
    request.then(data => {
      if (!controller.signal.aborted) setResult(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [page, query, resource, revision])

  function submitSearch(event) {
    event.preventDefault()
    setPage(1)
    setQuery(search.trim())
  }

  return <section className="panel records-panel" aria-label={resource.title}>
    <div className="panel-heading">
      <div><h2>{resource.title}</h2>{result && <p>{result.count.toLocaleString()} {result.count === 1 ? 'record' : 'records'}</p>}</div>
      <div className="record-actions">
        {resource.search && <form className="search" role="search" onSubmit={submitSearch}>
          <input type="search" aria-label="Search students" placeholder="Search by name or ID" value={search} onChange={event => { setSearch(event.target.value); if (!event.target.value) { setQuery(''); setPage(1) } }} />
          <button className="icon-button" aria-label="Search"><Search size={18} /></button>
        </form>}
        {canWrite && <button className="button primary" onClick={() => edit({})}><Plus size={18} />Add {resource.singular}</button>}
      </div>
    </div>
    {error ? <Feedback message={error} action={() => reload(value => value + 1)} /> : !result ? <Loading /> :
      result.results.length === 0 ? <div className="empty"><FileText size={24} />{query ? 'No records match your search.' : 'No records yet.'}</div> :
        <>
          <div className="table-scroll"><table>
            <thead><tr>{resource.columns.map(column => <th key={column.key} scope="col">{column.label}</th>)}{(canWrite && resource.edit !== false || resource.details) && <th scope="col">Actions</th>}</tr></thead>
            <tbody>{result.results.map(row => <tr key={row.id}>
              {resource.columns.map(column => <td key={column.key}>{column.render ? column.render(row) : row[column.key] ?? '—'}</td>)}
              {(canWrite && resource.edit !== false || resource.details) && <td>
                {resource.details && <button className="button text-button" onClick={() => showDetails(row)}>{resource.detailsLabel ?? 'View'}</button>}
                {canWrite && resource.edit !== false && <button className="button text-button" onClick={() => edit({ record: row })}><Pencil size={15} />Edit</button>}
              </td>}
            </tr>)}</tbody>
          </table></div>
          <div className="pagination">
            <span>{(page - 1) * pageSize + 1}–{Math.min(result.count, page * pageSize)} of {result.count}</span>
            <div><button className="button secondary" disabled={!result.previous} onClick={() => setPage(value => value - 1)}>Previous</button>
              <button className="button secondary" disabled={!result.next} onClick={() => setPage(value => value + 1)}>Next</button></div>
          </div>
        </>}
    {editor && <RecordForm resource={resource} record={editor.record} close={() => edit(null)} saved={() => { edit(null); reload(value => value + 1) }} />}
    {details && <Dialog title={resource.detailsTitle ?? details.title} close={() => showDetails(null)}>
      {typeof resource.details === 'function' ? resource.details(details) : <div className="notice-content">{details.body}</div>}
    </Dialog>}
  </section>
}

export function StudentLink({ student }) {
  return <Link className="data-link" to={'/students/' + student.id}>{student.full_name}</Link>
}
