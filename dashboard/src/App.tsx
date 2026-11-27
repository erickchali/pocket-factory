// The control room. Every request goes to the factory server (factory/server.py),
// never to Claude or OpenAI directly: anything in a web page can be read by whoever opens it.
import { useEffect, useState, type FormEvent } from 'react'

type Change = {
  name: string
  intent: string
  status: string
  cost_usd: number
  worktree: boolean
  busy: boolean
}

type Row = {
  ts: string
  stage: string
  status?: string
  result?: string
  note?: string
  cost_usd?: number | null
  model?: string
  tokens_in?: number
  tokens_out?: number
  reasons?: { issue: string; file: string; line: number; fix_hint: string }[]
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...init?.headers },
  })
  const body = await res.json().catch(() => null)
  if (!res.ok) throw new Error(body?.detail ? JSON.stringify(body.detail) : `${path}: ${res.status}`)
  return body as T
}

const usd = (n: number | null | undefined) => `$${(n ?? 0).toFixed(n && n < 0.1 ? 4 : 2)}`

export function App() {
  const [changes, setChanges] = useState<Change[]>([])
  const [selected, setSelected] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    const load = () => api<Change[]>('/api/changes').then(setChanges, (e: Error) => setError(e.message))
    load()
    const timer = setInterval(load, 3000)
    return () => clearInterval(timer)
  }, [])

  const current = changes.find((c) => c.name === selected)
  const total = changes.reduce((sum, c) => sum + c.cost_usd, 0)

  return (
    <div className="layout">
      <aside>
        <h1>Pocket Factory</h1>
        <NewChange onOpened={setSelected} onError={setError} />
        <ul className="changes">
          {changes.map((c) => (
            <li key={c.name}>
              <button
                className={c.name === selected ? 'change on' : 'change'}
                onClick={() => setSelected(c.name)}
              >
                <span className="name">{c.name}</span>
                <span className={`status s-${c.status}`}>{c.busy ? 'running…' : c.status}</span>
                <span className="cost">{usd(c.cost_usd)}</span>
              </button>
            </li>
          ))}
        </ul>
        <p className="total">
          Spent so far: <b>{usd(total)}</b>
        </p>
      </aside>
      <main>
        {error && (
          <div role="alert" className="error" onClick={() => setError(null)}>
            {error} <small>(click to dismiss)</small>
          </div>
        )}
        {current ? (
          <ChangeView key={current.name} change={current} onError={setError} />
        ) : (
          <p className="empty">Pick a change on the left, or open a new one.</p>
        )}
      </main>
    </div>
  )
}

function NewChange({ onOpened, onError }: { onOpened: (name: string) => void; onError: (e: string) => void }) {
  const [name, setName] = useState('')
  const [intent, setIntent] = useState('')

  async function submit(e: FormEvent) {
    e.preventDefault()
    try {
      await api('/api/changes', { method: 'POST', body: JSON.stringify({ name, intent }) })
      onOpened(name)
      setName('')
      setIntent('')
    } catch (err) {
      onError((err as Error).message)
    }
  }

  return (
    <form className="new" onSubmit={submit}>
      <label>
        Name <input value={name} onChange={(e) => setName(e.target.value)} placeholder="add-due-dates" />
      </label>
      <label>
        What should change?
        <textarea
          value={intent}
          onChange={(e) => setIntent(e.target.value)}
          placeholder="Tasks get an optional due date; overdue ones show in red"
        />
      </label>
      <button type="submit" disabled={!name || !intent}>
        Open change
      </button>
    </form>
  )
}

function ChangeView({ change, onError }: { change: Change; onError: (e: string) => void }) {
  const [live, setLive] = useState<Row[]>([])
  const [rows, setRows] = useState<Row[]>([])

  // Live steps, as they happen (Server-Sent Events: the browser's built-in EventSource).
  useEffect(() => {
    const source = new EventSource(`/api/changes/${change.name}/events`)
    source.onmessage = (e) => setLive((ls) => [...ls, JSON.parse(e.data) as Row])
    return () => source.close()
  }, [change.name])

  // The ledger: every run and its cost, kept on disk.
  useEffect(() => {
    api<Row[]>(`/api/changes/${change.name}/ledger`).then(setRows, (e: Error) => onError(e.message))
  }, [change.name, change.status, live.length, onError])

  const post = (action: 'run' | 'approve') =>
    api(`/api/changes/${change.name}/${action}`, { method: 'POST' }).catch((e: Error) => onError(e.message))

  const s = change.status
  const idle = !change.busy
  const priced = rows.filter((r) => r.cost_usd != null)

  return (
    <section>
      <h2>{change.name}</h2>
      <p className="intent">{change.intent || '(no intent recorded)'}</p>

      <div className="actions">
        {idle && change.worktree && ['open', 'failed', 'awaiting-approval'].includes(s) && (
          <button onClick={() => post('run')}>{s === 'open' ? 'Plan it' : 'Plan again'}</button>
        )}
        {idle && ['awaiting-approval', 'failed'].includes(s) && (
          <button className="primary" onClick={() => post('approve')}>
            {s === 'failed' ? 'Build again' : 'Approve plan and build'}
          </button>
        )}
        {!change.worktree && <p>Opened with factory/new.sh: drive this one with factory/run.sh.</p>}
        {s === 'awaiting-approval' && (
          <p className="gate">
            Your gate: read <code>.worktrees/{change.name}/openspec/changes/{change.name}/</code> before
            approving.
          </p>
        )}
      </div>

      <h3>Live</h3>
      <ol className="live">
        {live.length === 0 && <li className="muted">Nothing yet in this session. Steps appear here as they run.</li>}
        {live.map((e, i) => (
          <li key={i}>
            <time>{e.ts.slice(11, 19)}</time> <b>{e.stage}</b> {e.status ?? e.result ?? ''} {e.note ?? ''}
          </li>
        ))}
      </ol>

      <h3>Receipts</h3>
      <table>
        <thead>
          <tr>
            <th>When</th>
            <th>Stage</th>
            <th>Result</th>
            <th>Model</th>
            <th className="num">Tokens in / out</th>
            <th className="num">Cost</th>
          </tr>
        </thead>
        <tbody>
          {priced.map((r, i) => (
            <tr key={i}>
              <td>{r.ts.replace('T', ' ').slice(0, 16)}</td>
              <td>{r.stage}</td>
              <td>
                {r.result}
                {r.reasons?.map((why, j) => (
                  <div key={j} className="why">
                    {why.file && `${why.file}:${why.line} `}
                    {why.issue}
                  </div>
                ))}
              </td>
              <td>{r.model ?? ''}</td>
              <td className="num">{r.tokens_in != null ? `${r.tokens_in} / ${r.tokens_out}` : ''}</td>
              <td className="num">{usd(r.cost_usd)}</td>
            </tr>
          ))}
        </tbody>
        <tfoot>
          <tr>
            <td colSpan={5}>This change</td>
            <td className="num">{usd(change.cost_usd)}</td>
          </tr>
        </tfoot>
      </table>
    </section>
  )
}
