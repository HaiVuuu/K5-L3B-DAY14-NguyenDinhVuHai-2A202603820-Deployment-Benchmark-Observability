# Benchmark & Observability Report — Day 14

> Copy file này thành `BENCHMARK_REPORT.md` trong repo của bạn và điền đầy đủ.
> Mọi con số phải lấy từ report JSON / CSV / screenshot thật, không ước lượng.

**Họ tên:** Nguyễn Đình Vũ Hải (2A202603820)
**Ngày chạy:** 2026-11-26
**Môi trường:** Windows 11, Python 3.11 (.venv), Docker Desktop

---

## 1. SLO của agent

| SLI | SLO | Lý do chọn ngưỡng này |
|---|---|---|
| p95 latency `/ask` | `< 500 ms` | Đảm bảo 95% người dùng nhận phản hồi nhanh dưới 0.5s (chỉ chấp nhận 5% tail latency chậm). |
| Error rate `/ask` | `< 1 %` | Tỉ lệ lỗi thấp hơn mức 1% giúp trải nghiệm ổn định và chừa error budget cho sự cố ngoài ý muốn. |
| Accuracy trên golden dataset | `≥ 85 %` (hoặc `100%` sau fix KB) | Đảm bảo chất lượng câu trả lời không bị tụt (regression) khi cập nhật code/prompt/KB. |

---

## 2. Benchmark hiệu năng (develop, `load_test.py`)

### 2.1 Concurrency vs latency (agent v2)

| Concurrency | RPS | p50 (ms) | p95 (ms) | p99 (ms) | Error rate | SLO |
|---|---|---|---|---|---|---|
| 1 | 4.09 | 200.1 | 239.6 | 1710.2 | 0.33% | PASS |
| 10 | 43.67 | 196.5 | 246.3 | 1682.5 | 0.33% | PASS |
| 50 | 36.22 | 597.0 | 3757.6 | 4856.3 | 1.33% | FAIL |
| 100 | 37.68 | 1202.8 | 5835.0 | 6079.7 | 1.33% | FAIL |

**Nhận xét:** RPS có tăng tuyến tính theo concurrency không? Vì sao?

Không. Từ `c=1` (`4.09 RPS`) lên `c=10` (`43.67 RPS`) tăng gần tuyến tính vì 1 worker vẫn còn dư tài nguyên để xử lý song song. Nhưng từ `c=50` và `c=100`, RPS bão hoà quanh `36–38 RPS` trong khi `p95` tăng vọt lên `3757–5835 ms` vì server 1 process bị nghẽn hàng đợi (queueing) và tranh chấp tài nguyên.

### 2.2 Tail latency

| `MOCK_SLOW_RATE` | avg (ms) | p95 (ms) | p99 (ms) |
|---|---|---|---|
| 0 | 209.9 | 452.3 | 493.3 |
| 0.03 (mặc định) | 249.7 | 488.4 | 1702.3 |
| 0.1 | 315.1 | 1680.3 | 1726.6 |

**Nhận xét:** Chỉ số nào nhạy nhất với request chậm? Vì sao SLO không nên đặt theo average?

`p99` (và `p95` khi tỉ lệ chậm đạt 10%) nhạy nhất với request chậm: khi `MOCK_SLOW_RATE` tăng từ `0` lên `0.03`, `avg` chỉ nhích nhẹ (`209.9 → 249.7 ms`), nhưng `p99` nhảy vọt gấp ~3.5 lần (`493.3 → 1702.3 ms`). Nếu đặt SLO theo `average`, các request chậm bất thường (tail latency) sẽ bị che giấu bởi 90–97% request nhanh còn lại.

---

## 3. Benchmark chất lượng (develop, `eval/run_eval.py`)

| Chỉ số | Agent v1 | Agent v2 | Agent v2 (sau khi sửa KB) |
|---|---|---|---|
| Accuracy | 4.35% (1/23) | 91.3% (21/23) | 100.0% (23/23) |
| Avg tokens / câu | 57.1 | 108.8 | 113.7 |
| Tổng cost (USD) | $0.000405 | $0.000757 | $0.000790 |
| Cost / câu đúng (USD) | $0.00040455 | $0.00003607 | $0.00003436 |
| Quality gate | FAIL | PASS (so với v1) | PASS (0 regression) |

