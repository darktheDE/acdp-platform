# Báo cáo Nghiên cứu Bảo mật Cloud & Checklist OWASP 2025/2026 (`TASK-SEC-00` / `TASK-SEC-03`)

| Thuộc tính | Giá trị |
| :--- | :--- |
| Document ID | `TASK-SEC-00` & `TASK-SEC-03` (Pre-Deployment Security Blueprint & Gate CLI, Cycle 07/08) |
| Primary Owner | Đỗ Kiến Hưng (`@darktheDE`) & Nguyễn Văn Quang Duy (`@QuangDuyReal`) |
| Institution | Khoa Công nghệ Thông tin, Trường Đại học Công nghệ Kỹ thuật TP.HCM (HCM-UTE) |
| Date Updated | 2026-11-29 |
| Deliverable Type | OWASP 2025/2026 Audit, LLM Quota Guardrails, RBAC & Automated Pre-Deployment CLI (`G1–G8`) |
| Status | Completed (`TASK-SEC-01`, `TASK-SEC-02`, `TASK-SEC-03` đạt `8/8 Gates PASS`) |

---

## 1. Bối cảnh & Mục tiêu Bảo mật Hệ thống

Khi chuyển nền tảng ACDP từ môi trường phát triển cục bộ lên Public Cloud Free-Tier (**Vercel Hobby**, **HF Spaces / Render**, **Supabase Free**, **Qdrant Cloud Free**, **Cloudflare R2** và **Gemini / Groq / OpenRouter**), rủi ro lớn nhất không chỉ nằm ở lỗi phần mềm mà còn ở lộ bề mặt API, lạm dụng quota miễn phí (**Denial of Wallet / Rate-Limit Exhaustion**) và thiếu công cụ quản trị khẩn cấp (**Admin Kill-Switch**).

Báo cáo này tổng hợp kết quả rà soát mã nguồn [`src/acdp/api/`](../../src/acdp/api) và [`apps/web/`](../../apps/web) đối chiếu với **OWASP Top 10:2025/2026** và **OWASP Top 10 for LLM Applications 2025**, đồng thời trình bày kiến trúc triển khai hoàn chỉnh cho bộ 3 task bảo mật (`TASK-SEC-01`, `TASK-SEC-02`, `TASK-SEC-03`) kèm cổng kiểm toán CLI tự động [`src/acdp/v2/security_audit.py`](../../src/acdp/v2/security_audit.py).

---

## 2. Kiểm toán Hiện trạng theo OWASP Top 10 (2025/2026) & OWASP LLM (2025)

