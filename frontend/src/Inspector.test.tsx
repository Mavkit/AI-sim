// @vitest-environment jsdom
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import Inspector from './Inspector'

const profile = {
  age: 29,
  goal: 'Collect food',
  skill: 'foraging',
  location: 'beach',
  needs: { water: 42 },
  inventory: { wood: 2 },
  traits: { trust: 0.25 },
}
const state = {
  tick: 7,
  sites: {
    beach: { routes: ['forest'], stock: { food: 15 } },
    forest: { routes: ['beach'], stock: { wood: 16 } },
  },
  agents: {
    a001: {
      ...profile,
      name: 'Ari',
      bonds: { a002: { trust: 22, affinity: 12, last_tick: 4 } },
      reflections: ['Check the forest'],
      memory: {
        observations: [
          {
            tick: 2,
            stock: { wood: 40 },
            routes: ['spring'],
            location: 'fields',
          },
        ],
        episodes: [
          {
            tick: 4,
            source: 'reported',
            sender: 'a002',
            action: 'say',
            message: 'Wood nearby',
            count: 2,
            outcome: 'accepted',
          },
        ],
      },
    },
    a002: {
      ...profile,
      name: 'Bea',
      bonds: { a001: { trust: -2, affinity: 1, last_tick: 4 } },
    },
    a003: { ...profile, name: 'Cai' },
  },
}
const message = {
  tick: 4,
  actor: 'a002',
  proposal: {
    action: 'say',
    target: 'a001',
    message: 'Wood nearby',
    summary: 'Private thought',
  },
  location: 'forest',
  outcome: 'accepted',
}
const events = [
  message,
  {
    ...message,
    outcome: 'invalid_recipient',
    proposal: { ...message.proposal, message: 'Rejected' },
  },
  {
    ...message,
    proposal: { ...message.proposal, target: 'a003', message: 'Unrelated' },
  },
  {
    tick: 7,
    actor: 'a001',
    outcome: 'accepted',
    proposal: {
      action: 'gather',
      resource: 'food',
      summary: 'Collect berries',
    },
    resource_action: 'gather_food',
    verified_result: { ended_at: 'beach', harvested: { food: 3 } },
    usage: {
      choice_review: {
        choice: 'collect sand',
        summary: 'Gather food',
        reason: 'Collect sand yields sand.',
      },
    },
    location: 'beach',
  },
]
const runs = [
  { id: 'first', name: 'Test run', tick: 7 },
  { id: 'other', name: 'Earlier run', tick: 1 },
]

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

