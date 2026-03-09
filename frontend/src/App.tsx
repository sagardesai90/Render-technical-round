import { useState, useEffect } from 'react'
import reactLogo from './assets/react.svg'
import viteLogo from '/vite.svg'
import './App.css'

interface ServiceInfo {
  'service-id': string
  region: string
  status: string
  url: string
}

function App() {
  const [count, setCount] = useState(0)
  const [apiStatus, setApiStatus] = useState<string | null>(null)
  const [serviceId, setServiceId] = useState('')
  const [lookupResult, setLookupResult] = useState<ServiceInfo | null>(null)
  const [lookupError, setLookupError] = useState<string | null>(null)
  const [proxyClientStatus, setProxyClientStatus] = useState<string | null>(null)

  useEffect(() => {
    fetch('/api/health')
      .then((res) => res.json())
      .then((data) => setApiStatus(data.status))
      .catch(() => setApiStatus('error'))
  }, [])

  useEffect(() => {
    fetch('/proxy-health')
      .then((res) => (res.ok ? setProxyClientStatus('ok') : setProxyClientStatus('error')))
      .catch(() => setProxyClientStatus('error'))
  }, [])

  const handleLookup = async () => {
    if (!serviceId.trim()) return
    setLookupResult(null)
    setLookupError(null)
    try {
      const res = await fetch(`/lookup/${encodeURIComponent(serviceId.trim())}`)
      if (!res.ok) {
        if (res.status === 404) {
          setLookupError('Service not found')
        } else {
          setLookupError(`Error: ${res.status}`)
        }
        return
      }
      const data = await res.json()
      setLookupResult(data)
    } catch (err) {
      setLookupError(err instanceof Error ? err.message : 'Lookup failed')
    }
  }

  return (
    <>
      <div>
        <a href="https://vite.dev" target="_blank">
          <img src={viteLogo} className="logo" alt="Vite logo" />
        </a>
        <a href="https://react.dev" target="_blank">
          <img src={reactLogo} className="logo react" alt="React logo" />
        </a>
      </div>
      <h1>Render Cache Update Protocol</h1>
      <div className="status-row">
        {apiStatus && (
          <span className="api-status">API: <strong>{apiStatus}</strong></span>
        )}
        {proxyClientStatus && (
          <span className={proxyClientStatus === 'ok' ? 'api-status' : 'status-error'}>
            Proxy Client: <strong>{proxyClientStatus}</strong>
          </span>
        )}
      </div>

      <section className="card lookup-section">
        <h2>Service Lookup</h2>
        <p className="lookup-hint">Enter a service ID to look up from the proxy client cache.</p>
        <div className="lookup-form">
          <input
            type="text"
            placeholder="e.g. fab549ed-6e6b-41cb-a6f4-c0f68af44baa"
            value={serviceId}
            onChange={(e) => setServiceId(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && handleLookup()}
          />
          <button onClick={handleLookup}>Lookup</button>
        </div>
        {lookupResult && (
          <div className="lookup-result success">
            <pre>{JSON.stringify(lookupResult, null, 2)}</pre>
          </div>
        )}
        {lookupError && (
          <div className="lookup-result error">
            {lookupError}
            {lookupError === 'Service not found' && (
              <p className="lookup-hint" style={{ marginTop: '0.5rem', marginBottom: 0 }}>
                Ensure Cache Service (8080), Proxy Client (8081), and Mock Datastore are running in that order.
              </p>
            )}
          </div>
        )}
      </section>

      <div className="card">
        <button onClick={() => setCount((count) => count + 1)}>
          count is {count}
        </button>
        <p>
          Edit <code>src/App.tsx</code> and save to test HMR
        </p>
      </div>
      <p className="read-the-docs">
        Click on the Vite and React logos to learn more
      </p>
    </>
  )
}

export default App
