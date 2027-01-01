// @vitest-environment jsdom
import { act, cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import WorldViewer from './WorldViewer'
import type { Snapshot } from './Inspector'
import { frames, scene, boatPoint, layout } from './worldPlayback'

const home = 'beach_1000',
  away = 'beach_2000'
const profile = {
  age: 25,
  skill: 'fishing',
  goal: 'Meet my needs',
  needs: {},
  traits: {},
  inventory: {},
}
const initial: Snapshot = {
  state: {
    tick: 0,
    agents: {
      a001: { ...profile, name: 'Ari', location: home },
      a002: { ...profile, name: 'Bea', location: home },
    },
    atlas: {
      homes: { A: home, B: away },
      coasts: [home, away],
      origins: { a001: 'A', a002: 'A' },
      deaths: {},
      contacts: {},
      visited: {},
      reports: {},
      projects: {},
      artifacts: {},
      minerals: {},
      settlements: {},
      claims: {},
    },
  },
  events: [],
}
function turn(
  tick: number,
  action: string,
  location: string,
  target: string,
  message?: string,
) {
  return {
    tick,
    actor: 'a001',
    location,
    outcome: 'accepted',
    proposal: { action, target, message, summary: 'private' },
  }
}
const final: Snapshot = {
  state: {
    ...initial.state,
    tick: 10,
    agents: {
      ...initial.state.agents,
      a001: { ...initial.state.agents.a001, location: 'forest_2000' },
    },
  },
  events: [
    {
      ...turn(1, 'say', home, 'a002', 'Undelivered'),
      outcome: 'invalid_recipient',
    },
    turn(1, 'say', home, 'a002', 'Meet me at the dock'),
    turn(2, 'travel', home, 'east'),
    turn(10, 'arrival', away, home),
    turn(10, 'move', away, 'forest_2000'),
  ],
}
afterEach(() => {
  cleanup()
  vi.useRealTimers()
})
it('reconstructs the sea leg before an arrival and a move in the same hour', () => {
  const list = frames(final)
  expect(list).toHaveLength(5)
  expect(scene(final, list, 0, 1).locations.a001).toBe(home)
  expect(scene(final, list, 1, 2).trips.a001).toEqual({
    origin: home,
    destination: away,
    arrival: 10,
  })
  expect(scene(final, list, 2, 10).locations.a001).toBe('sea_a001')
  expect(scene(final, list, 3, 10).locations.a001).toBe(away)
  expect(scene(final, list, 4, 10).locations.a001).toBe('forest_2000')
  const { islands } = layout(initial.state.atlas!)
  expect(boatPoint(islands[0], islands[1], 0.5).x).toBe(424)
})
it('uses the actual landfall for a failed crossing', () => {
  const back = {
    ...initial,
    events: [turn(1, 'travel', home, 'east'), turn(9, 'arrival', home, home)],
  }
  const list = frames(back)
  expect(scene(back, list, 0, 1).trips.a001.destination).toBe(home)
  expect(list[1].tick).toBe(5)
})
it('animates delivered speech and passage on checkpoint updates, with viewer-only controls', () => {
  vi.useFakeTimers()
  const choose = vi.fn()
  const view = (snapshot: Snapshot) => (
    <WorldViewer
      snapshot={snapshot}
      following
      selected="a002"
      choose={choose}
    />
  )
  const screenView = render(view(initial))
  const button = (name: string) => screen.getByRole('button', { name })
  const advance = (ms: number) =>
    act(() => {
      vi.advanceTimersByTime(ms)
    })
  fireEvent.click(button('Pause viewer'))
  screenView.rerender(view(final))
  advance(5000)
  expect(screen.queryByText(/Meet me/)).toBeNull()
  fireEvent.click(button('Play viewer'))
  advance(350)
  expect(screen.getByText('“Meet me at the dock”')).toBeTruthy()
  expect(screen.queryByText(/Undelivered|private/)).toBeNull()
  advance(4000)
  fireEvent.click(button('Ari · A at sea from A to B'))
  expect(choose).toHaveBeenCalledWith('a001')
  advance(1600)
  advance(1600)
  expect(button('Ari · A at beach_2000')).toBeTruthy()
  advance(1600)
  expect(button('Ari · A at forest_2000')).toBeTruthy()
  fireEvent.click(button('Replay'))
  expect(button('Ari · A at beach_1000')).toBeTruthy()
  fireEvent.click(button('Latest'))
  expect(button('Ari · A at forest_2000')).toBeTruthy()
  fireEvent.click(button('Zoom to island B'))
  expect(
    (screen.getByLabelText('World camera') as HTMLSelectElement).value,
  ).toBe('B')
})

it('plays a group remark once and keeps separate answers distinct', () => {
  const audience = ['a002', 'a003']
  const list = frames({
    ...initial,
    events: [
      ...audience.map((id) => ({
        ...turn(1, 'say', home, id, 'Meet at the dock?'),
        audience,
      })),
      turn(2, 'say', home, 'a002', 'Bring water'),
      turn(2, 'say', home, 'a003', 'Bring wood'),
    ],
  })
  expect(list.map((frame) => frame.events[0].proposal?.message)).toEqual([
    'Meet at the dock?',
    'Bring water',
    'Bring wood',
  ])
  expect(new Set(list.map((frame) => frame.key)).size).toBe(3)
})

it('shows living wildlife by habitat, with optional animation and real encounters', () => {
  const snapshot: Snapshot = {
    ...initial,
    state: {
      ...initial.state,
      tick: 26,
      atlas: {
        ...initial.state.atlas!,
        ecology: {
          season: 'spring',
          regions: {},
          history: [],
          bags: {},
          offers: {},
          zones: { forest_1000: 'A', forest_2000: 'B' },
          sites: {
            forest_1000: {
              stock: { boar: 3 },
              capacity: {},
              herds: {},
              plots: {},
            },
            forest_2000: {
              stock: { boar: 0 },
              capacity: {},
              herds: {},
              plots: {},
            },
          },
        },
      },
    },
    events: [
      {
        ...turn(25, 'hunt', 'forest_1000', 'boar'),
        outcome: 'escaped_boar',
        injury: 8,
      },
      { ...turn(26, 'fish', home, 'fish'), outcome: 'unavailable' },
    ],
  }
  const { container } = render(
    <WorldViewer
      snapshot={snapshot}
      following
      selected="a001"
      choose={() => {}}
    />,
  )
  expect(container.querySelectorAll('.wild-boar')).toHaveLength(1)
  expect(screen.getByText(/Boar escaped · injury 8/)).toBeTruthy()
  expect(screen.queryByText(/Caught fish/)).toBeNull()
  fireEvent.click(screen.getByRole('button', { name: 'Wildlife on' }))
  expect(container.querySelector('.wildlife')).toBeNull()
})

it('can expand the spectator and return with Escape when native fullscreen is unavailable', () => {
  render(
    <WorldViewer
      snapshot={initial}
      following
      selected="a001"
      choose={() => {}}
    />,
  )
  fireEvent.click(screen.getByRole('button', { name: 'Full screen' }))
  expect(
    screen.getByLabelText('World spectator').classList.contains('expanded'),
  ).toBe(true)
  fireEvent.keyDown(document, { key: 'Escape' })
  expect(
    screen.getByLabelText('World spectator').classList.contains('expanded'),
  ).toBe(false)
})
