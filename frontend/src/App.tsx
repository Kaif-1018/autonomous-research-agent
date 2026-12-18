import { useRef, useState, type FormEvent } from 'react'
import { ArrowRight, CircleAlert, LoaderCircle, Orbit, RotateCcw } from 'lucide-react'
import Pipeline, { stageDetails } from './components/Pipeline'
import Results from './components/Results'
import { useResearchRun } from './hooks/useResearchRun'

const examples = ['Quantum computing', 'Grid-scale energy storage', 'AI in education']
const topicLimit = 500

export default function App() {
  const [topic, setTopic] = useState('')
  const [validation, setValidation] = useState<string | null>(null)
  const topicInput = useRef<HTMLTextAreaElement>(null)
  const { run, starting, active, issue, start, retryConnection, reset } = useResearchRun()
  const busy = starting || active
  const length = [...topic].length
  const failedStage = run?.error?.stage
  const runningStage = run?.stages.find(({ status }) => status === 'running')?.stage
  const canReset = !busy && (run !== null || issue?.kind === 'missing')

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!topic.trim() || length > topicLimit) {
      setValidation(!topic.trim() ? 'Enter a research topic to continue.' : 'Use 500 characters or fewer.')
      topicInput.current?.focus()
      return
    }
    setValidation(null)
    void start(topic.trim())
  }

  function selectExample(example: string) {
    setTopic(example)
    setValidation(null)
    topicInput.current?.focus()
  }

  function newResearch() {
    reset()
    setTopic('')
    setValidation(null)
    topicInput.current?.focus()
  }

  let status = ''
  if (starting || (active && !run)) status = 'Starting research…'
  if (run?.status === 'queued') status = 'Waiting for a research worker…'
  if (run?.status === 'running') status = runningStage
    ? `${stageDetails[runningStage].title} in progress…`
    : 'Research in progress…'
  if (run?.status === 'completed') status = 'Research complete.'

  return (
    <>
      <header className="topbar">
        <div className="shell topbar-inner">
          <div className="wordmark">
            <span className="brand-icon"><Orbit aria-hidden="true" size={22} /></span>
            <span>Deep <span className="wordmark-accent">Brief</span></span>
          </div>
        </div>
      </header>
      <main className="shell">
        <div className="intro">
          <h1>Research a topic</h1>
          <p>Follow your research from web search to a cited report and critique.</p>
        </div>
        <div className="workspace">
          <section className="panel composer" aria-label="Start research">
            <form onSubmit={submit}>
              <label htmlFor="topic">Research topic</label>
              <textarea
                id="topic"
                ref={topicInput}
                rows={4}
                value={topic}
                onChange={(event) => { setTopic(event.target.value); setValidation(null) }}
                placeholder="e.g. What limits the adoption of grid-scale batteries?"
                aria-invalid={Boolean(validation)}
                aria-describedby={validation ? 'topic-limit topic-error' : 'topic-limit'}
                readOnly={busy}
              />
              <div className="field-meta">
                {validation && <span id="topic-error" className="field-error" role="alert">{validation}</span>}
                <span id="topic-limit" className={length > topicLimit ? 'over-limit' : undefined}>{length} / {topicLimit}</span>
              </div>
              <div className="form-actions">
                <button className="primary-button" type="submit" disabled={busy}>
                  {busy ? <LoaderCircle className="spin" aria-hidden="true" size={18} /> : <ArrowRight aria-hidden="true" size={18} />}
                  {starting ? 'Starting…' : active ? 'Run in progress' : 'Run research'}
                </button>
                {canReset && <button type="button" className="secondary-button" onClick={newResearch}>New research</button>}
              </div>
            </form>
            <div className="examples">
              <p>Try a topic</p>
              <div className="chips">
                {examples.map((example) => (
                  <button type="button" key={example} disabled={busy} onClick={() => selectExample(example)}>{example}</button>
                ))}
              </div>
            </div>
          </section>
          <Pipeline run={run} />
        </div>
        <div role="status" className="run-status">{!issue && status}</div>
        {(issue || run?.status === 'failed') && (
          <div className="notice" role="alert">
            <CircleAlert aria-hidden="true" size={19} />
            <div>
              <strong>{issue?.message ?? (failedStage ? `${stageDetails[failedStage].title} stage failed.` : 'Research failed.')}</strong>
              {!issue && <p>You can run the topic again. Any completed results are below.</p>}
            </div>
            {issue?.kind === 'poll' && (
              <button type="button" className="secondary-button" onClick={retryConnection}>
                <RotateCcw aria-hidden="true" size={15} /> Retry connection
              </button>
            )}
          </div>
        )}
        {run && <Results run={run} />}
      </main>
    </>
  )
}