async function open() {
  const read = vi.fn(async (url: string) => {
    if (url === '/api/runs') return Response.json(runs)
    if (url.endsWith('other'))
      return Response.json({
        state: { tick: 1, agents: { a001: { ...profile, name: 'Finn' } } },
        events: [],
      })
    return Response.json({ state, events })
  })
  vi.stubGlobal('fetch', read)
  render(<Inspector />)
  expect(read).not.toHaveBeenCalled()
  fireEvent.click(screen.getByText('Inspect runs'))
  await screen.findByText('Collect berries')
  return read
}
it('distinguishes direct observations and reported speech from the decision timeline', async () => {
  await open()
  expect(screen.getByText(/Selected · gather_food/)).toBeTruthy()
  expect(
    screen.getByText(/Recorded result · beach · harvested 3 food/),
  ).toBeTruthy()
  expect(
    screen.getByText(/Reconsidered.*Gather food.*yields sand/),
  ).toBeTruthy()
  expect(screen.queryByText('Private thought')).toBeNull()
  fireEvent.click(screen.getByText('Memory'))
  expect(screen.getByText('Check the forest')).toBeDefined()
  expect(screen.getByText('wood 40')).toBeDefined()
  expect(screen.getByText(/reported from Bea.*×2/)).toBeDefined()
})
it('shows only delivered messages involving the selected agent and supports search', async () => {
  await open()
  fireEvent.click(screen.getByText('Conversations'))
  const chat = within(
    screen.getByRole('region', { name: 'Conversations for Ari' }),
  )
  expect(chat.getByText('“Wood nearby”')).toBeDefined()
  expect(chat.queryByText(/Private thought|Rejected|Unrelated/)).toBeNull()
  const input = chat.getByRole('searchbox')
  fireEvent.change(input, { target: { value: 'beach' } })
  expect(chat.queryByText('“Wood nearby”')).toBeNull()
  fireEvent.change(input, { target: { value: 'FOREST' } })
  expect(chat.getByText('“Wood nearby”')).toBeDefined()
})
it('keeps the direction of bonds when following an edge and resets on run change', async () => {
  const read = await open()
  fireEvent.click(screen.getByText('Relationships'))
  expect(screen.getByText('trust +22')).toBeDefined()
  expect(screen.getByText('trust -2')).toBeDefined()
  fireEvent.click(screen.getByText('Inspect Bea'))
  expect(screen.getByRole('heading', { name: 'Bea' })).toBeDefined()
  fireEvent.change(screen.getByLabelText(/Experiment run/), {
    target: { value: 'other' },
  })
  await screen.findByText('Finn')
  expect(screen.queryByText('trust +22')).toBeNull()
  expect(read.mock.calls.map(([url]) => url)).toEqual([
    '/api/runs',
    '/api/runs/first',
    '/api/runs/other',
  ])
})
it('recovers from an unavailable database', async () => {
  vi.stubGlobal(
    'fetch',
    vi
      .fn()
      .mockRejectedValueOnce(new Error())
      .mockResolvedValueOnce(Response.json([])),
  )
  render(<Inspector />)
  fireEvent.click(screen.getByText('Inspect runs'))
  await screen.findByText(/Run history unavailable/)
  fireEvent.click(screen.getByText('Refresh runs'))
  await screen.findByText('No saved runs yet.')
})
it('uses actual stocks and routes and supports keyboard and pointer selection', async () => {
  await open()
  const map = within(screen.getByRole('region', { name: 'World map' }))
  expect(map.getByText('food 15')).toBeDefined()
  expect(map.getByText('beach ↔ forest')).toBeDefined()
  const bea = map.getByRole('button', { name: 'Select Bea at beach' })
  fireEvent.keyDown(bea, { key: 'Enter' })
  expect(bea.getAttribute('aria-pressed')).toBe('true')
  expect(screen.getByRole('heading', { name: 'Bea' })).toBeDefined()
  fireEvent.click(map.getByRole('button', { name: 'Select Cai at beach' }))
  expect(screen.getByRole('heading', { name: 'Cai' })).toBeDefined()
  fireEvent.click(map.getByRole('button', { name: 'Zoom in' }))
  expect(map.getByText('120%')).toBeDefined()
})

it('refreshes without changing run, agent or tab on a checkpoint notification', async () => {
  const close = vi.fn()
  let socket!: WebSocket
  class Watch {
    constructor(public url: string) {
      socket = this as unknown as WebSocket
    }
    close = close
  }
  vi.stubGlobal('WebSocket', Watch)
  const read = await open()
  expect(socket.url).toBe('ws://' + location.host + '/api/watch')
  fireEvent.click(screen.getByRole('button', { name: 'Select Bea at beach' }))
  fireEvent.click(screen.getByText('Relationships'))
  read.mockImplementation(async (url) =>
    url === '/api/runs'
      ? Response.json([runs[1], { ...runs[0], tick: 8 }])
      : Response.json({
          state: {
            ...state,
            tick: 8,
            agents: {
              ...state.agents,
              a002: { ...state.agents.a002, location: 'forest' },
            },
          },
          events,
        }),
  )
  socket.onmessage!(
    new MessageEvent('message', {
      data: JSON.stringify({ id: 'first', tick: 8 }),
    }),
  )
  await screen.findByLabelText('Agent at hour 8')
  expect(
    screen.getByRole('region', { name: 'Relationships for Bea' }),
  ).toBeDefined()
  expect(
    screen
      .getByRole('button', { name: 'Select Bea at forest' })
      .getAttribute('aria-pressed'),
  ).toBe('true')
  expect(
    read.mock.calls
      .slice(2)
      .map(([url]) => url)
      .sort(),
  ).toEqual(['/api/runs', '/api/runs/first'])
  fireEvent.click(screen.getByText('Close inspector'))
  expect(close).toHaveBeenCalledOnce()
})

