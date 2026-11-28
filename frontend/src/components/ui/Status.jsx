export default function Status({ tone = 'neutral', children }) {
  return <span className={'status status-' + tone}>{children}</span>
}
