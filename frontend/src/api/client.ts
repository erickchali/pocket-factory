// The only file that calls the tasks API. Its types come from src/api/schema.ts,
// which `npm run gen:api` generates from the backend. Never edit schema.ts by hand.
import type { components } from './schema'

export type Task = components['schemas']['TaskRead']

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  if (!res.ok) throw new Error(`${init?.method ?? 'GET'} ${path} failed: ${res.status}`)
  return (await res.json()) as T
}

export const listTasks = () => call<Task[]>('/tasks')

export const createTask = (title: string) =>
  call<Task>('/tasks', { method: 'POST', body: JSON.stringify({ title }) })

export const setDone = (id: number, done: boolean) =>
  call<Task>(`/tasks/${id}`, { method: 'PATCH', body: JSON.stringify({ done }) })
