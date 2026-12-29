import { expect, test } from '@playwright/test'

test('creates, starts, pauses and inspects an Island trial', async ({
  page,
}) => {
  const trial = {
    id: 'test-run',
    name: 'Encounter',
    tick: 0,
    running: false,
    finished: false,
    decisions: 0,
    error: null,
  }
  const profile = {
    age: 35,
    skill: 'fishing',
    goal: 'Meet peers',
    location: 'beach',
    needs: {},
    inventory: {},
    traits: {},
  }
  const agents = {
    a001: { ...profile, name: 'Ari' },
    a002: { ...profile, name: 'Bea' },
  }
  let created = false
  await page.route('**/api/**', async (route) => {
    const req = route.request()
    const path = new URL(req.url()).pathname
    if (req.method() === 'POST') {
      expect(req.headers()['x-genesis']).toBe('1')
      if (path === '/api/trials') {
        expect(req.postDataJSON().name).toBe('Encounter')
        created = true
      } else if (path.endsWith('/start')) trial.running = true
      else if (path.endsWith('/pause'))
        Object.assign(trial, { running: false, tick: 1, decisions: 2 })
      else throw Error(path)
      return route.fulfill({ json: { id: trial.id } })
    }
    const data: Record<string, unknown> = {
      '/api/status': {
        running: true,
        models: [],
        installed: true,
        ram: 100,
        available: 80,
        catalog: [],
        agents: [],
        assignments: {},
        benchmarks: {},
        default_model: 'local',
      },
      '/api/trials': { readonly: false, runs: created ? [trial] : [] },
      '/api/runs': [trial],
      '/api/runs/test-run': {
        state: { agents, tick: trial.tick },
        events: [
          {
            tick: 1,
            location: 'beach',
            actor: 'a002',
            proposal: {
              action: 'say',
              target: 'a001',
              message: 'Fresh water nearby',
            },
            outcome: 'accepted',
          },
        ],
      },
    }
    return route.fulfill({ json: data[path] })
  })
  await page.goto('/')
  const button = (name: string) =>
    page.getByRole('button', { name, exact: true })
  await button('New trial').click()
  await page.getByLabel('Trial name').fill('Encounter')
  await button('Create trial').click()
  await button('Start trial').click()
  await button('Pause trial').click()
  await expect(page.getByText('Hour 1', { exact: true })).toBeVisible()
  await button('Inspect runs').click()
  await button('Conversations').click()
  const search = page.getByLabel('Search delivered messages')
  await search.fill('water')
  await expect(page.getByText('Fresh water nearby')).toBeVisible()
  await search.fill('forest')
  await expect(page.getByText('Fresh water nearby')).toHaveCount(0)
})
