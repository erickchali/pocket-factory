import { useEffect, useState, type FormEvent } from 'react'
import { createTask, listTasks, setDone, type Task } from './api/client'

export function App() {
  const [tasks, setTasks] = useState<Task[]>([])
  const [title, setTitle] = useState('')
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    listTasks().then(setTasks, (e: Error) => setError(e.message))
  }, [])

  async function add(e: FormEvent) {
    e.preventDefault()
    if (!title.trim()) return
    try {
      const task = await createTask(title.trim())
      setTasks((ts) => [...ts, task])
      setTitle('')
    } catch (err) {
      setError((err as Error).message)
    }
  }

  async function toggle(task: Task) {
    try {
      const updated = await setDone(task.id, !task.done)
      setTasks((ts) => ts.map((t) => (t.id === updated.id ? updated : t)))
    } catch (err) {
      setError((err as Error).message)
    }
  }

  return (
    <main style={{ fontFamily: 'system-ui', maxWidth: 480, margin: '40px auto' }}>
      <h1>Tasks</h1>
      {error && <p role="alert">{error}</p>}
      <form onSubmit={add}>
        <label>
          New task <input value={title} onChange={(e) => setTitle(e.target.value)} />
        </label>{' '}
        <button type="submit">Add</button>
      </form>
      <ul>
        {tasks.map((t) => (
          <li key={t.id}>
            <label>
              <input type="checkbox" checked={t.done} onChange={() => toggle(t)} /> {t.title}
            </label>
          </li>
        ))}
      </ul>
    </main>
  )
}