it('distinguishes proposed, active and expired storehouses by site', async () => {
  const proposal = {
    proposed_at: 3,
    founder: 'a001',
    built_at: null,
    members: [],
    stock: { food: 0, water: 0, wood: 0 },
    materials: { wood: 0 },
  }
  const stored = {
    ...proposal,
    built_at: 4,
    members: ['a002', 'a003'],
    stock: { food: 4, water: 2, wood: 1 },
    materials: { wood: 3 },
  }
  const activity = {
    actor: 'a003',
    location: 'forest',
    tick: 7,
    proposal: { action: 'deposit', resource: 'food' },
    outcome: 'accepted',
  }
  const read = await open()
  function change(tick: number) {
    read.mockImplementation(async (url) =>
      url === '/api/runs'
        ? Response.json(runs)
        : Response.json({
            state: {
              ...state,
              tick,
              commons: { beach: proposal, forest: stored },
              agents: {
                ...state.agents,
                a002: { ...state.agents.a002, location: 'forest' },
              },
            },
            events: [
              activity,
              { ...activity, actor: 'a001', outcome: 'rejected' },
            ],
          }),
    )
    fireEvent.click(screen.getByText('Refresh runs'))
  }
  change(7)
  await screen.findByText('Open until hour 51')
  expect(screen.getByText(/pledges 2 wood/)).toBeDefined()
  expect(screen.queryByText('Shared supplies')).toBeNull()
  expect(screen.queryByText(/deposited food/)).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Select Bea at forest' }))
  const card = within(
    screen.getByRole('region', { name: 'Storehouse at forest' }),
  )
  expect(card.getByText('Bea, Cai')).toBeDefined()
  expect(card.getByText('Proposed by Ari at hour 3')).toBeDefined()
  expect(card.getByText('food 4 · water 2 · wood 1')).toBeDefined()
  expect(card.getByText('wood 3')).toBeDefined()
  fireEvent.click(card.getByText('Recent site activity'))
  expect(card.getByText(/Cai deposited food/)).toBeDefined()
  expect(card.queryByText(/Ari deposited food/)).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Select Ari at beach' }))
  change(51)
  await screen.findByText('Expired at hour 51')
  expect(screen.queryByText(/pledges 2 wood/)).toBeNull()
})

