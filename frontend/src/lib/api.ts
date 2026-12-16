export const stages = ['search', 'reader', 'writer', 'critic'] as const
export type Stage = (typeof stages)[number]
export type StageStatus = 'pending' | 'running' | 'completed' | 'failed'
export type RunStatus = 'queued' | 'running' | 'completed' | 'failed'

export interface ResearchRun {
  id: string
  topic: string
  status: RunStatus
  stages: { stage: Stage; status: StageStatus }[]
  outputs: Record<Stage, string | null>
  error: { stage: Stage | null; message: string } | null
}

export class ApiError extends Error {
  constructor(public readonly status: number) {
    super(`Research API returned HTTP ${status}.`)
  }
}

async function request<T>(path: string, signal: AbortSignal, options?: RequestInit): Promise<T> {
  const response = await fetch(path, {
    ...options,
    signal: AbortSignal.any([signal, AbortSignal.timeout(15_000)]),
    cache: 'no-store',
  })
  if (!response.ok) throw new ApiError(response.status)
  return response.json() as Promise<T>
}

export function startResearch(topic: string, signal: AbortSignal) {
  return request<{ id: string }>('/api/research', signal, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ topic }),
  })
}

export function getResearch(id: string, signal: AbortSignal) {
  return request<ResearchRun>(`/api/research/${encodeURIComponent(id)}`, signal)
}
