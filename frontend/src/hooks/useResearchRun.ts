import { useEffect, useRef, useState } from 'react'
import { ApiError, getResearch, startResearch, type ResearchRun } from '../lib/api'

type RequestIssue = { kind: 'start' | 'poll' | 'missing'; message: string }

export function useResearchRun() {
  const [id, setId] = useState<string | null>(null)
  const [run, setRun] = useState<ResearchRun | null>(null)
  const [starting, setStarting] = useState(false)
  const [issue, setIssue] = useState<RequestIssue | null>(null)
  const [pollAttempt, setPollAttempt] = useState(0)
  const startRequest = useRef<AbortController | null>(null)

  useEffect(() => () => startRequest.current?.abort(), [])

  useEffect(() => {
    if (!id) return

    const controller = new AbortController()
    let timer: number | undefined
    async function poll(runId: string) {
      try {
        const next = await getResearch(runId, controller.signal)
        if (controller.signal.aborted) return
        setRun(next)
        if (next.status === 'queued' || next.status === 'running') {
          timer = window.setTimeout(() => void poll(runId), 2000)
        }
      } catch (error) {
        if (controller.signal.aborted) return
        if (error instanceof ApiError && error.status === 404) {
          setIssue({ kind: 'missing', message: 'This run is no longer available. The server may have restarted.' })
        } else {
          setIssue({ kind: 'poll', message: 'Could not check progress. Retry the connection to resume updates.' })
        }
      }
    }

    void poll(id)
    return () => {
      controller.abort()
      window.clearTimeout(timer)
    }
  }, [id, pollAttempt])

  const active = id !== null && issue?.kind !== 'missing'
    && run?.status !== 'completed' && run?.status !== 'failed'

  async function start(topic: string) {
    if (startRequest.current || active) return

    const controller = new AbortController()
    startRequest.current = controller
    setStarting(true)
    setIssue(null)
    setId(null)
    setRun(null)
    try {
      const accepted = await startResearch(topic, controller.signal)
      if (!controller.signal.aborted) setId(accepted.id)
    } catch (error) {
      if (controller.signal.aborted) return
      const message = error instanceof ApiError && error.status === 422
        ? 'Enter a topic with 1 to 500 characters.'
        : 'Could not start research. Check that the API is running and try again.'
      setIssue({ kind: 'start', message })
    } finally {
      startRequest.current = null
      if (!controller.signal.aborted) setStarting(false)
    }
  }

  function retryConnection() {
    setIssue(null)
    setPollAttempt((attempt) => attempt + 1)
  }

  function reset() {
    setId(null)
    setRun(null)
    setIssue(null)
  }

  return { run, starting, active, issue, start, retryConnection, reset }
}
