export type Model = {
  name: string
  size: number
  required: number
  safe: boolean
  digest?: string
  architecture?: string
  parameters?: string
  quantization?: string
}
export type Benchmark = {
  tokens_per_second: number | null
  latency_ms: number
  memory: number | null
  reliability: number
  quality: number
  digest?: string
  trials?: number
  probes?: Record<string, number>
  accepted?: number
  load_ms?: number | null
  ttft_ms?: number | null
  prompt_tokens_per_second?: number | null
  failures?: number
  most_frequent_action_share?: number | null
}
export type ModelProfile = {
  default_model: string
  assignments: Record<string, string>
}
export type Status = ModelProfile & {
  scenarios?: Record<string, { name: string; population: number }>
  scenario_models?: Record<string, ModelProfile>
  study_models?: Record<string, { rows: [string, number][]; observer: string }>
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
  agents: string[]
  assignment_slots?: string[]
  benchmarks: Record<string, Benchmark>
  recommended: string | null
  recommendations?: Record<string, string | null>
  disk_free?: number
  disk_used?: number
  disk_limit?: number | null
  swap_used?: number | null
  pressure?: number | null
  registry?: Record<string, Record<string, string | number | null>>
  study_checks?: {
    name: string
    problem: string | null
    required: number | null
    fits: boolean | null
  }[]
  gemma_checks?: Status['study_checks']
  granite_checks?: Status['study_checks']
  verified_munin_digest?: string
  job: {
    status: string
    completed: number
    total: number
    busy: boolean
    error: string | null
  } | null
}
export type Command =
  | 'budget'
  | 'preview'
  | 'import'
  | 'verify'
  | 'install'
  | 'start'
  | 'pull'
  | 'delete'
  | 'benchmark'
  | 'assign'
  | 'run'
export type Params = {
  template?: string
  name?: string
  agent?: string
  agents?: string[]
  disk_limit?: number | null
  modelfile?: string
  digest?: string
}

export async function request(path: string, options?: RequestInit) {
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
