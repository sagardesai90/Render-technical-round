# Render Technical Round

Vite + React + TypeScript frontend with FastAPI backend, plus Cache Update Protocol (cache service + proxy client).

## Setup

### Backend

```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

API runs at http://localhost:8000. Docs at http://localhost:8000/docs.

### Frontend

```bash
cd frontend
npm install
npm run dev
```

Frontend runs at http://localhost:5173.

## Cache Update Protocol

The cache service receives events from a mock datastore and fans them out to proxy clients via version-based polling. Requires Python 3.10+ (3.7 is incompatible with current FastAPI deps).

### Cache Service (port 8080)

```bash
cd cache-service
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8080
```

- `POST /event` — Receives events from mock datastore
- `GET /updates?since=<version>` — Returns events since version (0 = full snapshot)

### Proxy Client (port 8081)

Requires Python 3.10+ (Python 3.7 is incompatible with current FastAPI/httpx deps).

```bash
cd proxy-client
# Use Python 3.10+ - recreate venv if you have Python 3.7: rm -rf venv && python3.10 -m venv venv
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8081
```

Or use the backend's venv if it has Python 3.10: `../backend/venv/bin/uvicorn main:app --reload --port 8081`

- `GET /lookup/{service_id}` — Returns service info from in-memory cache

Env vars: `CACHE_SERVICE_URL` (default http://localhost:8080), `POLL_INTERVAL` (default 3 seconds).

### Mock Datastore

From the project root:

```bash
cd cache-update-protocol-interview-template-master
./datastore.sh http://localhost:8080/event
```

Sends initial 500 records quickly, then one event per second.

### Run Order

1. Start **Cache Service** (8080)
2. Start **Proxy Client** (8081)
3. Run **Mock Datastore** script
4. Start **Frontend** (5173) — use the Service Lookup UI to test

### Example Lookup

```bash
curl http://localhost:8081/lookup/fab549ed-6e6b-41cb-a6f4-c0f68af44baa
```

### Testing Cache Service

```bash
# Health check
curl -s http://localhost:8080/health

# Valid event
curl -s -X POST http://localhost:8080/event -H "Content-Type: application/json" -d '{"action":"added","service-id":"test-123","region":"oregon","status":"active","url":"example.onrender.com"}'

# Invalid: missing service-id (expect 400)
curl -s -i -X POST http://localhost:8080/event -H "Content-Type: application/json" -d '{"action":"added"}'

# Invalid: missing action (expect 400)
curl -s -i -X POST http://localhost:8080/event -H "Content-Type: application/json" -d '{"service-id":"test-123"}'

# Invalid: bad action (expect 400)
curl -s -i -X POST http://localhost:8080/event -H "Content-Type: application/json" -d '{"action":"deleted","service-id":"test-123"}'
```

Use `-i` to see response headers (including status code). Restart the cache service after code changes.

## Development

1. Start the **backend** first (port 8000).
2. Start the **frontend** (port 5173).
3. The frontend proxies `/api/*` to the backend and `/lookup/*` to the proxy client.