| Hạng mục OWASP (2025/2026) | Bề mặt rủi ro ban đầu | Mức độ rủi ro | Biện pháp đã triển khai & kiểm chứng |
| :--- | :--- | :---: | :--- |
| **A01:2025: Broken Access Control** *(bao gồm SSRF & leo thang đặc quyền)* | `/api/v1/rag/chat` và `/query` từng dùng `get_optional_user`; thiếu `require_admin` và router `/api/v1/admin/*`. | **Nghiêm trọng** | Khóa `/rag/chat` & `/query` bằng `Depends(get_current_user)` (trả `401`), bổ sung `require_admin`, khóa UI `/copilot`, gán quyền qua `ADMIN_EMAILS`. |
| **A02:2025: Security Misconfiguration** | `/docs`, `/redoc`, `/openapi.json` mở công khai; thiếu Security Headers. | **Cao** | Tắt công khai tại `FastAPI` init và chặn `404` qua `SecurityHardeningMiddleware`; gắn đủ 7 OWASP headers API và `next.config.ts`. |
| **A03:2025: Software Supply Chain Failures** | Phụ thuộc đa tầng Python (`uv.lock`) và Node.js (`package-lock.json`). | **Thấp** | Khóa phiên bản qua `uv sync --frozen --no-dev` trong [`Dockerfile.api`](../../Dockerfile.api) và tách dev dependencies khỏi runtime. |
| **A04:2025: Cryptographic Failures** | `AppConfig.jwt_secret_key` có chuỗi dev mặc định; cookie refresh cần ép `Secure` trên production. | **Cao** | Bật `AppConfig.validate_production_security()` (từ chối dev default hoặc `< 32` ký tự ở production) và cookie `HttpOnly; SameSite=Lax; Secure`. |
| **A05:2025: Injection** | Truy vấn DuckDB (`gold_queries.py`) và PostgreSQL OLTP. | **Thấp** | Giữ truy vấn DuckDB tham số hóa `?` + whitelist `_ALLOWED_SORTS`, SQLModel ORM và giới hạn độ dài input RAG. |
| **A06:2025: Insecure Design** & **LLM10:2025: Unbounded Consumption** | Thiếu Rate Limiter tầng API và thiếu trần output token khi gọi LLM. | **Nghiêm trọng** | Triển khai `MultiTierRateLimiter` (AI `5/phút`, `30/ngày`, `10 RPM global`; Auth `10/phút/IP`; Public `60/phút/IP`) và ép cứng `max_output_tokens=600`. |
| **A07:2025: Authentication Failures** | `/auth/login` và `/auth/register` cần giới hạn brute-force theo IP. | **Trung bình - Cao** | Duy trì Argon2id + Refresh Token Rotation + Reuse Detection và khóa ngưỡng `10 req/phút/IP` trả `429 + Retry-After`. |
| **A08:2025: Software or Data Integrity Failures** | Đăng ký tài khoản mới có nguy cơ mass assignment vai trò. | **Thấp** | `register()` luôn gán cứng `role="student"`, chỉ nâng `admin` qua `ADMIN_EMAILS` server-side hoặc Admin endpoint. |
| **A09:2025: Security Logging & Alerting Failures** | Thiếu log sự kiện `429`, `401/403` và tác vụ khóa user. | **Trung bình** | Ghi log có cấu trúc (`Security Event [429]`, `Admin Audit [user_update]`, `Admin Audit [cache_refresh]`) trên server log. |
| **A10:2025: Mishandling of Exceptional Conditions** | Nguy cơ lộ traceback hoặc biến môi trường khi gặp lỗi `500`. | **Trung bình** | `SecurityHardeningMiddleware` và `register_security_exception_handlers()` trả JSON `INTERNAL_SERVER_ERROR` sạch sẽ. |

---

## 3. Kiến trúc Phòng vệ 4 Lớp & Cách Test Khi Đã Ẩn `/docs`

```mermaid
flowchart LR
    U["Người dùng / Bot"] --> EDGE["Tầng 1: Vercel Hobby + Next.js<br/>Không lộ NEXT_PUBLIC_* · Khóa UI /copilot"]
    EDGE --> SEC["Tầng 2: FastAPI Security Middleware<br/>7 Security Headers · 3-Tier Rate Limit · Ẩn /docs"]
    SEC --> AUTH["Tầng 3: Auth & RBAC<br/>Fail-Fast JWT · get_current_user · require_admin"]
    AUTH --> AI["Tầng 4: Bounded AI & Cache<br/>TTL Cache 300s · max_output_tokens=600 · Fallback Free"]
```

Khi đặt `ENVIRONMENT=production`, các đường dẫn `/docs`, `/redoc` và `/openapi.json` công khai trả về **`404 Not Found`** để ngăn bot tự động dò sơ đồ API. Nhóm vẫn kiểm thử đầy đủ qua 4 kênh:
1. **Local Development (`ENVIRONMENT=development`)**: Truy cập Swagger nội bộ tại `GET /api/v1/admin/docs` sau khi đăng nhập tài khoản Admin, hoặc chạy bộ kiểm thử trực tiếp trên `FastAPI`.
2. **Swagger Nội bộ Chỉ dành cho Admin (`/api/v1/admin/docs`)**: Hai route `/api/v1/admin/openapi.json` và `/api/v1/admin/docs` gắn `Depends(require_admin)`, chỉ tài khoản trong `ADMIN_EMAILS` mới mở được.
3. **Postman / Bruno / Insomnia với `openapi.json` tĩnh**: Xuất schema từ local bằng lệnh `uv run python -c "import json; from acdp.api.main import app; print(json.dumps(app.openapi(), indent=2))" > openapi.json` để import và trỏ `base_url` sang Cloud.
4. **Automated Smoke Tests & Security CLI (`pytest` & `acdp.v2.security_audit`)**: Kiểm thử ASGI tự động trong bộ nhớ Python và probe trực tiếp `--base-url` lên Cloud trước mỗi lần release.