it('shows local votes and escrow, agent commitments and automatic deadlines', async () => {
  const read = await open()
  const council = {
    title: 'Workers council',
    location: 'forest',
    kind: 'council',
    rule: 'majority',
    proposed_at: 0,
    ratified_at: 2,
    members: ['a001', 'a002', 'a003'],
    leader: 'a003',
    levy: 'water',
    grant: { target: 'a002', resource: 'wood' },
    treasury: { food: 2, water: 0, wood: 1 },
    motion: {
      rule: 'elect',
      target: 'a001',
      resource: null,
      proposed_at: 5,
      electorate: ['a001', 'a002', 'a003'],
      support: ['a002'],
      oppose: ['a003'],
    },
  }
  const charter = {
    ...council,
    title: 'Shore club',
    location: 'beach',
    kind: 'club',
    members: [],
    ratified_at: null,
    leader: null,
    grant: null,
    motion: null,
  }
  const loan = {
    kind: 'loan',
    resource: 'wood',
    requested: 'food',
    location: 'forest',
    posted_at: 0,
    expires: 50,
    borrower: 'a001',
  }
  const changes = [
    {
      tick: 6,
      actor: 'a003',
      outcome: 'expired',
      location: 'beach',
      source: 'governance',
      proposal: { action: 'charter_expired' },
      organization_before: charter,
    },
    {
      tick: 7,
      actor: 'a001',
      outcome: 'denied',
      location: 'beach',
      proposal: { action: 'disburse' },
      organization_before: council,
    },
    {
      tick: 8,
      actor: 'a002',
      outcome: 'applied',
      location: 'beach',
      source: 'market',
      proposal: { action: 'default', target: 'a001' },
      contract_before: loan,
    },
    {
      tick: 9,
      actor: 'a003',
      outcome: 'accepted',
      location: 'forest',
      proposal: { action: 'contribute', resource: 'water' },
      organization_after: council,
    },
  ]
  read.mockImplementation(async (url) =>
    url === '/api/runs'
      ? Response.json(runs)
      : Response.json({
          state: {
            ...state,
            organizations: { a001: council, a002: charter },
            contracts: {
              a002: loan,
              a003: { ...loan, borrower: null, kind: 'job' },
              a001: {
                ...loan,
                borrower: null,
                kind: 'sale',
                location: 'beach',
              },
            },
          },
          events: changes,
        }),
  )
  fireEvent.click(screen.getByText('Refresh runs'))
  fireEvent.click(await screen.findByText('Institutions'))
  const panel = within(
    screen.getByRole('region', { name: 'Institutions for Ari' }),
  )
  const card = within(panel.getByRole('region', { name: 'Workers council' }))
  expect(card.getByText('Ari, Bea, Cai')).toBeDefined()
  expect(card.getByText('food 2 · water 0 · wood 1')).toBeDefined()
  expect(card.getByText('1 wood to Bea')).toBeDefined()
  expect(card.getByText('Support · Bea')).toBeDefined()
  expect(card.getByText('Oppose · Cai')).toBeDefined()
  expect(card.getByText('Uncast · Ari')).toBeDefined()
  expect(panel.getByText('Open until hour 48')).toBeDefined()
  expect(panel.getByText('Ari borrowed 1 wood')).toBeDefined()
  expect(panel.getByText('In escrow · 1 food')).toBeDefined()
  expect(panel.getByText('Offers 1 wood for 1 food')).toBeDefined()
  expect(panel.queryByText('Cai · job')).toBeNull()
  expect(panel.getByText(/Shore club · charter expired/)).toBeDefined()
  expect(panel.getByText(/loan · default/)).toBeDefined()
  expect(
    panel.getByText(/Workers council · contribute · 1 water/),
  ).toBeDefined()
  expect(panel.queryByText(/disburse/)).toBeNull()
})

it('opts into live island turns, pauses playback and replays only accepted actions', async () => {
  const move = {
    ...message,
    tick: 8,
    actor: 'a001',
    location: 'beach',
    proposal: { action: 'move', target: 'forest' },
  }
  const island = {
    ...state,
    sites: {
      ...state.sites,
      fields: { stock: {}, routes: [] },
      spring: { stock: {}, routes: [] },
    },
  }
  const read = vi.fn(async (url: string) =>
    Response.json(
      url === '/api/runs'
        ? runs
        : url.endsWith('/turns')
          ? [move]
          : { state: island, events: events.slice(0, 2) },
    ),
  )
  vi.stubGlobal('fetch', read)
  render(<Inspector />)
  fireEvent.click(screen.getByText('Inspect runs'))
  const watch = await screen.findByText('Watch island')
  expect(read).not.toHaveBeenCalledWith(
    '/api/runs/first/turns',
    expect.anything(),
  )
  fireEvent.click(watch)
  const viewer = within(
    screen.getByRole('region', { name: 'Island spectator' }),
  )
  fireEvent.click(await viewer.findByRole('button', { name: 'Ari at forest' }))
  fireEvent.click(viewer.getByLabelText('Pause viewer'))
  expect(viewer.getByText('Viewer paused')).toBeDefined()
  fireEvent.click(viewer.getByRole('button', { name: 'Replay' }))
  expect(viewer.getByRole('button', { name: 'Ari at beach' })).toBeDefined()
  expect(await viewer.findByText('“Wood nearby”')).toBeDefined()
  expect(viewer.queryByText(/Rejected/)).toBeNull()
  fireEvent.click(viewer.getByText('Latest'))
  expect(viewer.getByRole('button', { name: 'Ari at forest' })).toBeDefined()
  fireEvent.click(screen.getByText('Return to site map'))
  expect(screen.queryByRole('region', { name: 'Island spectator' })).toBeNull()
})
