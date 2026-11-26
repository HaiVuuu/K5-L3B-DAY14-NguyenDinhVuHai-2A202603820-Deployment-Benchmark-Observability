# Day 14 Lab - Mission Answers

## Part 1: Localhost vs Production

### Exercise 1.1: Anti-patterns found in `01-localhost-vs-production/develop/app.py`
1. **Hardcode secrets trong source code** (dòng 17–18: `OPENAI_API_KEY = "sk-hardcoded-fake-key-never-do-this"`, `DATABASE_URL = "postgresql://admin:password123@localhost:5432/mydb"`) → nếu push lên GitHub sẽ lộ secret ngay lập tức (`production/app.py` dùng `config.settings` đọc từ biến môi trường).
2. **Không có config management linh hoạt** (dòng 21–22: `DEBUG = True`, `MAX_TOKENS = 500` viết cứng trong code, không tách theo môi trường dev/staging/prod).
3. **Dùng `print()` và log lộ cả API key** (dòng 33–34, 38: `print(f"[DEBUG] Using key: {OPENAI_API_KEY}")`) → lộ thông tin nhạy cảm vào stdout và không có format JSON để hệ thống log phân tích (`production/app.py` dùng `logging` JSON và không log secret).
4. **Không có health check endpoint** (`/health`) → nếu agent treo hoặc crash, nền tảng cloud/load balancer không biết để tự khởi động lại (`production/app.py` có `@app.get("/health")` ở dòng 135).
5. **Hardcode `host="localhost"`, `port=8000`, `reload=True`** (dòng 51–53) → `localhost` không nhận request từ ngoài container (`production` bind `0.0.0.0`), `port=8000` không nhận `PORT` động từ nền tảng cloud, và `reload=True` không an toàn/lãng phí tài nguyên ở production.
6. **Không có graceful shutdown** → tắt app đột ngột có thể cắt ngang request đang xử lý (`production/app.py` dùng `@asynccontextmanager` `lifespan` ở dòng 40–67).

