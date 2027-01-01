// @vitest-environment jsdom
import { afterEach, expect, it, vi } from 'vitest'
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from '@testing-library/react'
import type { Snapshot } from './Inspector'
import IslandReports from './IslandReports'
import { history, activity, links, daily, type Event } from './islandHistory'

const A = 'beach_1234',
  B = 'beach_5678'
const origins = { a001: 'A', a002: 'B', a003: 'B' }
const bond = { affinity: 15, trust: 15, last_tick: 1 }
const profile = {
  age: 29,
  location: A,
  inventory: { food: 1 },
  traits: {},
  needs: { water: 40 },
  goal: 'Fish',
  skill: 'Fishing',
}
const say = (
  tick: number,
  actor = 'a001',
  target = 'a002',
  message = 'Shall we trade?',
): Event => ({
  actor,
  tick,
  location: A,
  outcome: 'accepted',
  proposal: { action: 'say', target, message, summary: 'private' },
})
const snapshot: Snapshot = {
  state: {
    tick: 26,
    sites: {
      [A]: { routes: [], stock: { food: 30 } },
      [B]: { routes: [], stock: { wood: 43 } },
    },
    agents: {
      a001: { ...profile, name: 'Ari', bonds: { a002: bond } },
      a002: { ...profile, name: 'Bea', bonds: { a001: bond } },
      a003: { ...profile, name: 'Cai', location: B },
    },
    atlas: {
      homes: { A, B },
      coasts: [A, B],
      origins,
      visited: {},
      reports: {},
      minerals: {},
      claims: {},
      settlements: {},
      projects: {},
      artifacts: {},
      contacts: {},
      deaths: {},
    },
  },
  events: [
    say(1),
    {
      ...say(3),
      outcome: 'invalid_recipient',
      proposal: {
        action: 'say',
        target: 'a002',
        summary: 'private',
        message: 'Rejected speech',
      },
    },
    say(24, 'a002', 'a001', 'Yes, tomorrow!'),
    { ...say(25, 'a002', 'a003', 'Good morning'), location: B },
  ],
}
afterEach(cleanup)
it('separates actual location, home groups, delivered replies and daily boundaries', () => {
  expect(activity(snapshot.events, origins)).toMatchObject({
    messages: 3,
    speakers: 2,
    foreign: 2,
    pairs: 2,
    reciprocal: 1,
  })
  expect(daily(snapshot.events, 26, origins).map((d) => d.messages)).toEqual([
    2, 1,
  ])
  expect(links(snapshot, Object.keys(origins))).toEqual([
    { type: 'friendship', left: 'a001', right: 'a002' },
  ])
  const back = {
    ...say(10),
    proposal: { action: 'arrival', target: A, summary: 'return' },
  }
  expect(activity([back, { ...back, location: B }], origins)).toMatchObject({
    landings: 2,
    arrivals: 1,
  })
})
it('includes the first partially clipped hour exactly once and reuses history during live updates and rewind', async () => {
  const events = Array.from({ length: 1300 }, (_, i) =>
    say(1 + Math.floor(i / 130), 'a001', 'a002', String(i)),
  )
  const page = (tick: number) =>
    events.filter((e) => e.tick <= tick).slice(-500)
  const at = (tick: number) => ({
    state: { ...snapshot.state, tick },
    events: page(tick),
  })
  const read = vi.fn(async (tick: number) => page(tick))
  const cache = await history(at(9), { through: 0, events: [] }, read)
  expect(cache.events).toEqual(events.slice(0, 1170))
  read.mockClear()
  const next = await history(at(10), cache, read)
  expect(next.events).toEqual(events)
  expect((await history(at(2), next, read)).events).toEqual(
    events.slice(0, 260),
  )
  expect(read).not.toHaveBeenCalled()
})
it('lets a viewer drill into conversations, browse daily history and select a checkpoint', async () => {
  const seek = vi.fn()
  const props = { snapshot, run: 'test', seek, choose: vi.fn() }
  const view = render(<IslandReports {...props} />)
  const click = (name: string) =>
    fireEvent.click(screen.getByRole('button', { name }))
  await screen.findByText('Activity by island')
  click('View conversations')
  expect(screen.getAllByRole('blockquote')).toHaveLength(3)
  expect(screen.queryByText(/Rejected speech|private/)).toBeNull()
  fireEvent.change(screen.getByLabelText('Conversation pair'), {
    target: { value: 'a001/a002' },
  })
  expect(screen.getAllByRole('blockquote')).toHaveLength(2)
  click('Island B')
  expect(screen.getAllByRole('blockquote')).toHaveLength(1)
  expect(screen.getByText('“Good morning”')).toBeTruthy()
  click('Island A')
  const input = screen.getByLabelText('Search report')
  fireEvent.change(input, { target: { value: 'tomorrow' } })
  expect(screen.getAllByRole('blockquote')).toHaveLength(1)
  view.rerender(
    <IslandReports
      {...props}
      snapshot={{ ...snapshot, state: { ...snapshot.state, tick: 27 } }}
    />,
  )
  await screen.findByText(/Saved hour 27/)
  expect(
    (screen.getByLabelText('Search report') as HTMLInputElement).value,
  ).toBe('tomorrow')
  click('Daily reports')
  fireEvent.click(screen.getByRole('button', { name: /Day 1/ }))
  expect(seek).toHaveBeenCalledWith(24)
  click('Society')
  expect(screen.getByText('friendship × 1')).toBeTruthy()
  click('Overview')
  expect(within(screen.getAllByRole('table')[0]).getByText('30')).toBeTruthy()
})

