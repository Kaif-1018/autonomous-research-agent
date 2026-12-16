import { BookOpen, ChevronDown, ClipboardCheck, Download, FileText, Search } from 'lucide-react'
import Markdown, { defaultUrlTransform } from 'react-markdown'
import remarkGfm from 'remark-gfm'
import type { ResearchRun } from '../lib/api'

function ReportMarkdown({ content }: { content: string }) {
  return (
    <div className="markdown">
      <Markdown
        skipHtml
        disallowedElements={['img']}
        remarkPlugins={[remarkGfm]}
        urlTransform={(url) => {
          const safe = defaultUrlTransform(url)
          return /^https?:\/\//i.test(safe) || safe.startsWith('#') ? safe : ''
        }}
      >
        {content}
      </Markdown>
    </div>
  )
}

function downloadMarkdown(content: string) {
  const url = URL.createObjectURL(new Blob([content], { type: 'text/markdown;charset=utf-8' }))
  const link = document.createElement('a')
  link.href = url
  link.download = 'research-report.md'
  document.body.append(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 1000)
}

export default function Results({ run }: { run: ResearchRun }) {
  const { search, reader, writer, critic } = run.outputs
  if ([search, reader, writer, critic].every((output) => output === null)) return null

  return (
    <section className="results" aria-labelledby="results-title">
      <h2 id="results-title">Research results</h2>
      {writer !== null && (
        <article className="panel result-card" aria-labelledby="report-title">
          <div className="result-heading">
            <h3 id="report-title"><FileText aria-hidden="true" size={19} /> Research report</h3>
            <button type="button" className="secondary-button" onClick={() => downloadMarkdown(writer)}>
              <Download aria-hidden="true" size={16} /> Download Markdown
            </button>
          </div>
          <ReportMarkdown content={writer} />
        </article>
      )}
      {critic !== null && (
        <article className="panel result-card" aria-labelledby="critic-title">
          <div className="result-heading">
            <h3 id="critic-title"><ClipboardCheck aria-hidden="true" size={19} /> Critic feedback</h3>
          </div>
          <ReportMarkdown content={critic} />
        </article>
      )}
      <div className="research-details">
        {search !== null && (
          <details className="panel">
            <summary><Search aria-hidden="true" size={17} /> Search results <ChevronDown aria-hidden="true" size={17} /></summary>
            <pre>{search}</pre>
          </details>
        )}
        {reader !== null && (
          <details className="panel">
            <summary><BookOpen aria-hidden="true" size={17} /> Extracted source content <ChevronDown aria-hidden="true" size={17} /></summary>
            <pre>{reader}</pre>
          </details>
        )}
      </div>
    </section>
  )
}
