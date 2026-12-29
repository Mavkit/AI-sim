// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import Runner from './Runner'

const sample = {
  id: 'sample',
  name: 'Control',
  tick: 2,
  running: false,
  finished: false,
  decisions: 20,
  error: null,
}
const button = (name: string) =>
  screen.getByRole('button', { name }) as HTMLButtonElement
afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function stub(
  runs: (typeof sample)[],
  readonly = false,
  failure = false,
  templates?: unknown[],
) {
  const post = vi.fn()
  vi.stubGlobal('fetch', async (url: string, options: RequestInit) => {
    if (options.method !== 'POST')
      return Response.json({ runs, readonly, templates })
    post(url, options)
    if (failure)
      return Response.json({ detail: 'Another job is active' }, { status: 409 })
    if (url === '/api/trials') {
      runs.unshift({
        ...sample,
        name: JSON.parse(String(options.body)).name,
        tick: 0,
        decisions: 0,
      })
      return Response.json({ id: sample.id })
    }
    if (url.endsWith('/start')) runs[0].running = true
    if (url.endsWith('/step')) runs[0].tick++
    if (url.endsWith('/pause')) runs[0].running = false
    return Response.json({ ok: true })
  })
  return post
}

it('creates a paused trial with bounded integer fields and saved assignments', async () => {
  const post = stub([])
  render(<Runner busy={false} ready={false} />)
  await screen.findByText(/New trials start paused/)
  fireEvent.click(button('New trial'))
  const enter = (label: string, value: string) =>
    fireEvent.change(screen.getByLabelText(label), { target: { value } })
  enter('Trial name', '  Tide pool  ')
  enter('Population', '101')
  fireEvent.click(button('Create trial'))
  expect(post).not.toHaveBeenCalled()
  enter('Population', '4')
  enter('Decision limit', '42')
  enter('Duration (hours)', '48')
  enter('Decision interval (hours)', '2')
  enter('Seed', '-5')
  fireEvent.click(button('Create trial'))
  await screen.findByText('Paused')
  expect(button('Start trial').disabled).toBe(true)
  expect(post).toHaveBeenCalledWith(
    '/api/trials',
    expect.objectContaining({
      headers: expect.objectContaining({ 'X-Genesis': '1' }),
      method: 'POST',
    }),
  )
  expect(JSON.parse(post.mock.calls[0][1].body)).toEqual({
    name: 'Tide pool',
    population: 4,
    seed: -5,
    duration_hours: 48,
    decision_interval: 2,
    max_decisions: 42,
  })
})

it('steps the selected trial, starts it, and allows pause during inference', async () => {
  const post = stub([{ ...sample }])
  const ui = render(<Runner busy={false} ready />)
  await screen.findByText('Hour 2')
  fireEvent.click(button('Step one hour'))
  await screen.findByText('Hour 3')
  await waitFor(() => expect(button('Start trial').disabled).toBe(false))
  fireEvent.click(button('Start trial'))
  await screen.findByText('Running')
  ui.rerender(<Runner busy ready={false} />)
  await waitFor(() => expect(button('Pause trial').disabled).toBe(false))
  fireEvent.click(button('Pause trial'))
  await screen.findByText('Paused')
  expect(post.mock.calls.map((c) => c[0])).toEqual(
    ['step', 'start', 'pause'].map((s) => '/api/trials/sample/' + s),
  )
  expect(button('Start trial').disabled).toBe(true)
})

it('hides every mutation in observation mode', async () => {
  stub([{ ...sample, running: true }], true)
  render(<Runner busy={false} ready />)
  await screen.findByText('Observation only')
  expect(screen.queryAllByRole('button')).toHaveLength(0)
  expect(screen.getByText('20 decisions')).toBeTruthy()
})

it('disables finished trials and surfaces server rejection on active ones', async () => {
  const post = stub(
    [
      { ...sample, finished: true },
      { ...sample, id: 'run-b' },
    ],
    false,
    true,
  )
  render(<Runner busy={false} ready />)
  await screen.findByText('Finished')
  expect(button('Step one hour').disabled).toBe(true)
  fireEvent.change(screen.getByLabelText('Selected trial'), {
    target: { value: 'run-b' },
  })
  fireEvent.click(button('Start trial'))
  await screen.findByText('Another job is active')
  expect(post.mock.calls[0][0]).toEqual('/api/trials/run-b/start')
})

