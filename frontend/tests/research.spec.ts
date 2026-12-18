import { readFile } from 'node:fs/promises'
import { expect, test, type Page } from '@playwright/test'
import { stages, type ResearchRun, type StageStatus } from '../src/lib/api'

const topic = 'Grid-scale energy storage'
const report = [
  '## Storage report',
  '',
  '[Source](https://example.com/storage)',
  '',
  '<img src="/unexpected-image" onerror="window.unexpected = true">',
].join('\n')

function snapshot(status: ResearchRun['status']): ResearchRun {
  const stageStates: Record<ResearchRun['status'], StageStatus[]> = {
    queued: ['pending', 'pending', 'pending', 'pending'],
    running: ['completed', 'running', 'pending', 'pending'],
    completed: ['completed', 'completed', 'completed', 'completed'],
    failed: ['completed', 'failed', 'pending', 'pending'],
  }
  return {
    id: 'test-run',
    topic,
    status,
    stages: stages.map((stage, index) => ({ stage, status: stageStates[status][index] })),
    outputs: {
      search: status === 'queued' ? null : '<b>Search output</b>',
      reader: status === 'completed' ? 'Extracted output' : null,
      writer: status === 'completed' ? report : null,
      critic: status === 'completed' ? 'Score: 8/10' : null,
    },
    error: status === 'failed' ? { stage: 'reader', message: 'The reader stage failed.' } : null,
  }
}

async function mockSubmission(page: Page) {
  const submission = { topics: [] as string[] }
  await page.route('**/api/research', async (route) => {
    expect(route.request().method()).toBe('POST')
    submission.topics.push(route.request().postDataJSON().topic)
    await route.fulfill({ status: 202, json: { id: 'test-run' } })
  })
  return submission
}

async function submit(page: Page) {
  await page.getByRole('button', { name: topic }).click()
  await page.getByRole('button', { name: 'Run research' }).click()
}

test('validates topics before sending them and fills examples', async ({ page }) => {
  const submission = await mockSubmission(page)
  await page.goto('/')
  const input = page.getByRole('textbox', { name: 'Research topic' })
  const run = page.getByRole('button', { name: 'Run research' })

  await run.click()
  await expect(page.getByRole('alert')).toHaveText('Enter a research topic to continue.')
  await expect(input).toBeFocused()
  await input.fill('x'.repeat(501))
  await run.click()
  await expect(page.getByRole('alert')).toHaveText('Use 500 characters or fewer.')
  await page.getByRole('button', { name: topic }).click()
  await expect(input).toHaveValue(topic)
  await expect(page.getByRole('alert')).toHaveCount(0)
  expect(submission.topics).toEqual([])
})

