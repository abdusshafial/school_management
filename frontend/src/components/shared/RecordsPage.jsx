import { useEffect, useState } from 'react'
import { FileText, Pencil, Plus, Search, Trash2 } from 'lucide-react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthProvider'
import { apiRequest, listRecords } from '../../services/api/client'
import Dialog from '../ui/Dialog'
import { Feedback, Loading } from './Feedback'
import RecordForm from './RecordForm'

const pageSizes = [25, 50, 100]

export default function RecordsPage(props) {
  return <Records key={props.resource.path} {...props} />
}

function Records({ resource }) {
  const { user } = useAuth()
  const [page, setPage] = useState(1)
  const [pageSize, setPageSize] = useState(pageSizes[0])
  const [search, setSearch] = useState('')
  const [query, setQuery] = useState('')
  const [filters, setFilters] = useState({})
  const [revision, reload] = useState(0)
  const [result, setResult] = useState(null)
  const [error, setError] = useState('')
  const [editor, edit] = useState(null)
  const [details, showDetails] = useState(null)
  const [removing, setRemoving] = useState(null)
  const [deleteError, setDeleteError] = useState('')
  const [deleting, setDeleting] = useState(false)
  const Filters = resource.filters
  const filterError = resource.validateFilters?.(filters)
  const canWrite = resource.write?.includes(user.role)
  const filtered = Boolean(query || Object.values(filters).some(value => value !== '' && value != null))

  function clearFilters() {
    setSearch('')
    setQuery('')
    setFilters({})
    setPage(1)
  }

  const showActions = (canWrite && (resource.edit !== false || resource.removable)) || resource.details

  useEffect(() => {
    setResult(null)
    setError('')
    if (filterError) return
    const controller = new AbortController()
    const params = { page, page_size: pageSize, search: query, ...filters }
    const request = resource.list ? resource.list(params, controller.signal) : listRecords(resource.path, params, controller.signal)
    request.then(data => {
      if (!controller.signal.aborted) setResult(data)
    }).catch(failure => {
      if (!controller.signal.aborted) setError(failure.message)
    })
    return () => controller.abort()
  }, [page, pageSize, query, filters, filterError, resource, revision])

  function submitSearch(event) {
    event.preventDefault()
    setPage(1)
    setQuery(search.trim())
  }

  async function deleteRecord() {
    setDeleteError('')
    setDeleting(true)
    try {
      await apiRequest(resource.path + removing.id + '/', { method: 'DELETE' })
      if (page > 1 && result?.results.length === 1) setPage(page - 1)
      reload(value => value + 1)
      setRemoving(null)
    } catch (error) {
      setDeleteError(error.message)
    } finally {
      setDeleting(false)
    }
  }

  return <section className="panel records-panel" aria-label={resource.title}>
    <div className="panel-heading">
      <div><h2>{resource.title}</h2>{result && <p>{result.count.toLocaleString()} {result.count === 1 ? 'record' : 'records'}</p>}</div>
      <div className="record-actions">
        {resource.search && <form className="search" role="search" onSubmit={submitSearch}>
          <input type="search" maxLength={160} aria-label={resource.searchLabel ?? "Search " + resource.title.toLowerCase()} placeholder={resource.searchPlaceholder ?? "Search records"} value={search} onChange={event => { setSearch(event.target.value); if (!event.target.value) { setQuery(''); setPage(1) } }} />
          <button type="submit" className="icon-button" aria-label="Search records"><Search size={18} /></button>
        </form>}
        {filtered && <button type="button" className="button secondary" aria-label="Clear search and filters" onClick={clearFilters}>Clear filters</button>}
        <button type="button" className="button secondary" aria-label={"Refresh " + resource.title.toLowerCase()} disabled={!result}
          onClick={() => { setPage(1); reload(value => value + 1) }}>Refresh</button>
        {canWrite && <button className="button primary" onClick={() => edit({})}><Plus size={18} />Add {resource.singular}</button>}
      </div>
    </div>
    {Filters && <Filters value={filters} invalid={Boolean(filterError)} change={value => { setFilters(value); setPage(1) }} />}
    {filterError ? <Feedback message={filterError} /> : error ? <Feedback message={error} action={() => reload(value => value + 1)} /> : !result ? <Loading /> :
      result.results.length === 0 ? <div className="empty"><FileText size={24} />{filtered ? 'No records match your filters.' : 'No records yet.'}</div> :
        <>
          <div className="table-scroll" role="region" aria-label={resource.title + ' table'} tabIndex={0}><table>
            <thead><tr>{resource.columns.map(column => <th key={column.key} scope="col">{column.label}</th>)}{showActions && <th scope="col">Actions</th>}</tr></thead>
            <tbody>{result.results.map(row => <tr key={row.id}>
              {resource.columns.map(column => <td key={column.key}>{column.render ? column.render(row) : row[column.key] ?? '—'}</td>)}
              {showActions && <td>
                {resource.details && <button className="button text-button" aria-label={(resource.detailsLabel ?? 'View') + ' ' + (row.full_name ?? row.label ?? row.name ?? row.title ?? row.reference ?? '#' + row.id)} onClick={() => showDetails(row)}>{resource.detailsLabel ?? 'View'}</button>}
                {canWrite && resource.edit !== false && <button className="button text-button" aria-label={"Edit " + (row.full_name ?? row.label ?? row.name ?? row.title ?? row.reference ?? "#" + row.id)} onClick={() => edit({ record: row })}><Pencil size={15} />Edit</button>}
                {canWrite && resource.removable && <button className="button text-button delete-action" aria-label={"Delete " + (row.full_name ?? row.label ?? row.name ?? row.title ?? row.reference ?? "#" + row.id)}
                  onClick={() => { setDeleteError(''); setRemoving(row) }}><Trash2 size={15} />Delete</button>}
              </td>}
            </tr>)}</tbody>
          </table></div>
          <nav className="pagination" aria-label="Record pages">
            <span role="status" aria-live="polite">{(page - 1) * pageSize + 1}–{Math.min(result.count, page * pageSize)} of {result.count}</span>
            <label>Rows per page<select value={pageSize} onChange={event => {
              setPageSize(Number(event.target.value))
              setPage(1)
            }}>
              {pageSizes.map(size => <option key={size} value={size}>{size}</option>)}
            </select></label>
            <div><button className="button secondary" aria-label="Previous page" disabled={!result.previous} onClick={() => setPage(value => value - 1)}>Previous</button>
              <button className="button secondary" aria-label="Next page" disabled={!result.next} onClick={() => setPage(value => value + 1)}>Next</button></nav>
          </div>
        </>}
    {editor && <RecordForm resource={resource} record={editor.record} close={() => edit(null)} saved={() => { edit(null); reload(value => value + 1) }} />}
    {removing && <Dialog title={'Delete ' + resource.singular} close={() => setRemoving(null)} busy={deleting}>
      <div className="record-form">
        <p>Delete <strong>{removing.full_name ?? removing.label ?? removing.name ?? removing.title ?? removing.reference ?? '#' + removing.id}</strong>? This action is permanent.</p>
        {deleteError && <Feedback message={deleteError} />}
        <div className="dialog-actions">
          <button className="button secondary" disabled={deleting} onClick={() => setRemoving(null)}>Cancel</button>
          <button className="button primary" disabled={deleting} onClick={deleteRecord}>{deleting ? 'Deleting…' : 'Delete record'}</button>
        </div>
      </div>
    </Dialog>}
    {details && <Dialog title={resource.detailsTitle ?? details.title} close={() => showDetails(null)}>
      {typeof resource.details === 'function' ? resource.details(details, () => reload(value => value + 1)) : <div className="notice-content">{details.body}</div>}
    </Dialog>}
  </section>
}

export function StudentLink({ student }) {
  return <Link className="data-link" to={'/students/' + student.id}>{student.full_name}</Link>
}
