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
