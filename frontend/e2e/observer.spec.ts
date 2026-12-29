import { expect, test } from '@playwright/test'
import type { Status } from '../src/api'

test('checks model fit, confirms a local download and starts a run', async ({
  page,
}) => {
  const model = {
    name: 'alpha:4b',
    size: 2 ** 31,
    required: 2 ** 32,
    safe: true,
  }
  const state: Status = {
    os: 'macOS',
    cpu: 'Apple Silicon',
    gpu: 'Apple GPU',
    apple_silicon: true,
    ram: 2 ** 35,
    available: 2 ** 34,
    installed: true,
    running: true,
    models: [],
    catalog: [
      model,
      { ...model, name: 'beta:70b', required: 2 ** 36, safe: false },
    ],
    agents: ['agent_1', 'agent_2'],
    assignments: {},
    default_model: model.name,
    job: null,
    recommended: model.name,
    benchmarks: {},
  }
  const commands: string[] = []
  await page.route('**/api/**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (path === '/api/trials')
      return route.fulfill({ json: { readonly: false, runs: [] } })
    if (path === '/api/status') return route.fulfill({ json: state })
    expect(req.headers()['x-genesis']).toBe('1')
    expect(req.method()).toBe('POST')
    commands.push(path)
    if (path === '/api/preview')
      return route.fulfill({
        json: { size: model.size, digest: '1'.repeat(64) },
      })
    if (path === '/api/pull') {
      expect(req.postDataJSON()).toEqual({
        name: model.name,
        digest: '1'.repeat(64),
      })
      state.models = [model]
    }
    if (path === '/api/run')
      state.job = {
        status: 'Running the Island',
        busy: true,
        completed: 1,
        total: 2,
        error: null,
      }
    await route.fulfill({ json: { ok: true } })
  })
  await page.goto('/')
  const run = page.getByRole('button', { name: 'Run one hour' })
  await expect(run).toBeDisabled()
  const downloads = page.getByRole('button', { name: 'Download' })
  await expect(downloads.last()).toBeDisabled()
  page.once('dialog', (dialog) => dialog.accept())
  await downloads.first().click()
  await expect(run).toBeEnabled()
  await page.getByRole('button', { name: /Installed/ }).click()
  await expect(page.getByText('beta:70b')).toHaveCount(0)
  await run.click()
  await expect(page.getByRole('status')).toHaveText('Running the Island')
  await expect(run).toBeDisabled()
  expect(commands).toEqual(['/api/preview', '/api/pull', '/api/run'])
  for (const width of [390, 1280]) {
    await page.setViewportSize({ width, height: 800 })
    expect(
      await page.evaluate(() => document.documentElement.scrollWidth),
    ).toBeLessThanOrEqual(width)
  }
})
