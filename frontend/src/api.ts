export type Model = {
  name: string
  size: number
  required: number
  safe: boolean
}
export type Benchmark = {
  tokens_per_second: number | null
  latency_ms: number
  memory: number | null
  reliability: number
  quality: number
}
export type Status = {
  readonly?: boolean
  active?: string | null
  os: string
  cpu: string
  gpu: string
  apple_silicon: boolean
  ram: number
  available: number
  installed: boolean
  running: boolean
  models: Model[]
  catalog: Model[]
  default_model: string
  assignments: Record<string, string>
  agents: string[]
  assignment_slots?: string[]
  benchmarks: Record<string, Benchmark>
  recommended: string | null
  job: {
    status: string
    completed: number
    total: number
    busy: boolean
    error: string | null
  } | null
}
export type Command =
  'install' | 'start' | 'pull' | 'delete' | 'benchmark' | 'assign' | 'run'
export type Params = { name?: string; agent?: string }

async function request(path: string, options?: RequestInit) {
  const response = await fetch('/api/' + path, {
    cache: 'no-store',
    signal: AbortSignal.timeout(15000),
    ...options,
  })
  const data = await response.json()
  if (!response.ok)
    throw new Error(
      typeof data.detail === 'string'
        ? data.detail
        : 'Request failed (' + response.status + ')',
    )
  return data
}

export const getStatus = (): Promise<Status> => request('status')
export const send = (command: Command, params: Params) =>
  request(command, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', 'X-Genesis': '1' },
    body: JSON.stringify(params),
  })
