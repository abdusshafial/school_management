import { useEffect, useState } from 'react'

export function useExamOptions(load, selection) {
  const [data, setData] = useState(null)
  const [attempt, setAttempt] = useState(0)
  useEffect(() => {
    if (selection === null || selection === '') return
    const controller = new AbortController()
    const pending = selection === undefined ? load(controller.signal) : load(selection, controller.signal)
    pending.then(rows => {
      if (!controller.signal.aborted) setData({ selection, attempt, rows })
    }).catch(error => {
      if (!controller.signal.aborted) setData({ selection, attempt, error: error.message })
    })
    return () => controller.abort()
  }, [load, selection, attempt])
  return {
    ...(data?.selection === selection && data?.attempt === attempt ? data : null),
    retry: () => setAttempt(value => value + 1),
  }
}
