// @vitest-environment jsdom
import { fireEvent, render, screen } from '@testing-library/react'
import { it, expect, vi } from 'vitest'
import Archipelago from './Archipelago'

it('filters geography, selects a resident and seeks to recorded evidence', () => {
  const choose = vi.fn(),
    seek = vi.fn()
  render(
    <Archipelago
      id="a001"
      choose={choose}
      seek={seek}
      search={vi.fn()}
      atlas={{
        homes: { A: 'beach_1000', B: 'beach_2000' },
        coasts: ['beach_1000', 'beach_2000'],
        origins: { a001: 'A', a002: 'B' },
        visited: { a001: ['beach_1000', 'lake_1000'], a002: ['beach_2000'] },
        reports: {},
        minerals: {},
        claims: {},
        settlements: {},
        projects: {},
        artifacts: {},
        contacts: {},
        deaths: {},
      }}
      agents={{
        a001: { name: 'Ari', location: 'beach_1000', inventory: {} },
        a002: { name: 'Bea', location: 'beach_2000', inventory: {} },
      }}
      models={{ a001: 'local', a002: 'local' }}
      sites={{
        lake_1000: { stock: { water: 997 } },
        beach_1000: { stock: {} },
        beach_2000: { stock: {} },
      }}
      research={{
        rows: { A: { living: 1 }, B: { living: 1 } },
        timeline: { A: [[4, 'a001', 'settle', 'beach_1000']] },
        routes: [],
        exchanges: [],
        migrations: [],
        conflicts: [],
      }}
    />,
  )
  expect(screen.getByRole('button', { name: 'Island B' })).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Geography'), {
    target: { value: 'A' },
  })
  expect(screen.queryByRole('button', { name: 'Island B' })).toBeNull()
  fireEvent.click(screen.getByText(/lake ·/))
  expect(screen.queryByText(/997/)).toBeNull()
  expect(screen.getByText(/current conditions unknown/)).toBeTruthy()
  fireEvent.click(screen.getByText(/beach 1/))
  fireEvent.click(screen.getByRole('button', { name: /Ari/ }))
  expect(choose).toHaveBeenCalledWith('a001')
  fireEvent.click(screen.getByRole('button', { name: /settle/ }))
  expect(seek).toHaveBeenCalledWith(4)
})