---

## 4. Trạng thái 8 Chốt Bắt buộc Trước Khi Deploy (`G1`–`G8`)

| Gate | Tên chốt kiểm soát | Chuẩn tham chiếu | Cơ chế thực thi & kiểm toán tự động (`TASK-SEC-03`) | Trạng thái |
| :---: | :--- | :--- | :--- | :---: |
| **G1** | Secret Isolation | OWASP A02/A04:2025 | Quét `apps/web/`, `.env.example`, `docker-compose.yml` cấm `NEXT_PUBLIC_*` nhạy cảm; kiểm tra `.gitignore`, `git ls-files` và chữ ký key hardcode (`AIza`, `gsk_`, `sk-or-v1-`, cloud Postgres URI, PEM). | `PASS` |
| **G2** | Fail-Fast JWT & Cookie Hardening | OWASP A04:2025 | `validate_production_security()` từ chối default/short JWT (`< 32` ký tự); `_set_refresh_cookie()` ép `HttpOnly`, `SameSite=Lax`, `Secure`, `Path=/api/v1/auth` ở production. | `PASS` |
| **G3** | Auth-Only RAG Gate | OWASP A01:2025 | Introspect `POST /api/v1/rag/chat` & `/query` gắn `get_current_user` + `enforce_ai_rate_limit`; probe ASGI ẩn danh/JWT giả trả `401`; kiểm tra UI gate trên `CopilotWorkspace.tsx`. | `PASS` |
| **G4** | Multi-Tier Rate Limiting & Token Cap | OWASP A06/A07 & LLM10:2025 | Kiểm tra trần cấu hình (`5/m`, `30/d`, `10 RPM`, `10 auth/m`, `60 public/m`, `max_output_tokens <= 600`), chứng minh 5 bucket và probe ASGI HTTP `429 + Retry-After`. | `PASS` |
| **G5** | Hidden Public Docs & Admin Docs | OWASP A02:2025 | Probe ASGI ở `ENVIRONMENT=production` xác nhận `/docs`, `/docs/`, `/redoc`, `/openapi.json` trả `404`; `/api/v1/admin/docs` & `openapi.json` ẩn schema công khai và trả `401` khi ẩn danh. | `PASS` |
| **G6** | Admin RBAC & Kill-Switch | OWASP A01:2025 | Introspect 100% route `/api/v1/admin/*` (6/6) đều gắn `require_admin`, probe ASGI trả `401`, UI `/admin` có guard `user?.role !== "admin"`, kiểm tra `ADMIN_EMAILS`. | `PASS` |
| **G7** | Strict CORS, Security Headers & 500 Masking | OWASP A02/A10:2025 | Cấm `CORS_ORIGINS=*`, kiểm tra 7 OWASP headers API + `next.config.ts` (`poweredByHeader: false`), và probe HTTP `500` trên app cô lập xác nhận ẩn traceback/secret. | `PASS` |
| **G8** | Free-Tier `$0` Hard-Cap Guardrail | LLM10:2025 (`$0` Cap) | Xác nhận chain dùng Flash/Flash-Lite + OpenRouter `:free` + `@cf/baai/bge-m3`, `cloudflare_r2` bật TLS (`aws_allow_http=False`), bật cache, và `Dockerfile.api` chạy `USER appuser`, `256MB`, `--workers 1`. | `PASS` |

---

## 5. Kiến trúc CLI Kiểm toán Bảo mật (`TASK-SEC-03`)

Module [`src/acdp/v2/security_audit.py`](../../src/acdp/v2/security_audit.py) triển khai trình kiểm toán không phụ thuộc PostgreSQL/Qdrant chạy sẵn ở chế độ cục bộ (`ASGITransport`), đồng thời hỗ trợ kiểm chứng ứng viên `.env.production` và endpoint Cloud thật.