it('shows social needs for the selected island in 006B', async () => {
  const entry = {
    loneliness: 10,
    belonging: 24,
    curiosity: 45,
    replies: 1,
    acquaintances: { a003: 1 },
  }
  const community = {
    a001: entry,
    a002: { ...entry, loneliness: 30 },
    a003: { ...entry, loneliness: 80 },
  }
  const state = {
    ...snapshot.state,
    atlas: { ...snapshot.state.atlas!, community },
  }
  render(
    <IslandReports
      snapshot={{ ...snapshot, state }}
      run="social"
      seek={vi.fn()}
      choose={vi.fn()}
    />,
  )
  await screen.findByText('Activity by island')
  for (const name of ['Society', 'Island A'])
    fireEvent.click(screen.getByRole('button', { name }))
  expect(
    screen.getByText(/loneliness 20 · belonging 24 · curiosity 45/i),
  ).toBeTruthy()
})

it('compares well-being by location, keeps historical gaps and counts actual harvests', async () => {
  const seek = vi.fn()
  const props = { snapshot, run: 'quality', seek, choose: vi.fn() }
  const view = render(<IslandReports {...props} />)
  await screen.findByText('Activity by island')
  fireEvent.click(screen.getByRole('button', { name: 'Quality of Life' }))
  expect(screen.getByText(/recorded in 006C through 006N/)).toBeTruthy()
  const resident = {
    health: 91,
    happiness: 71,
    exposure: 0,
    illness: 0,
    fatigue: 10,
    stress_hours: 0,
    achievement: 40,
    leisure: 10,
  }
  const sample = { population: 2, health: 95, happiness: 75 }
  const survival = {
    people: {
      a001: resident,
      a002: { ...resident, health: 99 },
      a003: { ...resident, health: 50 },
    },
    capacity: { [A]: { food: 60 } },
    renewed: { [A]: { food: 7 } },
    weather: { '1234': 'storm', '5678': 'fair' },
    shelters: [A],
    causes: {},
    days: [{ tick: 24, samples: { '': sample, A: sample, B: sample } }],
  }
  const state = {
    ...snapshot.state,
    atlas: {
      ...snapshot.state.atlas!,
      survival,
      aid: {
        counts: { [A]: { water: 3 }, [B]: { water: 9 } },
        losses: {},
        open: [],
      },
    },
  }
  view.rerender(<IslandReports {...props} snapshot={{ ...snapshot, state }} />)
  await screen.findByText('storm')
  fireEvent.click(screen.getByRole('button', { name: 'Island A' }))
  expect(screen.getByText('Water given').textContent).toBe('Water given3')
  expect(screen.getByText('Sleep and recovery')).toBeTruthy()
  expect(screen.getByText(/2 living/)).toBeTruthy()
  expect(screen.getByText('60 · 50% left')).toBeTruthy()
  expect(screen.queryByText('fair')).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Day 1' }))
  expect(seek).toHaveBeenCalledWith(24)
  expect(
    activity(
      [
        {
          ...say(1),
          harvest: 3,
          proposal: { action: 'gather', resource: 'food', summary: 'gather' },
        },
      ],
      origins,
    ).food,
  ).toBe(3)
})

