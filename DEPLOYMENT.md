# Deployment Information

## Public URL
https://your-agent.railway.app

## Platform
Railway / Render

## Test Commands

### 1. Health Check (`/health` -> 200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://your-agent.railway.app/health"
```

### 2. Readiness Check (`/ready` -> 200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://your-agent.railway.app/ready"
```

### 3. API Test without Key (`/ask` -> 401)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://your-agent.railway.app/ask" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

### 4. API Test with Key (`/ask` -> 200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://your-agent.railway.app/ask" \
  -H 'Content-Type: application/json' \
  -H "X-API-Key: $AGENT_API_KEY" \
  -d '{"question":"Hello"}'
```

## Environment Variables Set
- `PORT`
- `REDIS_URL`
- `AGENT_API_KEY`
- `LOG_LEVEL`

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