```mermaid
flowchart TD
    CLI["python -m acdp.v2.security_audit"] --> MODE{"Chế độ chạy"}
    MODE -->|"Mặc định"| PRE["Preflight: Quét repo (G1, G8)<br/>+ Probe ASGI zero-DB (G2..G7)"]
    MODE -->|"--strict-prod --env-file"| STRICT["Strict Prod: Ép ENVIRONMENT=production<br/>JWT >= 32B · ADMIN_EMAILS · HTTPS CORS"]
    MODE -->|"--base-url https://..."| LIVE["Live Cloud Probe: Gửi HTTP thật<br/>tới HF Spaces / Render (G3, G5, G6, G7)"]
    PRE --> RPT["SecurityAuditReport (Pydantic v2)<br/>Không in giá trị raw secret"]
    STRICT --> RPT
    LIVE --> RPT
    RPT --> OUT["Bảng Console + --out JSON<br/>Exit Code 0 (8/8 PASS) | 1 (FAIL)"]
```

| Tùy chọn CLI | Vai trò | Hành vi kiểm soát |
| :--- | :--- | :--- |
| *(mặc định)* | Kiểm toán Preflight trước CI/local | Kiểm tra đủ `G1–G8` qua quét tĩnh + probe ASGI; cảnh báo mềm nếu `ADMIN_EMAILS` trống ở local dev. |
| `--strict-prod` | Cổng chặn Production | Bắt buộc `ENVIRONMENT=production`, `JWT_SECRET_KEY >= 32` ký tự không mặc định, `ADMIN_EMAILS` khác rỗng và CORS HTTPS. |
| `--env-file <path>` | Kiểm toán file cấu hình ứng viên | Nạp tách biệt qua `load_config_from_env_file()` (`_env_file=None`) tránh biến OS dev ghi đè cấu hình production. |
| `--base-url <url>` | Kiểm chứng Cloud API đã deploy | Gửi HTTP request thật tới `/docs`, `/redoc`, `/openapi.json` (`404`), `/rag/chat` (`401`), `/admin/telemetry` (`401`), `/health` (headers + chống CORS `*`). |
| `--probe-rate-limit` | Thử kích hoạt `429` trên Cloud | Khi đi kèm `--base-url`, chủ động gửi chuỗi request tới `/api/v1/auth/login` để xác nhận HTTP `429 + Retry-After`. |
| `--out <path>` / `--json` | Xuất báo cáo có cấu trúc | Lưu [`sec03-security-audit-report.json`](../experiments/data/sec03-security-audit-report.json) phục vụ CI/CD hoặc dashboard, tuyệt đối không xuất giá trị secret. |

---

## 6. Kết quả Kiểm chứng Thực nghiệm & Đo đạc Benchmark (`TASK-SEC-01` / `02` / `03`)

Toàn bộ số liệu dưới đây được thu trực tiếp từ lần chạy sau cùng trên workspace tại thời điểm `2026-11-29T11:44:53Z` ([`sec03-security-audit-report.json`](../experiments/data/sec03-security-audit-report.json)) và bộ kiểm thử [`tests/test_security_audit_sec03.py`](../../tests/test_security_audit_sec03.py).

| Hạng mục / Chốt kiểm tra | Phạm vi đo đạc | Thời gian / Số lượng đo được | Kết quả |
| :--- | :--- | :---: | :---: |
| **G1: Secret Isolation** | Quét `105` files (`apps/web`, `src/acdp`, `.env.example`, `.gitignore`, `git ls-files`) | `1174.50 ms` (`4/4` checks) | `PASS` |
| **G2: Fail-Fast JWT & Cookie** | Kiểm chứng 3 ca `validate_production_security()` + cookie production + cấu hình JWT (`64` ký tự) | `14.73 ms` (`3/3` checks) | `PASS` |
| **G3: Auth-Only RAG Gate** | Introspect `/rag/chat` & `/query` + probe ASGI `401` + guard `CopilotWorkspace.tsx` | `80.47 ms` (`3/3` checks) | `PASS` |
| **G4: Multi-Tier Rate Limiting** | Kiểm tra trần `5/m`, `30/d`, `10 RPM`, `600 tokens` + 5 bucket + probe ASGI `429` | `3.87 ms` (`3/3` checks) | `PASS` |
| **G5: Hidden Public & Admin Docs** | Probe ASGI `404` trên 4 path docs public + `include_in_schema=False` & `401` admin docs | `16.62 ms` (`2/2` checks) | `PASS` |
| **G6: Admin RBAC & Kill-Switch** | Phủ `require_admin` trên `6/6` route `/api/v1/admin/*` + ASGI `401` + UI guard `/admin` | `12.14 ms` (`4/4` checks) | `PASS` |
| **G7: CORS, Headers & 500 Masking** | CORS whitelist + 7 OWASP headers API & `next.config.ts` + probe `500` không lộ traceback | `6.58 ms` (`3/3` checks) | `PASS` |
| **G8: Free-Tier `$0` Cap** | Chuỗi `gemini-3.5-flash-lite` + OpenRouter `:free` + `@cf/baai/bge-m3` + R2 TLS + `256MB` | `0.42 ms` (`3/3` checks) | `PASS` |
| **Tổng thời gian CLI Preflight** | Toàn bộ 8 chốt `G1–G8` trên `105` tệp | `1309.86 ms` (`8/8` gates) | `EXIT 0` |
| **Automated Pytest (`TASK-SEC-03`)** | [`tests/test_security_audit_sec03.py`](../../tests/test_security_audit_sec03.py) (positive + negative + live mock + no-leak) | `10 passed` in `10.29 s` | `PASS` |
| **Static Lint (`ruff check`)** | `src/acdp/v2/security_audit.py` & `tests/test_security_audit_sec03.py` | `0` errors | `PASS` |

