// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import Evidence from './Evidence'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function show(readonly = false, fail = false, tick = 6) {
  const request = vi.fn(async (url: string, options: RequestInit) => {
    if (url === '/api/trials') return Response.json({ readonly })
    if (url === '/api/runs')
      return Response.json([
        { id: 'left', name: 'A', tick: 6 },
        { id: 'right', name: 'B', tick: 10 },
      ])
    if (url === '/api/runs/left/metrics')
      return Response.json({ tick: 6, population: 20, trades: 0 })
    if (url === '/api/runs/right/metrics')
      return Response.json({ tick: 10, population: 10, trades: 25 })
    if (url === '/api/runs/left/fork' && options.method === 'POST')
      return fail
        ? Response.json({ detail: 'Checkpoint unavailable' }, { status: 404 })
        : Response.json({ id: 'branch-id' })
    return Response.json({}, { status: 404 })
  })
  vi.stubGlobal('fetch', request)
  render(<Evidence sites={['spring']} id="left" tick={tick} />)
  expect(request).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Research tools'))
  await screen.findByRole('table')
  return request
}

it('exports three formats and compares the selected runs without inventing missing values', async () => {
  const request = await show()
  for (const type of ['JSON', 'CSV', 'Markdown']) {
    const link = screen.getByRole('link', { name: type })
    expect(link.getAttribute('href')).toBe(
      '/api/runs/left/export/' + type.toLowerCase(),
    )
    expect(link.hasAttribute('download')).toBe(true)
  }
  expect(request.mock.calls.map(([url]) => url)).not.toContain(
    '/api/runs/right/metrics',
  )
  const compare = screen.getByLabelText('Compare with')
  expect(within(compare).queryByText(/A ·/)).toBeNull()
  fireEvent.change(compare, { target: { value: 'right' } })
  const row = within(await screen.findByRole('row', { name: 'Trades 0 25' }))
  expect(row.getAllByRole('cell').map((cell) => cell.textContent)).toEqual([
    '0',
    '25',
  ])
  expect(screen.getByRole('row', { name: 'Offers — —' })).toBeDefined()
})

it('forks only a valid parent checkpoint and shows the resulting run ID', async () => {
  const request = await show()
  const input = screen.getByLabelText('Checkpoint hour')
  const button = screen.getByText('Fork run') as HTMLButtonElement
  for (const value of ['', '-1', '6.5', '7']) {
    fireEvent.change(input, { target: { value } })
    expect(button.disabled).toBe(true)
  }
  fireEvent.change(input, { target: { value: '0' } })
  fireEvent.click(button)
  await screen.findByText('Created branch branch-id')
  const writes = request.mock.calls.filter(
    ([, options]) => options.method === 'POST',
  )
  expect(writes).toEqual([
    [
      '/api/runs/left/fork',
      expect.objectContaining({
        headers: { 'X-Genesis': '1', 'Content-Type': 'application/json' },
        body: '{"tick":0}',
      }),
    ],
  ])
})

it('enforces observation-only mode while leaving metrics and exports available', async () => {
  const request = await show(true)
  expect((screen.getByText('Fork run') as HTMLButtonElement).disabled).toBe(
    true,
  )
  fireEvent.submit(screen.getByLabelText('Checkpoint hour').closest('form')!)
  expect(
    request.mock.calls.some(([, options]) => options.method === 'POST'),
  ).toBe(false)
  expect(screen.getByRole('link', { name: 'CSV' })).toBeDefined()
})

it('reports a rejected branch without reporting success', async () => {
  await show(false, true)
  fireEvent.click(screen.getByText('Fork run'))
  await waitFor(() =>
    expect(screen.getByRole('alert').textContent).toBe(
      'Checkpoint unavailable',
    ),
  )
  expect(screen.queryByRole('status')).toBeNull()
})

it('schedules an explicit shortage only in a new branch', async () => {
  const request = await show()
  fireEvent.click(screen.getByLabelText('Change resources in branch'))
  fireEvent.change(screen.getByLabelText('Resource'), {
    target: { value: 'water' },
  })
  fireEvent.click(screen.getByText('Fork run'))
  await screen.findByText('Created branch branch-id')
  const write = request.mock.calls.find(
    ([, options]) => options.method === 'POST',
  )
  expect(JSON.parse(String(write?.[1].body))).toEqual({
    tick: 6,
    change: { location: 'spring', resource: 'water', quantity: 0 },
  })
})

it.each([23, 24, 167, 168])(
  'offers only completed digests at hour %i',
  async (tick) => {
    const request = await show(true, false, tick)
    for (const days of [1, 7]) {
      const name = days === 1 ? 'Daily digest' : 'Weekly digest'
      const link = screen.queryByRole('link', { name })
      if (tick < days * 24) {
        expect(link).toBeNull()
        expect(
          screen.getByText(name + ' available at hour ' + days * 24),
        ).toBeDefined()
      } else {
        expect(link?.getAttribute('href')).toBe(
          '/api/runs/left/periods/' + days,
        )
        expect(link?.hasAttribute('download')).toBe(true)
      }
    }
    expect(request.mock.calls.some(([url]) => url.includes('/periods/'))).toBe(
      false,
    )
  },
)