**Những câu v2 trả lời sai ban đầu và cách bạn sửa:**

| ID | Keyword bị thiếu | Bạn đã sửa gì |
|---|---|---|
| `security-02` | `jwt` (JWT vs API key) | Thêm tài liệu về JWT & API key vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` |
| `scaling-03` | `hpa`, `kubernetes` (Horizontal Pod Autoscaler) | Thêm tài liệu về Kubernetes HPA vào `KNOWLEDGE_BASE` trong `develop/utils/mock_llm.py` |

**Nhận xét về trade-off chất lượng / chi phí / latency giữa v1 và v2:**

`v2` tốn thêm ~1 bước retrieval (~20ms, latency p50 tăng nhẹ `164.2 → 195.7 ms`) và dùng nhiều token hơn (`57.1 → 113.7` tokens/câu, tổng cost tăng gần gấp đôi). Tuy nhiên accuracy tăng vọt từ `4.35%` lên `100%`, nên **cost / câu đúng** của `v2` (`$0.00003436`) thực tế **rẻ hơn ~11.8 lần** so với `v1` (`$0.00040455`).

**CI Quality Gate (chặn merge bằng exit code của `run_eval.py`):**
Trong GitHub Actions (trigger `on: [pull_request]`), chạy agent và gọi `python eval/run_eval.py --url http://localhost:8000 --min-accuracy 0.85 --baseline reports/eval_baseline.json`. Script `run_eval.py` trả về **exit code `0`** khi đạt ngưỡng accuracy và không có regression, ngược lại trả **exit code `1`** làm step CI fail → GitHub chặn không cho merge PR.

---

## 4. Observability stack (production)

### 4.1 Screenshot

- [x] Dashboard Grafana khi đang có tải (thấy rõ Golden Signals) — [grafana-dashboard.png](screenshots/grafana-dashboard.png)
- [x] Một trace chậm trong Jaeger (thấy span nào chiếm thời gian) — [jaeger-slow-trace.png](screenshots/jaeger-slow-trace.png)
- [x] Một trace lỗi trong Jaeger (có event `exception`) — [jaeger-error-trace.png](screenshots/jaeger-error-trace.png)
- [x] Trang Alerts của Prometheus với ít nhất 1 alert đang **firing** — [prometheus-alert-firing.png](screenshots/prometheus-alert-firing.png) (`AgentHighErrorRate` & `AgentHighLatencyP95` cùng firing)

### 4.2 Thí nghiệm "phá hệ thống"

| # | Thay đổi | Alert nào firing | Thời gian từ lúc đổi → firing | Panel nào phản ánh rõ nhất |
|---|---|---|---|---|
| A | `MOCK_ERROR_RATE=0.2` | `AgentHighErrorRate` (value ~`20.85%` > 5%) | ~1 phút (`for: 1m` + scrape) | Error rate & Requests/s theo status code (`503`) |
| B | `MOCK_SLOW_RATE=0.3` | `AgentHighLatencyP95` (`p95 > 1s`) | ~2 phút (`for: 2m` + scrape) | Latency `/ask` — `p50 / p95 / p99` |
| C | `LLM_MODEL=mock-llm-large` | `LLMCostBurnRateHigh` (> $2/giờ, nếu đủ tải) | ~2 phút (`for: 2m`) | LLM cost & Cost / request |
| D | `docker pause` 1 instance | `AgentInstanceDown` (`up == 0`) | ~30 giây (`for: 30s`) | Instances active |
| E | `AGENT_VERSION=v1` | Không có alert nào | Không firing | Không đổi trên Grafana (chỉ giảm chất lượng trả lời) |

**Thí nghiệm E không làm alert nào firing. Bạn sẽ phát hiện loại sự cố này trong production bằng cách nào?**

Alert hạ tầng/SLO (latency, error rate, uptime) không phát hiện được việc model/prompt trả lời sai chất lượng nhưng vẫn trả HTTP `200`. Để phát hiện trong production cần chạy **eval định kỳ trên golden dataset** (quality gate trong CI/CD trước deploy), kết hợp **online evaluation / LLM-as-a-judge** hoặc thu thập **user feedback** (thumbs up/down).

