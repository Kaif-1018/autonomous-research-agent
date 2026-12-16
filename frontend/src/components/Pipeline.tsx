import { BookOpen, Check, ClipboardCheck, Clock, FileText, LoaderCircle, Search, X } from 'lucide-react'
import { stages, type ResearchRun, type StageStatus } from '../lib/api'

export const stageDetails = {
  search: { title: 'Search', description: 'Find relevant web sources', icon: Search },
  reader: { title: 'Read', description: 'Extract content from a source', icon: BookOpen },
  writer: { title: 'Write', description: 'Draft a report with citations', icon: FileText },
  critic: { title: 'Review', description: 'Score the report and give feedback', icon: ClipboardCheck },
}

const statusLabels: Record<StageStatus, string> = {
  pending: 'Pending',
  running: 'Running',
  completed: 'Completed',
  failed: 'Failed',
}

const statusIcons = { pending: Clock, running: LoaderCircle, completed: Check, failed: X }

export default function Pipeline({ run }: { run: ResearchRun | null }) {
  const ordered = run?.stages ?? stages.map((stage) => ({ stage, status: 'pending' as const }))
  const completed = ordered.filter(({ status }) => status === 'completed').length

  return (
    <aside className="panel pipeline" aria-labelledby="pipeline-title">
      <div className="pipeline-header">
        <h2 id="pipeline-title">Research pipeline</h2>
        <span className="progress-count">{completed}/{ordered.length} complete</span>
      </div>
      <ol className="stage-list">
        {ordered.map(({ stage, status }) => {
          const { title, description, icon: Icon } = stageDetails[stage]
          const StatusIcon = statusIcons[status]
          return (
            <li className="stage" key={stage} data-status={status}>
              <span className="stage-icon"><Icon aria-hidden="true" size={19} /></span>
              <div className="stage-copy">
                <h3>{title}</h3>
                <p>{description}</p>
              </div>
              <span className="stage-status">
                <StatusIcon aria-hidden="true" size={13} />
                {statusLabels[status]}
              </span>
            </li>
          )
        })}
      </ol>
    </aside>
  )
}