it('tracks family care, local inheritances and fatal contests by island', async () => {
  const seek = vi.fn()
  const choose = vi.fn()
  const generations = {
    relationships: {
      a001: {
        preferences: {
          companionship: 80,
          children: 72,
          independence: 40,
          legacy: 50,
          caregiving: 95,
        },
        outlook: {
          hour: 21,
          site: A,
          people_here: 1,
          most_seen_here: 3,
          children_here: 0,
          known_deaths: 1,
          family: 48,
          concern: 55,
          legacy: 61,
          attraction: {},
        },
        ties: { a003: 70 },
        care_given: 5,
        care_joy: 4,
        last_care: { hour: 23, child: 'a003' },
      },
    },
    year_hours: 4,
    depth: { a001: 1, a002: 1, a003: 2 },
    children: { a001: ['a003'], a002: ['a003'], a003: [] },
    care: { a003: { food: 2, water: 3 } },
    estates: {
      a002: { site: A, hour: 22, shares: { a003: { wood: 2 } }, collected: {} },
    },
    conflicts: [
      {
        site: A,
        hour: 22,
        winner: 'a001',
        loser: 'a002',
        injury: 30,
        fatal: true,
      },
    ],
  }
  const state = {
    ...snapshot.state,
    atlas: {
      ...snapshot.state.atlas!,
      generations,
      continuity: {},
      births: { a003: { hour: 9, site: B, parents: ['a001', 'a002'] } },
      deaths: { a002: 22 },
    },
  }
  render(
    <IslandReports
      snapshot={{ ...snapshot, state }}
      run="families"
      seek={seek}
      choose={choose}
    />,
  )
  await screen.findByText('Activity by island')
  fireEvent.click(screen.getByRole('button', { name: 'Generations' }))
  expect(screen.getByText(/2 food and 3 water/)).toBeTruthy()
  expect(screen.getByText(/Desire for children 72/)).toBeTruthy()
  expect(screen.getByText(/Interest in children 48/)).toBeTruthy()
  expect(screen.getByText(/local peak 3/)).toBeTruthy()
  expect(screen.getByText(/Happiness bonus \+4/)).toBeTruthy()
  expect(screen.getByText(/Awaiting collection/)).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Hour 22' }))
  expect(seek).toHaveBeenCalledWith(22)
  fireEvent.click(screen.getByRole('button', { name: 'Island B' }))
  expect(screen.getByText('No contests here.')).toBeTruthy()
  expect(screen.queryByText(/Desire for children 72/)).toBeNull()
  expect(screen.queryByText(/Interest in children 48/)).toBeNull()
  expect(screen.getByText('No estates with heirs here.')).toBeTruthy()
  fireEvent.click(screen.getByRole('button', { name: 'Hour 9' }))
  expect(seek).toHaveBeenCalledWith(9)
})

it.each([false, true])(
  'scopes goals and practice by island (learning %s)',
  async (enabled) => {
    const life = {
      fear: 33,
      grief: 11,
      regret: 2,
      goals: [{ hour: 1, goal: 'Find shade' }],
      motives: { comfort: 60 },
      memories: [],
      teachings: [{ from: 'a002', practice: 'gather wood' }],
    }
    const agency = {
      a001: life,
      a002: { ...life, goals: [], teachings: [] },
      a003: { ...life, goals: [{ hour: 1, goal: 'Go fishing' }] },
    }
    const state = {
      ...snapshot.state,
      atlas: {
        ...snapshot.state.atlas!,
        agency,
        learning: enabled
          ? {
              a001: {
                practice: { gather: 3 },
                setbacks: [
                  {
                    hour: 5,
                    attempt: ['settle', null, A],
                    result: 'needs_wood',
                    count: 2,
                  },
                ],
              },
              a003: { practice: { hunt: 2 } },
            }
          : undefined,
      },
    }
    render(
      <IslandReports
        snapshot={{ ...snapshot, state }}
        run="agency"
        seek={vi.fn()}
        choose={vi.fn()}
      />,
    )
    await screen.findByText('Activity by island')
    for (const name of ['Society', 'Island A'])
      fireEvent.click(screen.getByRole('button', { name }))
    expect(screen.getByText(/Hour 1 · Find shade/)).toBeTruthy()
    expect(screen.getByText(/gather wood/)).toBeTruthy()
    expect(screen.queryByText(/Go fishing/)).toBeNull()
    expect(Boolean(screen.queryByText(/Practice · gather · 3/))).toBe(enabled)
    expect(Boolean(screen.queryByText(/needs wood × 2/))).toBe(enabled)
    expect(screen.queryByText(/Practice · hunt/)).toBeNull()
  },
)