it('does not expose writes on malformed trial data', async () => {
  vi.stubGlobal('fetch', async () => Response.json({ ok: true }))
  render(<Runner busy={false} ready />)
  await screen.findByText(/Cannot refresh trials/)
  expect(button('New trial').disabled).toBe(true)
})

it('enables voluntary institutions only on request', async () => {
  const post = stub([])
  render(<Runner busy={false} ready />)
  await screen.findByText(/New trials start paused/)
  fireEvent.click(button('New trial'))
  fireEvent.click(screen.getByLabelText('Allow voluntary shared storehouses'))
  fireEvent.click(button('Create trial'))
  await screen.findByText('Paused')
  expect(JSON.parse(post.mock.calls[0][1].body).storehouses).toBe(true)
})

it('enables organizations and contracts independently of storehouses', async () => {
  const post = stub([])
  render(<Runner busy={false} ready />)
  await screen.findByText(/New trials start paused/)
  fireEvent.click(button('New trial'))
  const flag = screen.getByLabelText(
    'Allow organizations and contracts',
  ) as HTMLInputElement
  expect(flag.checked).toBe(false)
  fireEvent.click(flag)
  fireEvent.click(button('Create trial'))
  await screen.findByText('Paused')
  const config = JSON.parse(post.mock.calls[0][1].body)
  expect(config.institutions).toBe(true)
  expect(config.storehouses).toBeUndefined()
})

const island = {
  id: 'island',
  name: 'The Island',
  seed: 41,
  population: 20,
  duration_hours: 8760,
  decision_interval: 4,
  max_decisions: 100,
  institutions: false,
  storehouses: false,
  fixed_population: false,
}
const colony = {
  ...island,
  id: 'colony',
  name: 'Colony',
  seed: 2,
  population: 7,
  duration_hours: 240,
  decision_interval: 2,
  max_decisions: 80,
  institutions: true,
  storehouses: true,
  fixed_population: true,
}

it('loads scenario settings, sends locked population and permits explicit opt-outs', async () => {
  const post = stub([], false, false, [island, colony])
  render(<Runner busy={false} ready />)
  await screen.findByText(/New trials start paused/)
  fireEvent.click(button('New trial'))
  const input = (label: string) =>
    screen.getByLabelText(label) as HTMLInputElement
  expect(input('Scenario').value).toBe('island')
  expect(input('Describe available actions').checked).toBe(false)
  fireEvent.change(input('Scenario'), { target: { value: 'colony' } })
  expect(input('Trial name').value).toBe('Colony')
  expect(input('Population').value).toBe('7')
  expect(input('Population').disabled).toBe(true)
  expect(input('Seed').value).toBe('2')
  fireEvent.change(input('Seed'), { target: { value: '673' } })
  for (const label of [
    'Allow voluntary shared storehouses',
    'Allow organizations and contracts',
  ]) {
    expect(input(label).checked).toBe(true)
    fireEvent.click(input(label))
  }
  fireEvent.click(input('Describe available actions'))
  fireEvent.click(button('Create trial'))
  await screen.findByText('Paused')
  expect(JSON.parse(post.mock.calls[0][1].body)).toEqual({
    name: 'Colony',
    template: 'colony',
    seed: 673,
    population: 7,
    duration_hours: 240,
    decision_interval: 2,
    max_decisions: 80,
    institutions: false,
    storehouses: false,
    decision_style: 'menu',
  })
})

it('restores editable Island defaults when switching back from a locked scenario', async () => {
  const post = stub([], false, false, [island, colony])
  render(<Runner busy={false} ready />)
  await screen.findByText(/New trials start paused/)
  fireEvent.click(button('New trial'))
  const picker = screen.getByLabelText('Scenario')
  fireEvent.change(picker, { target: { value: 'colony' } })
  fireEvent.change(picker, { target: { value: 'island' } })
  const population = screen.getByLabelText('Population') as HTMLInputElement
  expect(population.disabled).toBe(false)
  expect(population.value).toBe('20')
  fireEvent.change(population, { target: { value: '32' } })
  fireEvent.click(button('Create trial'))
  await screen.findByText('Paused')
  expect(JSON.parse(post.mock.calls[0][1].body)).toEqual({
    name: 'The Island',
    seed: 41,
    population: 32,
    duration_hours: 8760,
    decision_interval: 4,
    max_decisions: 100,
  })
})
