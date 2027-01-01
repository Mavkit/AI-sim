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
  fireEvent.change(screen.getByLabelText('Model 2'), {
    target: { value: 'a' },
  })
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

it('restores each design and saves ordered island models without launching', async () => {
  const fetcher = vi.fn(async (_url: string, _options: RequestInit) =>
    Response.json({ ok: true }),
  )
  vi.stubGlobal('fetch', fetcher)
  const refreshModels = vi.fn()
  render(
    <Study
      templates={{
        '002': ['Mixed', { a: 1 }],
        '006': ['Shared', { a: 20, b: 20 }],
      }}
      saved={{
        '006': {
          rows: [
            ['b', 4],
            ['b', 4],
          ],
          observer: 'a',
        },
      }}
      blocked={false}
      create={vi.fn()}
      refreshModels={refreshModels}
    />,
  )
  fireEvent.change(screen.getByLabelText('Research design'), {
    target: { value: '006' },
  })
  expect(screen.getByText('8 adults per world')).toBeTruthy()
  expect(screen.getByDisplayValue('a')).toBeTruthy()
  fireEvent.change(screen.getByLabelText('Model 2'), {
    target: { value: 'c' },
  })
  fireEvent.click(screen.getByText('Save study models'))
  expect(fetcher.mock.calls[0][0]).toBe('/api/study-models')
  expect(JSON.parse(String(fetcher.mock.calls[0][1].body))).toEqual({
    template: '006',
    islands: ['b', 'c'],
    inhabitants: 4,
    observer_model: 'a',
  })
  await vi.waitFor(() => expect(refreshModels).toHaveBeenCalled())
})

it.each(['006B', '006C', '006D', '006E', '006F', '006G'])(
  'previews %s as a matched run with five islands and voluntary replies',
  async (id) => {
    const fetcher = vi.fn(async (_url: string, _options: RequestInit) =>
      Response.json([]),
    )
    vi.stubGlobal('fetch', fetcher)
    render(
      <Study
        templates={{
          '002': ['International', { local: 4 }],
          [id]: [
            'Social development',
            { a: 20, b: 20, c: 20, d: 20, gemma: 20 },
          ],
        }}
        blocked={false}
        create={vi.fn()}
      />,
    )
    fireEvent.change(screen.getByLabelText('Research design'), {
      target: { value: id },
    })
    expect(screen.getByText(/extra reply turns/)).toBeTruthy()
    fireEvent.click(screen.getByText('Check models and estimate'))
    await screen.findByText('Create paused study')
    expect(JSON.parse(String(fetcher.mock.calls[0][1].body))).toMatchObject({
      template: id,
      islands: ['a', 'b', 'c', 'd', 'gemma'],
      inhabitants: 20,
      duration_hours: ['006F', '006G'].includes(id)
        ? 24000
        : id === '006E'
          ? 800
          : 168,
      decision_interval: 4,
      seed: 41,
      assignment_seed: 41,
      geography: {
        growth: ['006F', '006G'].includes(id) || id === '006D' || id === '006E',
        aging_days: ['006F', '006G'].includes(id)
          ? 5
          : id === '006D' || id === '006E'
            ? 1
            : 365,
        distance: 8,
      },
    })
  },
)

it.each(['006H', '006I', '006J', '006K', '006L', '006M', '006N'])(
  '%s previews five islands and pins all six versions',
  async (id) => {
    const models = {
      a: 20,
      b: 20,
      c: 20,
      d: 20,
      'gemma3:4b': 10,
      'granite3.3:8b': 10,
    }
    const versions = Object.fromEntries(
      Object.keys(models).map((name) => [name, 'pin-' + name]),
    )
    const fetcher = vi.fn(async (_url: string, _options: RequestInit) =>
      Response.json([
        {
          name: id,
          seconds: 120,
          assignments: { a082: 'granite3.3:8b', a081: 'gemma3:4b' },
          versions,
        },
      ]),
    )
    vi.stubGlobal('fetch', fetcher)
    const create = vi.fn()
    render(
      <Study
        templates={{
          '002': ['International', { local: 4 }],
          [id]: ['Mixed', models],
        }}
        blocked={false}
        create={create}
      />,
    )
    fireEvent.change(screen.getByLabelText('Research design'), {
      target: { value: id },
    })
    expect(screen.getByText('100 adults per world')).toBeTruthy()
    expect(
      screen.getByText(
        'granite3.3:8b × ' +
          (id === '006L' || id === '006M' || id === '006N' ? 2 : 10),
      ),
    ).toBeTruthy()
    expect(
      screen.getByText(
        'gemma3:4b × ' +
          (id === '006L' || id === '006M' || id === '006N' ? 2 : 10),
      ),
    ).toBeTruthy()
    expect(screen.queryByText('Add island')).toBeNull()
    fireEvent.click(screen.getByText('Check models and estimate'))
    fireEvent.click(await screen.findByText('Create paused study'))
    expect(create.mock.calls[0][0]).toMatchObject({
      template: id,
      islands: ['a', 'b', 'c', 'd', 'gemma3:4b'],
      inhabitants: 20,
      duration_hours: 24000,
      decision_interval: 4,
      geography: { aging_days: 5, growth: true, limit: 150 },
      reviewed_versions: versions,
    })
  },
)
