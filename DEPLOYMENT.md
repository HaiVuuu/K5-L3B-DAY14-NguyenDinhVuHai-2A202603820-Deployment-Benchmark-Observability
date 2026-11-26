# Deployment Information

## Public URL
https://k5-l3b-day14-nguyendinhvuhai-2a202603820.onrender.com

## Platform
Render

## Test Commands

### 1. Health Check (`/health` -> 200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://k5-l3b-day14-nguyendinhvuhai-2a202603820.onrender.com/health"
```

### 2. Readiness Check (`/ready` -> 200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' "https://k5-l3b-day14-nguyendinhvuhai-2a202603820.onrender.com/ready"
```

### 3. API Test without Key (`/ask` -> 401)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://k5-l3b-day14-nguyendinhvuhai-2a202603820.onrender.com/ask" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

### 4. API Test with Key (`/ask` -> 200)
```bash
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "https://k5-l3b-day14-nguyendinhvuhai-2a202603820.onrender.com/ask" \
  -H "X-API-Key: $AGENT_API_KEY" \
  -H 'Content-Type: application/json' \
  -d '{"question":"Hello"}'
```

## Environment Variables Set
- `ENVIRONMENT`
- `REDIS_URL`
- `AGENT_API_KEY`
- `RATE_LIMIT_PER_MINUTE`

## Screenshots
- [Deployment dashboard](screenshots/dashboard.png)
- [Service running](screenshots/running.png)
- [Test results](screenshots/test.png)
