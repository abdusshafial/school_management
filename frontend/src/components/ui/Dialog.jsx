import { useEffect, useId, useRef } from 'react'
import { X } from 'lucide-react'

export default function Dialog({ title, close, children, busy = false }) {
  const ref = useRef(null)
  const titleId = useId()
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return <dialog ref={ref} className="dialog" aria-labelledby={titleId}
    onClick={event => { if (event.target === ref.current && !busy) close() }}
    onCancel={event => { event.preventDefault(); if (!busy) close() }}>
    <div className="dialog-heading"><h2 id={titleId}>{title}</h2><button type="button" className="icon-button" aria-label="Close" disabled={busy} onClick={close}><X size={20} /></button></div>
    {children}
  </dialog>
}
