// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import App from './App'
import type { Status } from './api'

const local = { name: 'alpha', size: 2 ** 30, required: 2 ** 31, safe: true }
const other = { ...local, name: 'beta' }
const host: Status = {
  os: 'macOS',
  cpu: 'Apple',
  apple_silicon: true,
  gpu: 'M',
  ram: 2 ** 35,
  available: 2 ** 34,
  running: true,
  installed: true,
  default_model: 'alpha',
  agents: ['Ada', 'Sam'],
  assignments: {},
  benchmarks: {},
  catalog: [local, other],
  models: [local],
  recommended: null,
  job: null,
}

async function dashboard(changes: Partial<Status> = {}) {
  const post = vi.fn()
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (url === '/api/trials')
      return Response.json({ readonly: false, runs: [] })
    if (url === '/api/status') return Response.json({ ...host, ...changes })
    if (url === '/api/preview')
      return Response.json({ size: 12345, digest: 'a'.repeat(64) })
    post(url, options)
    return Response.json({ ok: true })
  })
  render(<App />)
  await screen.findByText('The Island')
  return post
}

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
  vi.unstubAllGlobals()
})

it.each([
  ['Install', 'install', { installed: false, running: false, models: [] }, {}],
  ['Delete alpha', 'delete', {}, { name: 'alpha' }],
  [
    'Download',
    'pull',
    { models: [] },
    { name: 'alpha', digest: 'a'.repeat(64) },
  ],
] satisfies [string, string, Partial<Status>, Record<string, string>][])(
  'requires confirmation before %s',
  async (name, command, state, params) => {
    const post = await dashboard({ ...state, catalog: [local] })
    const confirm = vi
      .spyOn(window, 'confirm')
      .mockReturnValueOnce(false)
      .mockReturnValueOnce(true)
    const button = screen.getByRole('button', { name })
    fireEvent.click(button)
    await waitFor(() => expect(confirm).toHaveBeenCalledTimes(1))
    expect(post).not.toHaveBeenCalled()
    await waitFor(() =>
      expect((button as HTMLButtonElement).disabled).toBe(false),
    )
    fireEvent.click(button)
    await waitFor(() => expect(confirm).toHaveBeenCalledTimes(2))
    await waitFor(() =>
      expect(post).toHaveBeenCalledWith(
        '/api/' + command,
        expect.objectContaining({
          method: 'POST',
          body: JSON.stringify(params),
          headers: expect.objectContaining({ 'X-Genesis': '1' }),
        }),
      ),
    )
  },
)

