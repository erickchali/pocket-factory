import { cleanup, render, screen } from '@testing-library/react'
import { afterEach, expect, test, vi } from 'vitest'
import { App } from './App'

afterEach(() => {
  cleanup()
  vi.unstubAllGlobals()
})

function stubApi(tasks: unknown) {
  vi.stubGlobal('fetch', vi.fn(async () => new Response(JSON.stringify(tasks), { status: 200 })))
}

test('shows the tasks the API returns', async () => {
  stubApi([
    { id: 1, title: 'Buy milk', done: false },
    { id: 2, title: 'Call mum', done: true },
  ])

  render(<App />)

  expect(await screen.findByLabelText('Buy milk')).not.toBeNull()
  expect((screen.getByLabelText('Call mum') as HTMLInputElement).checked).toBe(true)
})

test('shows an error when the API is down', async () => {
  vi.stubGlobal('fetch', vi.fn(async () => new Response('', { status: 500 })))

  render(<App />)

  expect((await screen.findByRole('alert')).textContent).toContain('500')
})