it('shows writing evidence by place of creation and links to the first saved hour', async () => {
  const seek = vi.fn()
  const item = {
    author: 'a001',
    hour: 5,
    material: 'wood',
    title: 'Paths',
    text: '△ = uphill',
    site: A,
    root: 'm5-a001',
    readers: { a002: 9 },
    signers: {},
  }
  const writing = {
    items: { 'm5-a001': item },
    sites: { [B]: ['m5-a001'] },
    carried: {},
    first: {
      A: { writing: { hour: 5, actor: 'a001', site: A, mark: 'm5-a001' } },
    },
  }
  const state = {
    ...snapshot.state,
    atlas: { ...snapshot.state.atlas!, writing },
  }
  render(
    <IslandReports
      snapshot={{ ...snapshot, state }}
      run="marks"
      seek={seek}
      choose={vi.fn()}
    />,
  )
  await screen.findByText('Activity by island')
  const click = (name: string) =>
    fireEvent.click(screen.getByRole('button', { name }))
  click('Writing')
  expect(screen.getByText(/Now Island B/)).toBeTruthy()
  expect(screen.getByText(/Educational institution/)).toBeTruthy()
  click('Hour 5')
  expect(seek).toHaveBeenCalledWith(5)
  click('Open m5-a001')
  expect(screen.getByText('△ = uphill')).toBeTruthy()
  click('Island B')
  expect(screen.getByText('No inscriptions recorded here yet.')).toBeTruthy()
  click('Island A')
  expect(screen.getByText('△ = uphill')).toBeTruthy()
})

it('compares wild stocks, local losses, herds and saved days on 006G', async () => {
  const seek = vi.fn()
  const region = {
    profile: 'Fertile fields',
    fertility: 180,
    initial: { fish: 12 },
    totals: { 'spoiled food': 3 },
    losses: { fish: 24 },
  }
  const site = {
    stock: { fish: 0 },
    capacity: { fish: 12 },
    plots: {},
    herds: { goat: { size: 2, tended: 17 } },
  }
  const row = { fish: 0, trees: 5, wild: 0 }
  const ecology = {
    season: 'spring',
    regions: {
      A: {
        ...region,
        coast: {
          stock: 17,
          capacity: 20,
          shore_before: 5,
          notes: ['Smoke on the horizon.'],
          trips: 2,
          caught: 3,
          injuries: 1,
        },
      },
      B: { ...region, profile: 'Rich coast', losses: {} },
    },
    zones: { [A]: 'A', [B]: 'B' },
    sites: { [A]: site, [B]: { ...site, stock: { fish: 10 }, herds: {} } },
    bags: {},
    offers: {},
    history: [
      { hour: 24, values: { A: row, B: { ...row, fish: 10, wild: 10 } } },
    ],
  }
  const state = {
    ...snapshot.state,
    atlas: {
      ...snapshot.state.atlas!,
      ecology,
      scarcity: {
        cargo: {},
        sites: Object.fromEntries(
          [A, B].map((loc) => [
            loc,
            {
              built: Object.fromEntries(
                loc === A ? [['well', { builder: 'a001', hour: 21 }]] : [],
              ),
              water: 0,
              ground: 10,
              power: 0,
              stores: {},
              pressure: 3,
              damage: 5,
              trees: [],
              totals: {},
            },
          ]),
        ),
      },
    },
  }
  render(
    <IslandReports
      snapshot={{
        ...snapshot,
        state,
        events: [
          {
            ...say(4),
            proposal: {
              action: 'fish',
              target: 'offshore_fish',
              summary: 'Catch offshore fish',
            },
            outcome: 'rough_seas',
            injury: 6,
          },
          {
            ...say(5),
            proposal: {
              action: 'collect',
              target: 'sand',
              summary: 'Gather wood',
            },
            resource_action: 'collect_sand',
            outcome: 'resource_mismatch',
          },
          {
            ...say(9),
            location: B,
            proposal: {
              action: 'collect',
              target: 'sand',
              summary: 'Collect sand',
            },
            harvest: 2,
          },
        ],
      }}
      run="eco"
      seek={seek}
      choose={vi.fn()}
    />,
  )
  await screen.findByText('Activity by island')
  const click = (name: string) =>
    fireEvent.click(screen.getByRole('button', { name }))
  click('Ecosystem')
  expect(screen.getByText('Lost · h24')).toBeTruthy()
  expect(screen.getByText(/10 \/ 12/)).toBeTruthy()
  click('Island A')
  expect(screen.queryByText(/Rich coast/)).toBeNull()
  expect(screen.getByText(/Domestic goat × 2/)).toBeTruthy()
  expect(screen.getByText(/built well/)).toBeTruthy()
  expect(screen.getByText(/Fish caught offshore 3/)).toBeTruthy()
  expect(screen.getByText(/rough seas, no catch/)).toBeTruthy()
  expect(screen.getByText(/Smoke on the horizon/)).toBeTruthy()
  expect(
    screen.getByText(/0 sand collected · Blocked mismatches 1/),
  ).toBeTruthy()
  click('24')
  expect(seek).toHaveBeenCalledWith(24)
  click('Island B')
  expect(screen.queryByText(/Domestic goat/)).toBeNull()
  expect(screen.queryByText(/built well/)).toBeNull()
  expect(screen.queryByText(/Smoke on the horizon/)).toBeNull()
  expect(
    screen.getByText(/2 sand collected · Blocked mismatches 0/),
  ).toBeTruthy()
})