### Exercise 1.2: Chạy thử bản develop
```powershell
PS D:\VinUni\Lab\DAY14\K5-L3B-DAY14-NguyenDinhVuHai-2A202603820-Deployment-Benchmark-Observability\01-localhost-vs-production\develop> curl.exe -X POST "http://localhost:8000/ask?question=Hello"
{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

### Exercise 1.3: Comparison table (`develop/app.py` vs `production/app.py`)
| Feature | Basic (Develop) | Advanced (Production) | Tại sao quan trọng? |
|---------|-----------------|-----------------------|---------------------|
| Config | Hardcode (`OPENAI_API_KEY`, `port=8000`, `DEBUG=True`) | Env vars qua `config.settings` | Dễ thay đổi cấu hình giữa dev/staging/prod mà không sửa code, tránh lộ secret lên Git. |
| Health check | Không có | Có `/health` (trả `status`, `uptime_seconds`, `version`) | Giúp cloud/load balancer biết service còn sống hay đã lỗi để tự restart hoặc định tuyến lại traffic. |
| Logging | `print()` (kèm lộ `OPENAI_API_KEY`) | Structured JSON logging qua `logging` | Log có cấu trúc dễ tìm kiếm, lọc và tổng hợp trên các hệ thống giám sát (Loki, Datadog...), không làm lộ secret. |
| Shutdown | Đột ngột (`Ctrl+C` tắt ngang) | Graceful shutdown qua `lifespan` | Đảm bảo đóng kết nối an toàn và hoàn thành các request đang xử lý trước khi container dừng hẳn. |

---

## Part 2: Docker

### Exercise 2.1: Dockerfile questions (`02-docker/develop/Dockerfile`)
1. **Base image là gì?** `python:3.11` (bản Python đầy đủ ~1 GB, đi kèm OS và nhiều công cụ build).
2. **Working directory là gì?** `/app` (`WORKDIR /app`).
3. **Tại sao `COPY requirements.txt` trước `COPY . .`?** Để tận dụng Docker layer cache: khi chỉ sửa code (`app.py`) mà không đổi `requirements.txt`, Docker sẽ dùng lại layer `pip install` đã cache thay vì cài lại toàn bộ thư viện từ đầu.
4. **`CMD` vs `ENTRYPOINT` khác nhau thế nào?** `CMD` định nghĩa lệnh mặc định và có thể bị ghi đè dễ dàng khi truyền tham số lúc `docker run`; `ENTRYPOINT` cố định file/lệnh thực thi chính của container (tham số truyền thêm sẽ nối vào sau `ENTRYPOINT`).

### Exercise 2.2: Build và run container bản develop
```powershell
> curl.exe -X POST "http://localhost:8000/ask?question=Hello"
{"answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```

### Exercise 2.3: Image size comparison (đo bằng `docker images`)
- **Develop (`my-agent:develop`):** `1.67 GB` (~1670 MB disk usage; content size `426 MB`)
- **Production (`my-agent:advanced`):** `240 MB` (disk usage; content size `57.4 MB`)
- **Chênh lệch:** Giảm **~85.6%** (tính theo disk usage: `(1670 - 240) / 1670`; hoặc **~86.5%** theo content size).
- **Giải thích multi-stage build giảm dung lượng ở đâu:**
  - Dùng base image nhẹ `python:3.11-slim` thay vì `python:3.11` đầy đủ.
  - Tách 2 stage: **Stage 1 (`builder`)** cài `gcc`, `libpq-dev` và compile/install packages vào `/root/.local`; **Stage 2 (`runtime`)** chỉ copy thư mục `/root/.local` (site-packages đã cài) và source code sang, bỏ lại toàn bộ compiler (`gcc`), header files và cache build ở Stage 1.

### Exercise 2.4: Docker Compose stack & Nginx
- **Sơ đồ các service và kết nối:**
```text
Client ──(port 80)──▶ Nginx (reverse proxy / load balancer)
                          │
                          ▼ (port 8000, network: internal)
                        Agent (FastAPI)
                       ╱      ╲
                      ▼        ▼
      Redis (port 6379)        Qdrant (port 6333)
   (session & rate limit)       (vector database)
```
- **Kết quả test qua Nginx:**
```powershell
> curl.exe "http://localhost/health"
{"status":"ok","uptime_seconds":10.4,"version":"2.0.0","timestamp":"2026-11-26T08:26:00.120579"}
```

---

## Part 3: Cloud Deployment

### Exercise 3.1 / 3.2: Deploy agent Part 6 (`06-lab-complete/`)
- **Nền tảng chính đã chọn:** Render
- **Public URL:** `https://k5-l3b-day14-nguyendinhvuhai-2a202603820.onrender.com`
- **Screenshots:** xem trong `screenshots/` (`dashboard.png`, `running.png`, `test.png`) và [DEPLOYMENT.md](DEPLOYMENT.md)

### So sánh `railway.toml` với `render.yaml`
1. **Định dạng & phạm vi khai báo:** `railway.toml` dùng định dạng **TOML** chỉ cấu hình cho 1 service (build bằng `DOCKERFILE`, `healthcheckPath = "/health"`, `restartPolicyType`), còn biến môi trường và Redis thường tạo/gắn trên Dashboard hoặc CLI. `render.yaml` dùng định dạng **YAML** (Blueprint) cho phép khai báo trọn vẹn nhiều service cùng lúc (web service, Redis, env vars).
2. **Quản lý secret & biến môi trường:** `railway.toml` không khai báo `envVars` trực tiếp trong file; `render.yaml` hỗ trợ khai báo `envVars` ngay trong Blueprint với cơ chế an toàn như `generateValue: true` (tự sinh key) hoặc `sync: false` (nhập tay trên dashboard khi deploy, không lộ secret vào Git).
3. **Mục đích sử dụng:** `railway.toml` gọn nhẹ cho single-service deploy nhanh; `render.yaml` phù hợp Infrastructure-as-Code (IaC) để tái tạo toàn bộ hạ tầng từ Git.

### Exercise 3.3: Cloud Run CI/CD (`03-cloud-deployment/production-cloud-run/`)
Pipeline trong `cloudbuild.yaml` tự động chạy 4 bước tuần tự khi push code:
1. **`test`:** Dùng `python:3.11-slim` cài dependencies và chạy `pytest tests/` (fail sẽ dừng pipeline).
2. **`build`:** Build Docker image gắn tag `$COMMIT_SHA` và `latest` (tận dụng `--cache-from`).
3. **`push`:** Đẩy image lên Google Container Registry (`gcr.io/$PROJECT_ID/ai-agent`).
4. **`deploy`:** Dùng `gcloud run deploy` triển khai lên Cloud Run (`asia-southeast1`), cấu hình `min-instances=1`, `max-instances=10`, `512Mi` RAM, inject secret từ Secret Manager. File `service.yaml` định nghĩa cấu hình tương đương theo chuẩn Knative (concurrency 80, `livenessProbe` `/health`, `startupProbe` `/ready`).

---

## Part 4: API Security

### Exercise 4.1–4.3: Test results (`curl -i`, đã che token)
- **Thiếu / sai key (`401` — bản `develop`):**
```http
HTTP/1.1 401 Unauthorized
date: Thu, 26 Nov 2026 08:29:03 GMT
server: uvicorn
content-length: 67
content-type: application/json

{"detail":"Missing API key. Include header: X-API-Key: <your-key>"}
```
- **Hợp lệ (`200` — bản `develop` có `X-API-Key`):**
```http
HTTP/1.1 200 OK
date: Thu, 26 Nov 2026 08:29:18 GMT
server: uvicorn
content-length: 145
content-type: application/json

{"question":"Hello","answer":"Đây là câu trả lời từ AI agent (mock). Trong production, đây sẽ là response từ OpenAI/Anthropic."}
```
- **Vượt rate limit (`200` → `429` — bản `production` với JWT của `student`, giới hạn 10 req/phút):**
```http
# Request 1 (200 OK)
HTTP/1.1 200 OK
content-type: application/json
x-content-type-options: nosniff
x-frame-options: DENY

{"question":"Hello","answer":"Agent đang hoạt động tốt! (mock response) Hỏi thêm câu hỏi đi nhé.","usage":{"requests_remaining":9,"budget_remaining_usd":1.6e-05}}

# ... Request 10 (requests_remaining: 0) -> Request 11 & 12 (429 Too Many Requests):
HTTP/1.1 429 Too Many Requests
x-ratelimit-limit: 10
x-ratelimit-remaining: 0
x-ratelimit-reset: 1795681924
retry-after: 59
content-type: application/json

{"detail":{"error":"Rate limit exceeded","limit":10,"window_seconds":60,"retry_after_seconds":59}}
```

### Exercise 4.4: Cost guard implementation
- **Cách hoạt động (`04-api-gateway/production/app.py`):**
  1. Trước khi gọi LLM, endpoint `/ask` gọi `cost_guard.check_budget(username)` để kiểm tra xem user đã vượt ngân sách ngày/tháng chưa (nếu vượt sẽ chặn và trả mã lỗi `402 Payment Required` / từ chối gọi LLM).
  2. Sau khi LLM trả lời, tính số `input_tokens` và `output_tokens` rồi gọi `cost_guard.record_usage(username, input_tokens, output_tokens)` để cộng dồn chi phí USD.
- **Vì sao cần cả Rate Limit và Cost Guard:**
  - **Rate limit** bảo vệ **tốc độ/tài nguyên hệ thống** (chống spam/DDoS theo số request/phút, trả `429`).
  - **Cost guard** bảo vệ **ngân sách tiền API LLM** (vì một vài request có prompt/output rất dài vẫn có thể tiêu tốn nhiều tiền dù nằm dưới ngưỡng rate limit).

---

## Part 5: Scaling & Reliability

### Exercise 5.1–5.5: Implementation notes & test results
- **Sự khác nhau giữa `/health` (liveness) và `/ready` (readiness):**
  - **`/health` (Liveness probe):** Kiểm tra xem bản thân tiến trình app có còn sống/chạy bình thường không (chỉ cần process FastAPI còn phản hồi là trả `200`, kể cả khi Redis tạm mất). Nếu `/health` lỗi, platform mới cần restart container.
  - **`/ready` (Readiness probe):** Kiểm tra xem app đã sẵn sàng nhận traffic chưa (phải kết nối được tới các dependency như Redis, chưa ở trạng thái shutdown). Nếu Redis chết, `/ready` trả `503 Service Unavailable` để Load Balancer tạm ngừng gửi request tới instance này thay vì restart vô ích.
- **Vì sao state lưu trong RAM bị hỏng khi chạy nhiều instance:**
  - Khi scale lên 3 instance (`--scale agent=3`), Load Balancer (Nginx) phân phối request luân phiên tới các container khác nhau. Nếu session/history/rate-limit lưu trong RAM của từng container, Request 1 vào `agent-1` sẽ không thấy dữ liệu khi Request 2 rơi vào `agent-2` → mất ngữ cảnh hội thoại và sai lệch bộ đếm rate limit. Đưa state ra **Redis** dùng chung giúp mọi instance đều stateless và đọc/ghi cùng một nguồn dữ liệu.
- **Kết quả chạy `python test_stateless.py` với `--scale agent=3` và giải thích:**
  - 5 request trong cùng 1 session (`aa95ec44-0a59-4b9f-bb20-b6c003bd1e5a`) được Nginx điều phối qua cả 3 instance (`instance-d248c4`, `instance-79af63`, `instance-54ed6f`), nhưng khi đọc `/chat/{session_id}/history` vẫn giữ đủ **10 messages** (5 user + 5 assistant) nhờ Redis.
```text
Total requests: 5
Instances used: {'instance-d248c4', 'instance-54ed6f', 'instance-79af63'}
✅ All requests served despite different instances!
Total messages: 10
✅ Session history preserved across all instances via Redis!
```

---

## Part 6: Final Project (`06-lab-complete/`)

### Kết quả `python check_production_ready.py` (chạy trên Windows: 42/42 checks passed; chạy lại trên WSL2 Ubuntu để lấy đủ `PASS 12/12`)
```text
📋 Checklist Deliverable
   ✅ Dockerfile (multi-stage, < 500 MB) — 238 MB
   ✅ docker-compose.yml (agent + redis)
   ✅ .dockerignore
   ✅ Health check endpoint (GET /health)
   ✅ Readiness endpoint (GET /ready)
   ✅ API Key authentication
   ✅ Rate limiting
   ✅ Cost guard
   ✅ Config từ environment variables
   ✅ Structured logging
   ⚠️  Graceful shutdown (Docker stop ✅ 0.7s; chỉ thiếu SIGTERM local do chạy trên Windows)
   ✅ Public URL ready (Railway / Render config)
----------------------------------------------------------------
Result: 11/12 tiêu chí đạt · 42/42 checks passed
```

---

## AI log

> Ghi lại mỗi lần dùng AI cho code Part 6 hoặc câu trả lời: hỏi gì, nhận gì, bạn tự sửa và tự kiểm tra thế nào.

| Thời điểm / Mục | Đã hỏi AI gì | AI gợi ý gì | Tự sửa & kiểm tra thế nào |
|-----------------|--------------|-------------|---------------------------|
| CP1 (Part 1) | Hỏi cách chạy `curl` trên PowerShell và phân tích khác biệt `develop` vs `production` | Dùng `curl.exe` với query param `?question=Hello` cho bản `develop`, đối chiếu 5+ anti-pattern và bảng so sánh | Tự chạy `develop/app.py` và `production/app.py` trên máy, xác nhận `/ask` bản `develop` và `/health` bản `production` trả về 200 OK |
| CP2–CP3 (Part 2, 4) | Hỏi lệnh Docker/PowerShell cho Part 2 và test auth/rate-limit Part 4 | Hướng dẫn build từ gốc repo, dùng `curl.exe -i` lấy `401`/`200`/`429` | Tự build 2 image, đo size (`1.67GB` vs `240MB`), chạy Compose Nginx và vòng lặp 12 request thấy `429` |
| CP4–CP5 (Part 5, 6) | Hỏi ý nghĩa stateless scaling và hỗ trợ hoàn thiện các file `TODO` trong `06-lab-complete/` | Gợi ý code chuẩn 12 tiêu chí (`config`, `auth`, `rate_limiter`, `cost_guard`, `redis_client`, `main`, `Dockerfile`, `docker-compose.yml`, `railway.toml`/`render.yaml`) | Tự chạy `test_stateless.py` (3 instances) và `python check_production_ready.py` đạt 42/42 checks passed (image 238MB, Docker stop 0.7s) |
| CP6–CP8 (Part 3, 7) | Hỏi so sánh Railway/Render, sửa lỗi `cp1252` trên Windows, sửa lỗi `Dockerfile` thiếu `PYTHONUSERBASE` ở Part 7 production | Dùng `$env:PYTHONUTF8="1"`, thêm `ENV PYTHONUSERBASE=/home/agent/.local`, bổ sung 2 mục `KNOWLEDGE_BASE` (`hpa`, `jwt`) | Tự deploy Render (test `200/200/401/200`), tự chạy toàn bộ load test/eval/Locust (`scale_1`, `scale_3`), chụp đủ 7 ảnh và đối chiếu `trace_id` trong log |