### 4.3 Debug bằng trace

- **Trace chậm đã chụp:** `8e8dfab...` — tổng thời gian **`1.7s`** (`1700 ms`), span chiếm nhiều thời gian nhất là span con **`chat mock-llm-small...`** (chiếm gần như toàn bộ ~1.7s do `MOCK_SLOW_MS=1500`).
- **Trace lỗi đối chiếu log JSON:**
  - `trace_id`: `517328f539080f16379d14eb5c915e8c`
  - Tổng thời gian: `168 ms` (`POST /ask` trả `503`)
  - Dòng log JSON tương ứng (`docker compose -p k5-day14-observability logs agent | Select-String "517328f539080f16379d14eb5c915e8c"`):

```json
{"ts": "2026-11-26T10:02:35.581411+00:00", "level": "INFO", "service": "observable-agent", "instance": "71b53876d680", "event": "llm_error", "trace_id": "517328f539080f16379d14eb5c915e8c", "span_id": "53e6314b51c56b8b", "request_id": "88ce23944215", "error": "Upstream LLM error: 503 Service Unavailable (mock)"}
{"ts": "2026-11-26T10:02:35.582243+00:00", "level": "INFO", "service": "observable-agent", "instance": "71b53876d680", "event": "http_request", "trace_id": "517328f539080f16379d14eb5c915e8c", "span_id": "53e6314b51c56b8b", "request_id": "88ce23944215", "method": "POST", "route": "/ask", "status": 503, "ms": 166.5}
```

---

## 5. Benchmark scaling (production, Locust headless, 100 users, 2 phút)

Số liệu trích từ `benchmark-results/scale_1_stats.csv` và `scale_3_stats.csv` (dòng `POST /ask` / `Aggregated`):

| Số instance | RPS (`POST /ask` / Aggregated) | p50 (ms) | p95 (ms) | p99 (ms) | Failures |
|---|---|---|---|---|---|
| 1 | `59.28` / `65.23` | 170 | `790` / `670` | 1700 | `70` (0.99%) |
| 3 | `59.95` / `66.09` | 170 | `490` / `450` | 1700 | `81` (1.13%) |

**Giải thích kết quả:** Scale có cải thiện p95 không? Nút thắt nằm ở đâu?

- **Có cải thiện rõ rệt `p95`:** Khi scale từ 1 lên 3 instance, `p95` của `POST /ask` giảm từ **`790 ms` xuống `490 ms`** (giảm ~38%), và `Aggregated` giảm từ `670 ms` xuống `450 ms`, nhờ Nginx chia tải sang 3 container giúp giảm thời gian chờ hàng đợi.
- **Nút thắt:** `RPS` chỉ tăng nhẹ (`65.23 → 66.09`) vì 100 Locust user bị giới hạn tốc độ bởi `wait_time` giữa các request; còn `p99 = 1700 ms` không đổi vì 3% request vẫn gặp `MOCK_SLOW_MS=1500` từ phía upstream LLM (nút thắt nằm ở thời gian gọi LLM chứ không phải CPU của agent).

---

## 6. Kết luận

- 3 điều bạn học được về benchmark & observability:
  1. Không đặt SLO theo `average` vì tail latency (`p95`/`p99`) mới phản ánh đúng trải nghiệm xấu nhất của người dùng.
  2. Phải kết hợp **Quality Gate (eval)** với **Observability (metrics + trace + log)** vì lỗi giảm chất lượng (`v1`) không làm tăng HTTP 5xx hay latency.
  3. Gắn chung `trace_id` vào cả **Jaeger trace** lẫn **JSON log** giúp truy vết từ triệu chứng chậm/lỗi trên dashboard xuống đúng dòng log nguyên nhân trong vài giây.
- Nếu đưa agent này lên production thật, bạn sẽ thêm metric / alert nào nữa?
  - Thêm metric & alert cho **Redis latency / connection errors** (tránh nghẽn rate limit/session), **LLM token usage theo user/tenant**, và **online eval score / user feedback rate** để phát hiện sớm suy giảm chất lượng trả lời.
