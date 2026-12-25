export function Feedback({ message, action, actionLabel = 'Try again' }) {
  return <div className="feedback" role="alert"><span>{message}</span>{action && <button type="button" className="button secondary" onClick={action}>{actionLabel}</button>}</div>
}

export function Loading({ label = 'Loading…' }) {
  return <div className="empty" role="status" aria-live="polite" aria-atomic="true">{label}</div>
}
