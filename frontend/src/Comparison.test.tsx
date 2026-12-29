// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import Comparison from './Comparison'
import Inspector from './Inspector'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

it('compares the latest day, filters and exports the measured period', async () => {
  const get = vi.fn(async (url: string) => {
    const q = new URL(url, 'http://localhost').searchParams
    return Response.json({
      id: 'one',
      readonly: true,
      start: Number(q.get('start')),
      end: 48,
      elapsed_seconds: 20,
      inventory_friends_pearson: null,
      facets: { trait: ['trust'] },
      groups: [
        {
          model: 'local',
          n: 1,
          metrics: { friends: 2, inventory: q.has('trait') ? 7 : 3 },
        },
      ],
      people: [],
    })
  })
  vi.stubGlobal('fetch', get)
  render(<Comparison id="one" tick={48} />)
  expect(get).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Compare model groups'))
  await screen.findByText('3')
  expect(get.mock.calls[0][0]).toContain('start=24&end=48')
  fireEvent.change(screen.getByLabelText('Trait ≥ 0.5'), {
    target: { value: 'trust' },
  })
  await screen.findByText('7')
  expect(get.mock.calls.at(-1)?.[0]).toContain('trait=trust')
  fireEvent.click(screen.getByText('Social'))
  expect(screen.getByText('2')).toBeDefined()
  expect(screen.queryByText('Generate locally')).toBeNull()
  fireEvent.click(screen.getByText('From the beginning'))
  await screen.findByText(/After hour 0 through 48/)
  const link = screen.getByText('Comparison JSON').getAttribute('href')!
  expect(JSON.parse(decodeURIComponent(link.split(',')[1])).start).toBe(0)
})

it('renders cited model commentary as plain text only after explicit generation', async () => {
  const get = vi.fn(async (url: string, _?: RequestInit) =>
    Response.json(
      url.includes('observer')
        ? {
            model: 'local',
            groups: { G1: 'x' },
            observed: { 'G1.friends': 2 },
            notes: [
              {
                text: '<script>unsafe</script>',
                category: 'hypothesis',
                citations: ['G1.friends'],
              },
            ],
          }
        : {
            id: 'test',
            start: 0,
            end: 24,
            facets: {},
            people: [],
            groups: [],
            readonly: false,
          },
    ),
  )
  vi.stubGlobal('fetch', get)
  render(<Comparison id="test" tick={24} />)
  fireEvent.click(screen.getByText('Compare model groups'))
  fireEvent.click(await screen.findByText(/Research observer/))
  expect(get.mock.calls.length).toBe(1)
  fireEvent.click(screen.getByText('Generate locally'))
  await screen.findByText(/G1.friends = 2/)
  expect(screen.getByText('<script>unsafe</script>')).toBeDefined()
  expect(document.querySelector('script')).toBeNull()
  expect(get.mock.calls[1][1]?.method).toBe('POST')
})

it('follows a model-colored network and reads an earlier checkpoint', async () => {
  const agent = {
    age: 30,
    skill: 'food',
    traits: {},
    goal: 'test',
    needs: {},
    inventory: {},
    location: 'bay',
  }
  const get = vi.fn(async (url: string) =>
    url === '/api/runs'
      ? Response.json([{ id: 'a', tick: 6, name: 'run' }])
      : Response.json({
          models: { a: 'one', b: 'two' },
          state: {
            tick: url.includes('?tick=3') ? 3 : 6,
            sites: { bay: { routes: [], stock: {} } },
            agents: {
              a: {
                ...agent,
                name: 'Ari',
                pacts: { b: { alliance: 'Share food' } },
              },
              b: {
                ...agent,
                name: 'Bea',
                pacts: { a: { alliance: 'Share food' } },
              },
            },
          },
          events: [],
        }),
  )
  vi.stubGlobal('fetch', get)
  render(<Inspector />)
  fireEvent.click(screen.getByText('Inspect runs'))
  fireEvent.change(await screen.findByLabelText('Color by'), {
    target: { value: 'Relationship network' },
  })
  fireEvent.click(screen.getByRole('button', { name: 'Trace Bea' }))
  expect(screen.getByRole('heading', { name: 'Bea' })).toBeDefined()
  fireEvent.change(screen.getByRole('slider'), { target: { value: '3' } })
  await waitFor(() =>
    expect(screen.getByLabelText('Agent at hour 3')).toBeDefined(),
  )
  expect(
    screen
      .getByRole('button', { name: 'Trace Bea' })
      .getAttribute('aria-pressed'),
  ).toBe('true')
  fireEvent.click(screen.getByText('Relationships'))
  expect(screen.getByText('Agreements · alliance · Share food')).toBeDefined()
})
