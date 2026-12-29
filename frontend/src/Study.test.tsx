// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { afterEach, expect, it, vi } from 'vitest'
import Study from './Study'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})
it('requires a new preview after changing a study and submits the reviewed distribution', async () => {
  const create = vi.fn()
  const fetcher = vi.fn(async () =>
    Response.json([
      {
        name: 'International',
        seconds: 132,
        assignments: { a001: 'local' },
        versions: { local: 'digest' },
      },
    ]),
  )
  vi.stubGlobal('fetch', fetcher)
  render(
    <Study
      templates={{ '002': ['International', { local: 4, other: 4 }] }}
      blocked={false}
      create={create}
    />,
  )
  const preview = () =>
    fireEvent.click(
      screen.getByRole('button', { name: 'Check models and estimate' }),
    )
  preview()
  await screen.findByText(/~3 min/)
  fireEvent.click(screen.getByText('7 days'))
  expect(screen.queryByText(/~3 min/)).toBeNull()
  fireEvent.change(screen.getByLabelText('Group size 1'), {
    target: { value: '5' },
  })
  preview()
  fireEvent.click(await screen.findByText('Create paused study'))
  expect(create).toHaveBeenCalledWith(
    expect.objectContaining({
      groups: { local: 5, other: 4 },
      duration_hours: 168,
      language: 'English',
    }),
  )
  expect(fetcher).toHaveBeenCalledTimes(2)
})

it('previews a single shared world with ordered, repeatable assignments', async () => {
  const fetcher = vi.fn(async (_url: string, _options: RequestInit) =>
    Response.json([]),
  )
  vi.stubGlobal('fetch', fetcher)
  render(
    <Study
      templates={{
        '002': ['International', { local: 4 }],
        '006': [
          'The Five Civilizations',
          { a: 20, b: 20, c: 20, d: 20, e: 20 },
        ],
      }}
      blocked={false}
      create={vi.fn()}
    />,
  )
  fireEvent.change(screen.getByLabelText('Research design'), {
    target: { value: '006' },
  })
  expect(screen.getByText('100 adults per world')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Experiment preset'), {
    target: { value: 'Technical' },
  })
  fireEvent.change(screen.getByLabelText('Model 2'), { target: { value: 'a' } })
  expect(screen.getByText('10 adults per world')).toBeTruthy()
  fireEvent.click(screen.getByText('Check models and estimate'))
  await screen.findByText('Create paused study')
  expect(JSON.parse(String(fetcher.mock.calls[0][1].body))).toMatchObject({
    template: '006',
    islands: ['a', 'a', 'c', 'd', 'e'],
    inhabitants: 2,
    duration_hours: 24,
    geography: { growth: false, distance: 8 },
  })
})
