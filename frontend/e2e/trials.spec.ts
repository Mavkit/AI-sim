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

for (const shared of [false, true])
  test(
    shared
      ? 'reviews Experiment 006 with matched islands and growth disabled'
      : 'reviews an international study before creating paused worlds',
    async ({ page }) => {
      const groups = {
        'llama3.2:1b': 4,
        'qwen3:8b': 4,
        'ministral-3:8b': 4,
        'munin-ministral3:8b': 4,
        'gpt-oss:20b': 4,
      }
      let created = false
      await page.route('**/api/**', async (route) => {
        const req = route.request()
        const path = new URL(req.url()).pathname
        if (path === '/api/status')
          return route.fulfill({
            json: {
              installed: true,
              running: true,
              ram: 2 ** 35,
              available: 2 ** 34,
              models: [],
              agents: [],
              catalog: [],
              benchmarks: {},
              assignments: {},
            },
          })
        if (req.method() === 'GET')
          return route.fulfill({
            json: {
              readonly: false,
              studies: {
                '002': ['The Intelligence Gap · International Edition', groups],
                '006': [
                  'The Five Civilizations',
                  Object.fromEntries(Object.keys(groups).map((k) => [k, 20])),
                ],
              },
              runs: created
                ? [{ id: 'demo', name: 'International', tick: 0, decisions: 0 }]
                : [],
            },
          })
        if (shared) {
          expect(req.postDataJSON()).toMatchObject({
            template: '006',
            inhabitants: 2,
            islands: Object.keys(groups),
            duration_hours: 24,
            geography: { growth: false },
          })
        } else expect(req.postDataJSON().groups).toEqual(groups)
        if (path.endsWith('/preview'))
          return route.fulfill({
            json: [
              {
                name: 'International',
                seconds: 360,
                assignments: { a001: 'qwen3:8b' },
                versions: { 'qwen3:8b': 'digest' },
              },
            ],
          })
        created = true
        return route.fulfill({ json: { id: 'demo' } })
      })
      await page.goto('/')
      const click = (name: string) =>
        page.getByRole('button', { name, exact: true }).click()
      await click('New trial')
      await click('International studies')
      if (shared) {
        await page.getByLabel('Research design').selectOption('006')
        await expect(page.getByText('100 adults per world')).toBeVisible()
        await page.getByLabel('Experiment preset').selectOption('Technical')
        await expect(page.getByLabel('Population growth')).toBeDisabled()
        await expect(page.getByText('10 adults per world')).toBeVisible()
      } else await expect(page.getByText('20 adults per world')).toBeVisible()
      await click('Check models and estimate')
      await expect(page.getByText(/~6 min/)).toBeVisible()
      for (const width of [390, 1280]) {
        await page.setViewportSize({ width, height: 800 })
        expect(
          await page.evaluate(() => document.documentElement.scrollWidth),
        ).toBeLessThanOrEqual(width)
      }
      await click('Create paused study')
      await expect(page.getByText('Paused', { exact: true })).toBeVisible()
    },
  )
