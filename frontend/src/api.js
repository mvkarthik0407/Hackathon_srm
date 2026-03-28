export async function getOverview() {
  const response = await fetch('/api/overview')
  if (!response.ok) throw new Error('Failed to load overview')
  return response.json()
}

export async function getCandidates(prompt) {
  const response = await fetch('/api/candidates', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt })
  })
  if (!response.ok) throw new Error('Failed to load candidates')
  return response.json()
}

export async function runFailover(prompt) {
  const response = await fetch('/api/failover', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt })
  })
  if (!response.ok) throw new Error('Failover request failed')
  return response.json()
}

export async function runBattle(prompt) {
  const response = await fetch('/api/battle', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ prompt })
  })
  if (!response.ok) throw new Error('Battle request failed')
  return response.json()
}