---

## 7. Hướng dẫn Kiểm thử Thủ công & Demo Trước Triển khai (Manual Test & Advisor Demo Runbook)

### Bước 1: Chạy Preflight Security Gate CLI & Xuất Báo cáo JSON

```powershell
uv run python -m acdp.v2.security_audit --out docs/experiments/data/sec03-security-audit-report.json
```

Captured Output:

```text
========================================================================================
TASK-SEC-03 PRE-DEPLOYMENT SECURITY GATE AUDIT | Mode: preflight
Status: PASSED (8/8 gates) | Files Scanned: 105 | Elapsed: 1309.86 ms
----------------------------------------------------------------------------------------
[PASS] G1 | Secret Isolation & NEXT_PUBLIC_ Boundary (OWASP A02/A04:2025) | 4/4 checks | 1174.50 ms
[PASS] G2 | Fail-Fast JWT & Cookie Hardening (OWASP A04:2025) | 3/3 checks | 14.73 ms
[PASS] G3 | Auth-Only RAG Gate (OWASP A01:2025) | 3/3 checks | 80.47 ms
[PASS] G4 | Multi-Tier Rate Limiting & Token Cap (OWASP A06/A07 & LLM10:2025) | 3/3 checks | 3.87 ms
[PASS] G5 | Hidden Public Docs & Protected Admin Docs (OWASP A02:2025) | 2/2 checks | 16.62 ms
[PASS] G6 | Admin RBAC & Kill-Switch (OWASP A01:2025) | 4/4 checks | 12.14 ms
       [WARN] ADMIN_EMAILS is empty in local config; set ADMIN_EMAILS before production deploy.
[PASS] G7 | Strict CORS, Security Headers & 500 Masking (OWASP A02/A10:2025) | 3/3 checks | 6.58 ms
[PASS] G8 | Free-Tier $0 Hard-Cap Guardrail (OWASP LLM10:2025 ($0 Cap)) | 3/3 checks | 0.42 ms
       [WARN] OPENAI_API_KEY is populated in config though unused by the $0 fallback chain; omit it from Cloud secrets.
========================================================================================
```

### Bước 2: Chứng minh Cổng `--strict-prod` Chặn Cấu hình Local Dev Chưa Đạt Chuẩn Production

```powershell
uv run python -m acdp.v2.security_audit --strict-prod
```

Captured Output (`exit code 1`):