it('assigns only the chosen agent and installed model', async () => {
  const post = await dashboard({ models: [local, other] })
  fireEvent.change(screen.getByLabelText(/Apply to/), {
    target: { value: 'Sam' },
  })
  fireEvent.change(screen.getByLabelText(/Local model/), {
    target: { value: 'beta' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Apply model' }))
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith(
      '/api/assign',
      expect.objectContaining({
        body: JSON.stringify({ name: 'beta', agent: 'Sam' }),
      }),
    ),
  )
})

it('launches a one-hour job with saved assignments', async () => {
  const post = await dashboard()
  fireEvent.click(screen.getByRole('button', { name: 'Run one hour' }))
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith(
      '/api/run',
      expect.objectContaining({ body: '{}' }),
    ),
  )
})

it('blocks concurrent work and reports live progress', async () => {
  const post = await dashboard({
    job: { busy: true, status: 'Testing', completed: 1, total: 4, error: null },
  })
  expect(
    (screen.getByRole('progressbar') as HTMLProgressElement).position,
  ).toBe(0.25)
  fireEvent.click(screen.getByRole('button', { name: 'Benchmark' }))
  expect(post).not.toHaveBeenCalled()
})

it('blocks downloads with insufficient memory', async () => {
  const post = await dashboard({
    models: [],
    catalog: [{ ...local, safe: false }],
  })
  fireEvent.click(screen.getByRole('button', { name: 'Download' }))
  expect(post).not.toHaveBeenCalled()
})

it('filters by developer and switches measured profiles', async () => {
  await dashboard({
    models: [local, other],
    registry: {
      alpha: { developer: 'Demo Labs', source: 'https://example.com' },
    },
    recommendations: {
      balanced: 'beta',
      performance: 'alpha',
      intelligence: null,
    },
  })
  fireEvent.change(screen.getByLabelText('Recommendation profile'), {
    target: { value: 'performance' },
  })
  expect(screen.getByText('Recommended for this Mac · alpha')).toBeDefined()
  fireEvent.change(screen.getByLabelText('Search models'), {
    target: { value: 'Demo Labs' },
  })
  expect(screen.queryAllByRole('button', { name: 'Benchmark' })).toHaveLength(1)
  expect(screen.getByRole('button', { name: 'Delete alpha' })).toBeDefined()
})

it('saves an explicit group together', async () => {
  const post = await dashboard({ models: [local, other] })
  fireEvent.change(screen.getByLabelText(/Apply to/), {
    target: { value: 'group' },
  })
  fireEvent.click(screen.getByRole('checkbox', { name: 'Ada' }))
  fireEvent.click(screen.getByRole('checkbox', { name: 'Sam' }))
  fireEvent.change(screen.getByLabelText(/Local model/), {
    target: { value: 'beta' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Apply model' }))
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith(
      '/api/assign',
      expect.objectContaining({
        body: JSON.stringify({ name: 'beta', agents: ['Ada', 'Sam'] }),
      }),
    ),
  )
})

it('assigns models beyond the Island population without blocking quick start', async () => {
  const post = await dashboard({
    assignment_slots: ['Ada', 'Sam', 'a025', 'a100'],
    assignments: { a100: 'absent' },
    models: [local, other],
  })
  expect(
    (screen.getByRole('button', { name: 'Run one hour' }) as HTMLButtonElement)
      .disabled,
  ).toBe(false)
  fireEvent.change(screen.getByLabelText('Apply to'), {
    target: { value: 'a025' },
  })
  fireEvent.change(screen.getByLabelText('Local model'), {
    target: { value: 'beta' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Apply model' }))
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith(
      '/api/assign',
      expect.objectContaining({
        body: JSON.stringify({ name: 'beta', agent: 'a025' }),
      }),
    ),
  )
})

it('separates verified benchmarks from current cold-start memory', async () => {
  const post = await dashboard({
    study_checks: [
      { name: 'one', problem: null, required: 5 * 2 ** 30, fits: false },
      { name: 'two', problem: 'needs provenance', required: null, fits: null },
    ],
  })
  fireEvent.click(screen.getByText(/1 of 2 versions benchmarked/))
  expect(screen.getByText(/5.0 GiB · Wait for headroom/)).toBeTruthy()
  expect(screen.getByText('Size pending conversion')).toBeTruthy()
  expect(screen.getByText('needs provenance')).toBeTruthy()
  expect(post).not.toHaveBeenCalled()
})

it('shows independent benchmark status for the three international designs', async () => {
  const row = { required: 2 ** 33, fits: true, problem: null }
  const post = await dashboard({
    study_checks: [{ ...row, name: 'gpt-oss:20b', problem: 'pending' }],
    granite_checks: [{ ...row, name: 'granite3.3:8b' }],
    gemma_checks: [{ ...row, name: 'gemma3:4b' }],
  })
  for (const [id, count, model] of [
    ['002', 0, 'gpt-oss:20b'],
    ['002B', 1, 'granite3.3:8b'],
    ['002C', 1, 'gemma3:4b'],
  ]) {
    const summary = screen.getByText(
      `Experiment ${id} · ${count} of 1 versions benchmarked`,
    )
    fireEvent.click(summary)
    expect(summary.parentElement?.textContent).toContain(model)
  }
  expect(post).not.toHaveBeenCalled()
})

it('loads the selected experiment and applies only to that scenario', async () => {
  const post = await dashboard({
    models: [local, other],
    scenarios: {
      island: { name: 'Island', population: 2 },
      mars: { name: 'Mars', population: 1 },
    },
    scenario_models: { mars: { default_model: 'beta', assignments: {} } },
  })
  fireEvent.change(screen.getByLabelText('Experiment'), {
    target: { value: 'mars' },
  })
  expect(
    (screen.getByLabelText(/Local model/) as HTMLSelectElement).value,
  ).toBe('beta')
  expect(screen.queryByRole('option', { name: 'Sam' })).toBeNull()
  fireEvent.change(screen.getByLabelText(/Local model/), {
    target: { value: 'alpha' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Apply model' }))
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith(
      '/api/assign',
      expect.objectContaining({
        body: JSON.stringify({ name: 'alpha', template: 'mars' }),
      }),
    ),
  )
})
