export function Feedback({ message, action, actionLabel = 'Try again' }) {
  return <div className="feedback" role="alert"><span>{message}</span>{action && <button type="button" className="button secondary" onClick={action}>{actionLabel}</button>}</div>
}

export function Loading({ label = 'Loading\u2026' }) {
  return <div className="empty loading-state" role="status" aria-live="polite" aria-atomic="true"><span className="loading-spinner" aria-hidden="true" />{label}</div>
}
