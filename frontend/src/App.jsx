import { useEffect, useMemo, useState } from 'react'
import { getCandidates, getOverview, runBattle, runFailover } from './api'

const TABS = {
  FAILOVER: 'failover',
  BATTLE: 'battle'
}

export default function App() {
  const [activeTab, setActiveTab] = useState(TABS.FAILOVER)
  const [prompt, setPrompt] = useState('')
  const [overview, setOverview] = useState(null)
  const [complexity, setComplexity] = useState('simple')
  const [candidates, setCandidates] = useState([])
  const [failoverResult, setFailoverResult] = useState(null)
  const [battleResult, setBattleResult] = useState(null)
  const [loadingCandidates, setLoadingCandidates] = useState(false)
  const [running, setRunning] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    loadOverview()
  }, [])

  async function loadOverview() {
    try {
      const data = await getOverview()
      setOverview(data)
    } catch (err) {
      setError(err.message)
    }
  }

  async function analyzePrompt() {
    if (!prompt.trim()) return
    setError('')
    setLoadingCandidates(true)
    try {
      const data = await getCandidates(prompt)
      setComplexity(data.complexity)
      setCandidates(data.candidates || [])
    } catch (err) {
      setError(err.message)
    } finally {
      setLoadingCandidates(false)
    }
  }

  async function handleFailover() {
    if (!prompt.trim()) return
    setError('')
    setRunning(true)
    setFailoverResult(null)
    try {
      const data = await runFailover(prompt)
      setFailoverResult(data)
      setComplexity(data.complexity)
      setCandidates(data.candidates || [])
      setOverview((prev) => ({ ...prev, user_credits: data.user_credits }))
    } catch (err) {
      setError(err.message)
    } finally {
      setRunning(false)
    }
  }

  async function handleBattle() {
    if (!prompt.trim()) return
    setError('')
    setRunning(true)
    setBattleResult(null)
    try {
      const data = await runBattle(prompt)
      setBattleResult(data)
      setComplexity(data.complexity)
      setCandidates(data.candidates || [])
      setOverview((prev) => ({ ...prev, user_credits: data.user_credits }))
    } catch (err) {
      setError(err.message)
    } finally {
      setRunning(false)
    }
  }

  const costCards = useMemo(() => {
    if (!overview?.cost_distribution) return []
    return Object.entries(overview.cost_distribution)
  }, [overview])

  return (
    <div className="page">
      <header className="hero">
        <div>
          <h1>🛡️ AI Sentinel</h1>
          <p>Autonomous routing and observability dashboard</p>
        </div>
        <div className="credits">⚡ Credits: {overview?.user_credits ?? '...'}</div>
      </header>

      <section className="panel">
        <h2>Model Cost Distribution</h2>
        <div className="grid-cards">
          {costCards.map(([label, value]) => (
            <div className="card" key={label}>
              <div className="muted">{label}</div>
              <div className="value">{value}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="panel">
        <h2>Prompt</h2>
        <textarea
          placeholder="Type your prompt..."
          value={prompt}
          onChange={(e) => setPrompt(e.target.value)}
          rows={5}
        />
        <div className="actions">
          <button onClick={analyzePrompt} disabled={loadingCandidates || !prompt.trim()}>
            {loadingCandidates ? 'Analyzing...' : 'Analyze Prompt'}
          </button>
          <span className="badge">Complexity: {complexity}</span>
        </div>
      </section>

      <section className="panel">
        <div className="tabs">
          <button
            className={activeTab === TABS.FAILOVER ? 'tab active' : 'tab'}
            onClick={() => setActiveTab(TABS.FAILOVER)}
          >
            🚀 Standard Routing
          </button>
          <button
            className={activeTab === TABS.BATTLE ? 'tab active' : 'tab'}
            onClick={() => setActiveTab(TABS.BATTLE)}
          >
            ⚔️ Parallel Battle Mode
          </button>
        </div>

        {activeTab === TABS.FAILOVER && (
          <div>
            <div className="actions">
              <button onClick={handleFailover} disabled={running || !prompt.trim()}>
                {running ? 'Running Failover...' : 'Execute with Failover'}
              </button>
            </div>

            {failoverResult?.attempts?.length > 0 && (
              <div className="attempts">
                {failoverResult.attempts.map((a, i) => (
                  <div className="attempt" key={`${a.model}-${i}`}>
                    <strong>{a.model}</strong>
                    <span>{a.status}</span>
                  </div>
                ))}
              </div>
            )}

            {failoverResult?.result && (
              <div className="result">
                <h3>Active Model Output</h3>
                <div className="metrics">
                  <span>Latency: {failoverResult.result.lat}</span>
                  <span>TPS: {failoverResult.result.tps}</span>
                  <span>Tokens: {failoverResult.result.tokens}</span>
                  <span>Cost: {failoverResult.result.cost}</span>
                  <span>Quality: {failoverResult.result.quality}</span>
                </div>
                <pre>{failoverResult.result.text}</pre>
              </div>
            )}
          </div>
        )}

        {activeTab === TABS.BATTLE && (
          <div>
            <div className="actions">
              <button onClick={handleBattle} disabled={running || !prompt.trim()}>
                {running ? 'Running Battle...' : 'Start Battle'}
              </button>
            </div>

            {battleResult?.leaderboard?.length > 0 && (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Model</th>
                      <th>Status</th>
                      <th>Latency</th>
                      <th>TPS</th>
                      <th>Cost</th>
                    </tr>
                  </thead>
                  <tbody>
                    {battleResult.leaderboard.map((row, i) => (
                      <tr key={`${row.Model}-${i}`}>
                        <td>{row.Model}</td>
                        <td>{row.Status}</td>
                        <td>{row.Latency}</td>
                        <td>{row.TPS}</td>
                        <td>{row.Cost}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        )}
      </section>

      <section className="panel">
        <h2>Decision Matrix</h2>
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Model ID</th>
                <th>Score</th>
                <th>Context</th>
                <th>Input $/1M</th>
                <th>Output $/1M</th>
              </tr>
            </thead>
            <tbody>
              {candidates.map((row) => (
                <tr key={row['Model ID']}>
                  <td>{row['Model ID']}</td>
                  <td>{Number(row.Score).toFixed(2)}</td>
                  <td>{row.Context}</td>
                  <td>{row['Input $/1M']}</td>
                  <td>{row['Output $/1M']}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {error && <div className="error">{error}</div>}
    </div>
  )
}