it('shows both founding models and messages between them on the same island', async () => {
  const models = { a001: 'gemma3:4b', a002: 'granite3.3:8b', a003: 'other' }
  const state = {
    ...snapshot.state,
    atlas: { ...snapshot.state.atlas!, origins: { ...origins, a002: 'A' } },
  }
  render(
    <IslandReports
      snapshot={{ ...snapshot, state, models }}
      run="mixed"
      seek={vi.fn()}
      choose={vi.fn()}
    />,
  )
  await screen.findByText('Activity by island')
  expect(screen.getByText('1× gemma3:4b · 1× granite3.3:8b')).toBeTruthy()
  fireEvent.click(screen.getAllByRole('button', { name: 'Island A' })[0])
  expect(screen.getByText('To another model')).toBeTruthy()
  const row = screen.getByText('granite3.3:8b').closest('tr')!
  expect(within(row).getAllByRole('cell').at(-1)?.textContent).toBe('1')
})

it('filters council seats and actual exchanges independently and links to the saved hour', async () => {
  const seek = vi.fn()
  const civic = {
    groups: {
      a001: {
        name: 'Harbor Circle',
        seat: A,
        members: ['a001', 'a002'],
        guard: [],
        envoy: 'a001',
        custom: { title: 'First rain', belief: 'Share the harvest' },
        specialty: 'water',
        ballot: null,
        offers: {},
      },
    },
    lands: { [A]: 'a001' },
    relations: {},
    totals: { [B]: { exchange: 1 } },
    heritage: {},
    history: [
      {
        hour: 18,
        site: B,
        kind: 'exchange',
        group: 'a001',
        paid: 'water',
        received: 'wood',
      },
    ],
  }
  const state = {
    ...snapshot.state,
    atlas: { ...snapshot.state.atlas!, civic },
  }
  render(
    <IslandReports
      snapshot={{ ...snapshot, state }}
      run="civic"
      seek={seek}
      choose={vi.fn()}
    />,
  )
  await screen.findByText('Activity by island')
  const click = (name: string) =>
    fireEvent.click(screen.getByRole('button', { name }))
  click('Civilizations')
  expect(screen.getByText('First rain')).toBeTruthy()
  click('Island A')
  expect(screen.getByText('Treaty exchanges').textContent).toBe(
    'Treaty exchanges0',
  )
  click('Island B')
  expect(screen.getByText('Treaty exchanges').textContent).toBe(
    'Treaty exchanges1',
  )
  expect(screen.queryByText('First rain')).toBeNull()
  click('H18')
  expect(seek).toHaveBeenCalledWith(18)
})