test('polls queued and running stages, renders results safely, and downloads Markdown', async ({ page }) => {
  const submission = await mockSubmission(page)
  let next: ResearchRun['status'] = 'queued'
  let polls = 0
  await page.route('**/api/research/test-run', async (route) => {
    polls += 1
    await route.fulfill({ json: snapshot(next) })
  })
  await page.clock.install()
  await page.goto('/')
  await submit(page)
  await expect(page.getByRole('status')).toContainText('Waiting for a research worker')
  await expect(page.getByRole('button', { name: 'Run in progress' })).toBeDisabled()
  expect(submission.topics).toEqual([topic])

  next = 'running'
  await page.clock.runFor(2000)
  await expect(page.getByRole('status')).toContainText('Read in progress')
  await expect(page.getByRole('listitem')).toHaveText([
    /Search.*Completed/, /Read.*Running/, /Write.*Pending/, /Review.*Pending/,
  ])

  next = 'completed'
  await page.clock.runFor(2000)
  await expect(page.getByRole('status')).toHaveText('Research complete.')
  await expect(page.getByRole('heading', { name: 'Storage report' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Source' })).toHaveAttribute('href', 'https://example.com/storage')
  await expect(page.locator('img')).toHaveCount(0)
  await expect(page.getByText('Score: 8/10')).toBeVisible()

  await page.getByText('Search results', { exact: true }).click()
  await expect(page.getByText('<b>Search output</b>', { exact: true })).toBeVisible()
  await page.getByText('Source evidence', { exact: true }).click()
  await expect(page.getByText('Extracted output')).toBeVisible()
  const downloaded = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download Markdown' }).click()
  const download = await downloaded
  expect(download.suggestedFilename()).toBe('deep-brief-report.md')
  expect(await readFile(await download.path(), 'utf8')).toBe(report)

  await page.clock.runFor(4500)
  expect(polls).toBe(3)
  await page.getByRole('button', { name: 'New research' }).click()
  await expect(page.getByRole('textbox', { name: 'Research topic' })).toBeEmpty()
  await expect(page.getByRole('heading', { name: 'Storage report' })).toHaveCount(0)
})

test('keeps partial results when a stage fails and can start a new run', async ({ page }) => {
  const submission = await mockSubmission(page)
  let polls = 0
  await page.route('**/api/research/test-run', async (route) => {
    polls += 1
    await route.fulfill({ json: snapshot(polls === 1 ? 'failed' : 'completed') })
  })
  await page.clock.install()
  await page.goto('/')
  await submit(page)
  await expect(page.getByRole('alert')).toContainText('Read stage failed.')
  await page.getByText('Search results', { exact: true }).click()
  await expect(page.getByText('<b>Search output</b>', { exact: true })).toBeVisible()
  await expect(page.getByRole('button', { name: 'Download Markdown' })).toHaveCount(0)
  await page.clock.runFor(4500)
  expect(polls).toBe(1)
  await page.getByRole('button', { name: 'Run research' }).click()
  await expect(page.getByRole('status')).toHaveText('Research complete.')
  expect(submission.topics).toEqual([topic, topic])
})

test('retries a failed status request without submitting the topic again', async ({ page }) => {
  const submission = await mockSubmission(page)
  let polls = 0
  await page.route('**/api/research/test-run', async (route) => {
    if (++polls === 1) await route.abort()
    else await route.fulfill({ json: snapshot('completed') })
  })
  await page.goto('/')
  await submit(page)
  await expect(page.getByRole('alert')).toContainText('Could not check progress.')
  await page.getByRole('button', { name: 'Retry connection' }).click()
  await expect(page.getByRole('status')).toHaveText('Research complete.')
  expect(submission.topics).toEqual([topic])
})

test('lets the user retry a submission the API could not accept', async ({ page }) => {
  let submissions = 0
  await page.route('**/api/research', async (route) => {
    if (++submissions === 1) await route.fulfill({ status: 503 })
    else await route.fulfill({ status: 202, json: { id: 'test-run' } })
  })
  await page.route('**/api/research/test-run', (route) => route.fulfill({ json: snapshot('completed') }))
  await page.goto('/')
  await submit(page)
  await expect(page.getByRole('alert')).toContainText('Could not start research.')
  await expect(page.getByRole('textbox', { name: 'Research topic' })).toHaveValue(topic)
  await page.getByRole('button', { name: 'Run research' }).click()
  await expect(page.getByRole('status')).toHaveText('Research complete.')
  expect(submissions).toBe(2)
})

test('cancels the next poll when the app unmounts', async ({ page }) => {
  await mockSubmission(page)
  let polls = 0
  await page.route('**/api/research/test-run', async (route) => {
    polls += 1
    await route.fulfill({ json: snapshot('running') })
  })
  await page.clock.install()
  await page.goto('/tests/fixtures/unmount.html')
  await submit(page)
  await expect(page.getByRole('status')).toContainText('Read in progress')
  await page.getByRole('button', { name: 'Unmount research app' }).click()
  await expect(page.getByRole('heading', { name: 'Research a topic' })).toHaveCount(0)
  await page.clock.runFor(4500)
  expect(polls).toBe(1)
})

test('lays out the form and pipeline at desktop and phone widths', async ({ page }) => {
  await page.setViewportSize({ width: 1280, height: 900 })
  await page.goto('/')
  const form = page.getByRole('region', { name: 'Start research' })
  const pipeline = page.getByRole('complementary', { name: 'Research pipeline' })
  const desktopForm = (await form.boundingBox())!
  const desktopPipeline = (await pipeline.boundingBox())!
  expect(desktopPipeline.x).toBeGreaterThan(desktopForm.x + desktopForm.width)

  await page.setViewportSize({ width: 375, height: 800 })
  const mobileForm = (await form.boundingBox())!
  const mobilePipeline = (await pipeline.boundingBox())!
  expect(mobilePipeline.y).toBeGreaterThan(mobileForm.y + mobileForm.height)
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBe(375)
})