```text
========================================================================================
TASK-SEC-03 PRE-DEPLOYMENT SECURITY GATE AUDIT | Mode: strict-prod
Status: FAILED (6/8 gates) | Files Scanned: 105 | Elapsed: 1374.06 ms
----------------------------------------------------------------------------------------
[PASS] G1 | Secret Isolation & NEXT_PUBLIC_ Boundary (OWASP A02/A04:2025) | 4/4 checks | 1213.81 ms
[FAIL] G2 | Fail-Fast JWT & Cookie Hardening (OWASP A04:2025) | 2/3 checks | 17.36 ms
       [FAIL] production_jwt_and_environment: Production requirement failed (environment='development', jwt_strong=True, length=64)
[PASS] G3 | Auth-Only RAG Gate (OWASP A01:2025) | 3/3 checks | 101.30 ms
[PASS] G4 | Multi-Tier Rate Limiting & Token Cap (OWASP A06/A07 & LLM10:2025) | 3/3 checks | 5.46 ms
[PASS] G5 | Hidden Public Docs & Protected Admin Docs (OWASP A02:2025) | 2/2 checks | 16.60 ms
[FAIL] G6 | Admin RBAC & Kill-Switch (OWASP A01:2025) | 3/4 checks | 11.91 ms
       [FAIL] admin_emails_configured: ADMIN_EMAILS is empty; production deployment requires at least one admin email
[PASS] G7 | Strict CORS, Security Headers & 500 Masking (OWASP A02/A10:2025) | 3/3 checks | 6.71 ms
[PASS] G8 | Free-Tier $0 Hard-Cap Guardrail (OWASP LLM10:2025 ($0 Cap)) | 3/3 checks | 0.41 ms
       [WARN] OPENAI_API_KEY is populated in config though unused by the $0 fallback chain; omit it from Cloud secrets.
========================================================================================
```

### Bước 3: Chạy Bộ Kiểm thử Tự động & Kiểm tra Tĩnh Python

```powershell
uv run pytest tests/test_security_audit_sec03.py -v
uv run ruff check src/acdp/v2/security_audit.py tests/test_security_audit_sec03.py
```

Captured Output:

```text
10 passed in 10.29s
All checks passed!
```

### Bước 4: Kiểm chứng Live Cloud Trước Demo Day (`TASK-TST-01`)

Sau khi đẩy Backend lên HF Spaces / Render và Frontend lên Vercel Hobby, chạy lệnh sau để xác nhận trực tiếp trên URL công khai:

```powershell
uv run python -m acdp.v2.security_audit --strict-prod --env-file .env.production --base-url https://<your-api-domain>
```

---

## 8. Nhật ký Truy vấn & Nguồn Tham khảo (`DIR-020`)

| STT | Câu lệnh truy vấn (`search_web`) | Mục đích kiểm chứng | Nguồn tham khảo |
| :---: | :--- | :--- | :--- |
| 1 | `"OWASP Top 10" 2025 2026 release candidate categories web application security` | Xác nhận 10 hạng mục OWASP 2025/2026 (`A03 Supply Chain`, `A10 Exceptional Conditions`, gộp SSRF vào `A01`). | [OWASP Top 10:2025](https://owasp.org/Top10/) |
| 2 | `"OWASP Top 10 for LLM Applications" 2025 "Unbounded Consumption" RAG API security FastAPI` | Kiểm chứng chuẩn `LLM10:2025 Unbounded Consumption` (Denial of Wallet), validation và `max_tokens`. | [OWASP Top 10 for LLM](https://owasp.org/www-project-top-10-for-large-language-model-applications/) |
| 3 | `OWASP API Security Top 10 official project URL` | Đối chiếu chuẩn `API1–API5` (BOLA, Broken Authentication, Mass Assignment, Unrestricted Resource Consumption) trong bộ kiểm toán API. | [OWASP API Security Top 10](https://owasp.org/www-project-api-security/) |
| 4 | `FastAPI disable or protect "/docs" "/redoc" "/openapi.json" production admin auth how to test API 2025 2026` | Kiểm chứng mẫu tắt `/docs` production, mở `/docs` bảo vệ bằng Admin Auth và workflow test. | [FastAPI Security Docs](https://fastapi.tiangolo.com/tutorial/security/) |
| 5 | `environment variables NEXT_PUBLIC bundling docs app site:nextjs.org` | Xác minh cơ chế inline biến `NEXT_PUBLIC_*` vào client bundle khi `next build` và ranh giới Server-Only cho `G1`. | [Next.js Environment Variables Guide](https://nextjs.org/docs/app/guides/environment-variables) |
| 6 | `FastAPI rate limiting per user IP AI endpoint token bucket slowapi or custom middleware Next.js 16 2025 2026` | Kiểm chứng thuật toán Sliding-Window / Token Bucket theo `user_id` (AI) và `IP` (Auth/Public). | [FastAPI Reference](https://fastapi.tiangolo.com/) |
