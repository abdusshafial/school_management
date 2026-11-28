import { useEffect, useRef } from 'react'
import { X } from 'lucide-react'

export default function Dialog({ title, close, children }) {
  const ref = useRef(null)
  useEffect(() => {
    const dialog = ref.current
    dialog.showModal()
    return () => dialog.close()
  }, [])
  return <dialog ref={ref} className="dialog" aria-labelledby="dialog-title" onCancel={event => { event.preventDefault(); close() }}>
    <div className="dialog-heading"><h2 id="dialog-title">{title}</h2><button className="icon-button" aria-label="Close" onClick={close}><X size={20} /></button></div>
    {children}
  </dialog>
}
