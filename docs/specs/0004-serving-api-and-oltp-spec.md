# SPEC-0004: FastAPI Serving Gateway, PostgreSQL 18 OLTP & OpenAPI Contract

> **Task ID**: `TASK-W103` | **Task Registry**: [`NT-025`](../tasks/task-registry.md)
> **Status**: Implemented (Web Sprint 02)
> **Dependencies**: [`SPEC-0003`](./0003-gold-dimensional-modeling-spec.md), [`T14`](./../rd-tasks/T14_web_and_gold_stack_evaluation.md)
> **Target Modules (Sprint 02 Implementation)**: `src/acdp/api/`, `apps/web/types/api.d.ts`

---

## 1. Objective & Scope

Tài liệu này đặc tả lớp dịch vụ ứng dụng (`src/acdp/api/`) đóng vai trò cổng hợp nhất (Unified Serving Gateway) cho nền tảng ACDP bằng **FastAPI (`fastapi[standard]`)** trên Python `3.13+`. Kiến trúc tuân thủ nguyên lý tách biệt hoàn toàn tải giao dịch (OLTP) và tải phân tích (OLAP): **PostgreSQL (`17` trên Supabase Cloud Free / `18.7` trên Docker local)** lưu trữ tài khoản người dùng, phiên đăng nhập, danh sách cuộc thi đã lưu và lịch sử hội thoại RAG (chỉ dùng tập SQL tương thích `PG 17+` theo `RFC-0001`); **DuckDB `1.5.6` `httpfs`** truy vấn trực tiếp 15 tệp Gold Parquet trên Cloudflare R2 kèm `GoldMartsTTLCache`; **Qdrant Cloud (`v1.20.x`)** phục vụ truy xuất ngữ nghĩa RAG (`@cf/baai/bge-m3`).

Hợp đồng giao tiếp giữa Backend và Frontend tuân thủ quy trình **Spec-Driven Development**: toàn bộ Pydantic v2 DTO xuất chuẩn `OpenAPI 3.1` để sinh tự động định nghĩa TypeScript (`apps/web/types/api.d.ts`) thông qua `openapi-typescript`.

---

## 2. Data Contracts & Schemas

### 2.1. Kiến trúc Kết nối Đa Cơ sở Dữ liệu (Dual-DB Gateway)

```mermaid
flowchart LR
    WEB["Next.js 16 App Router (Server + Client)"] -->|"REST JSON / SSE (OpenAPI 3.1)"| API["FastAPI Gateway (src/acdp/api/)"]
    API -->|"asyncpg + SQLModel (Supavisor :6543 / local)"| PG[("PostgreSQL 17+ / 18.7 OLTP")]
    API -->|"duckdb httpfs + TTL Cache (256MB cap)"| DUCK[("Cloudflare R2 Gold Parquets (DuckDB 1.5.6)")]
    API -->|"qdrant-client + BGE-M3 + Gemini/Groq/OR"| RAG[("Qdrant v1.20.x Vector Store")]
```

### 2.2. PostgreSQL OLTP Schema DDL (`PG 17+` Parity)

Hệ quản trị **PostgreSQL (`18.7-alpine3.23` Docker local / `PG 17` Supabase Cloud Free)** quản lý 8 bảng quan hệ sau trong schema mặc định `public` (bắt buộc tương thích cú pháp `PG 17+` để đồng bộ Cloud–Local theo `RFC-0001`):

```sql
CREATE EXTENSION IF NOT EXISTS "pgcrypto";

-- 1. Tài khoản người dùng (Sinh viên, Giảng viên, Quản trị viên)
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    role VARCHAR(20) NOT NULL DEFAULT 'student' CHECK (role IN ('student', 'lecturer', 'admin')),
    student_or_staff_id VARCHAR(32),
    password_hash VARCHAR(255) NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- 2. Phiên đăng nhập & Refresh Token Rotation
CREATE TABLE IF NOT EXISTS user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    refresh_token_hash VARCHAR(128) NOT NULL UNIQUE,
    user_agent VARCHAR(255),
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_user_sessions_user_id ON user_sessions(user_id);

-- 3. Cuộc thi thí sinh đánh dấu theo dõi (liên kết lỏng tới DuckDB qua SHA-256 competition_key)
CREATE TABLE IF NOT EXISTS saved_competitions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    competition_key VARCHAR(64) NOT NULL,
    competition_name_snapshot VARCHAR(255) NOT NULL,
    personal_note TEXT,
    notify_before_deadline BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_user_saved_competition UNIQUE (user_id, competition_key)
);
CREATE INDEX IF NOT EXISTS idx_saved_competitions_user_id ON saved_competitions(user_id);

-- 4. Phiên hỏi đáp RAG Copilot
CREATE TABLE IF NOT EXISTS chat_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title VARCHAR(200) NOT NULL DEFAULT 'Phiên hỏi đáp mới',
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chat_sessions_user_updated ON chat_sessions(user_id, updated_at DESC);

-- 5. Tin nhắn chi tiết kèm trích dẫn nguồn bắt buộc (citations_json)
CREATE TABLE IF NOT EXISTS chat_messages (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID NOT NULL REFERENCES chat_sessions(id) ON DELETE CASCADE,
    role VARCHAR(16) NOT NULL CHECK (role IN ('user', 'assistant')),
    content TEXT NOT NULL,
    citations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    latency_ms INTEGER,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_chat_messages_session_created ON chat_messages(session_id, created_at ASC);

-- 6. Hồ sơ Mini-CV Sinh viên (1-1 với users, phục vụ ghép đội & RAG cá nhân hóa - TASK-SRV-01)
CREATE TABLE IF NOT EXISTS user_profiles (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    faculty VARCHAR(160),
    major VARCHAR(160),
    academic_year VARCHAR(32),
    phone VARCHAR(24),
    bio TEXT,
    skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    preferred_roles_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    achievements_summary TEXT,
    cv_url VARCHAR(500),
    cv_storage_key VARCHAR(255),
    cv_filename VARCHAR(255),
    cv_size_bytes INTEGER,
    cv_uploaded_at TIMESTAMPTZ,
    github_url VARCHAR(300),
    linkedin_url VARCHAR(300),
    is_open_to_team BOOLEAN NOT NULL DEFAULT TRUE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
CREATE INDEX IF NOT EXISTS idx_user_profiles_user_id ON user_profiles(user_id);

-- 7. Đội thi sinh viên theo từng cuộc thi (Thuần OLTP, liên kết lỏng Gold - TASK-SRV-02)
CREATE TABLE IF NOT EXISTS competition_teams (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    competition_key VARCHAR(64) NOT NULL,
    competition_name_snapshot VARCHAR(255) NOT NULL,
    name VARCHAR(120) NOT NULL,
    leader_user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    description TEXT,
    looking_for_roles_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    required_skills_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    contact_note VARCHAR(300),
    max_members INTEGER NOT NULL CHECK (max_members >= 2 AND max_members <= 20),
    gold_team_size_min INTEGER,
    gold_team_size_max INTEGER,
    status VARCHAR(16) NOT NULL DEFAULT 'recruiting' CHECK (status IN ('recruiting', 'full', 'closed')),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_competition_teams_comp_name UNIQUE (competition_key, name)
);
CREATE INDEX IF NOT EXISTS idx_competition_teams_comp_key ON competition_teams(competition_key, created_at);
CREATE INDEX IF NOT EXISTS idx_competition_teams_leader ON competition_teams(leader_user_id);

-- 8. Thành viên & yêu cầu xin vào đội (ACID: tối đa 1 đội approved / sinh viên / cuộc thi)
CREATE TABLE IF NOT EXISTS team_memberships (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    team_id UUID NOT NULL REFERENCES competition_teams(id) ON DELETE CASCADE,
    competition_key VARCHAR(64) NOT NULL,
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    member_role VARCHAR(16) NOT NULL DEFAULT 'member' CHECK (member_role IN ('leader', 'member')),
    desired_position VARCHAR(80),
    join_message TEXT,
    status VARCHAR(16) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'withdrawn', 'removed')),
    reviewed_by_user_id UUID REFERENCES users(id) ON DELETE SET NULL,
    reviewed_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CONSTRAINT uq_team_membership_team_user UNIQUE (team_id, user_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_one_approved_team_per_user_competition
    ON team_memberships(user_id, competition_key) WHERE status = 'approved';
CREATE INDEX IF NOT EXISTS idx_team_memberships_team_status ON team_memberships(team_id, status);
CREATE INDEX IF NOT EXISTS idx_team_memberships_user_comp ON team_memberships(user_id, competition_key);
```

**Quy tắc khóa liên kết chéo (`saved_competitions.competition_key`)**: Khóa ngoại không tạo trực tiếp sang DuckDB vì hai động cơ chạy tách rời. Trường `competition_key` lưu chuỗi SHA-256 dài 64 ký tự hex khớp với `dim_competition.competition_key`. Cột `competition_name_snapshot` bảo lưu tên cuộc thi tại thời điểm bấm lưu để giao diện vẫn hiển thị hợp lệ ngay cả khi nguồn ngoài đóng cửa hoặc thay đổi cấu trúc.

### 2.3. Danh mục Endpoints OpenAPI 3.1

Tiền tố chung cho toàn bộ tài nguyên nghiệp vụ là `/api/v1`:

| Nhóm | Method & Path | Nguồn dữ liệu | Yêu cầu Auth | Mục đích |
| :--- | :--- | :--- | :---: | :--- |
| **System** | `GET /api/v1/health` | PG + DuckDB + Qdrant | Công khai | Kiểm tra trạng thái sống và số lượng bản ghi Gold |
| **Analytics** | `GET /api/v1/analytics/overview` | `mart_kpi_overview`, `mart_domain_analytics`, `mart_team_and_mode_matrix`, `mart_organizer_ecosystem` | Công khai | Dữ liệu tổng hợp cho Dashboard Giảng viên / Khoa |
| **Analytics** | `GET /api/v1/analytics/seasonality` | `mart_seasonality_academic` | Công khai | Phân bổ cuộc thi theo tháng và học kỳ (`HK1`, `HK2`, `Hè`) |
| **Competitions** | `GET /api/v1/competitions` | `mart_competition_explorer` | Công khai | Danh sách phân trang, tìm kiếm từ khóa, lọc theo ngành/hình thức/miễn phí |
| **Competitions** | `GET /api/v1/competitions/{competition_key}` | `dim_competition`, `fact_competitions`, `fact_prize_tiers`, `fact_timeline_stages` | Công khai | Hồ sơ chi tiết cuộc thi kèm giải thưởng và timeline từng vòng |
| **Auth** | `POST /api/v1/auth/register` | `users` | Công khai | Đăng ký tài khoản sinh viên mới |
| **Auth** | `POST /api/v1/auth/login` | `users`, `user_sessions` | Công khai | Đăng nhập, cấp Access JWT và Refresh Token |
| **Auth** | `POST /api/v1/auth/refresh` | `user_sessions` | Cookie/Token | Cấp lại Access JWT và xoay vòng Refresh Token |
| **Auth** | `POST /api/v1/auth/logout` | `user_sessions` | Bearer JWT | Thu hồi phiên đăng nhập hiện tại |
| **Auth** | `GET /api/v1/auth/me` | `users` | Bearer JWT | Lấy hồ sơ người dùng đang đăng nhập |
| **Profile** | `GET /api/v1/profile/me` | `users`, `user_profiles` | Bearer JWT | Lấy hồ sơ Mini-CV cá nhân kèm chỉ số hoàn thiện |
| **Profile** | `PUT /api/v1/profile/me` | `users`, `user_profiles` | Bearer JWT | Tạo/cập nhật Mini-CV và đồng bộ họ tên/MSSV sang `users` |
| **Profile** | `POST /api/v1/profile/me/cv` | `user_profiles` + Cloudflare R2 | Bearer JWT | Tải lên CV PDF (≤ 2 MB, kiểm tra `%PDF-`) lưu tại `profiles/cv/{user_id}.pdf` |
| **Profile** | `DELETE /api/v1/profile/me/cv` | `user_profiles` + Cloudflare R2 | Bearer JWT | Xóa tệp PDF CV đã tải lên |
| **Profile** | `GET /api/v1/profile/{user_id}` | `users`, `user_profiles` | Bearer JWT | Xem Mini-CV công khai cho đồng đội/giảng viên (ẩn SĐT với sinh viên khác) |
| **Profile** | `GET /api/v1/profile/{user_id}/cv` | `user_profiles` + Cloudflare R2 | Bearer JWT | Tải/xem trực tiếp tệp PDF CV đã lưu trên R2 (`X-Content-Type-Options: nosniff`) |
| **Bookmarks** | `GET /api/v1/bookmarks` | `saved_competitions` + `mart_competition_explorer` | Bearer JWT | Danh sách cuộc thi đã lưu kèm trạng thái đồng bộ Gold |
| **Bookmarks** | `POST /api/v1/bookmarks` | `saved_competitions` + `dim_competition` | Bearer JWT | Lưu cuộc thi (kiểm tra tồn tại ở DuckDB trước khi ghi PG) |
| **Bookmarks** | `DELETE /api/v1/bookmarks/{competition_key}` | `saved_competitions` | Bearer JWT | Hủy lưu cuộc thi thuộc quyền sở hữu người dùng |
| **Teams** | `GET /api/v1/competitions/{competition_key}/teams` | `competition_teams`, `team_memberships`, `user_profiles`, `mart_competition_explorer` | Công khai (tùy chọn JWT) | Danh sách đội của cuộc thi kèm giới hạn quy mô từ Gold và lọc riêng tư |
| **Teams** | `POST /api/v1/competitions/{competition_key}/teams` | `competition_teams`, `team_memberships`, `mart_competition_explorer` | Bearer JWT | Tạo đội mới thuần OLTP (chặn solo-only và vượt trần `team_size_max`) |
| **Teams** | `GET /api/v1/teams/my` | `competition_teams`, `team_memberships` | Bearer JWT | Danh sách đội đang tham gia hoặc đang chờ duyệt của sinh viên |
| **Teams** | `GET /api/v1/teams/{team_id}` | `competition_teams`, `team_memberships`, `user_profiles` | Công khai (tùy chọn JWT) | Chi tiết đội kèm danh sách Mini-CV thành viên |
| **Teams** | `GET /api/v1/teams/{team_id}/summary` | `competition_teams`, `team_memberships`, `user_profiles`, `mart_competition_explorer`, `fact_prize_tiers`, `fact_timeline_stages` | Công khai (tùy chọn JWT) | Bản tổng hợp đội thi + cuộc thi cho màn hình `/teams/[teamId]` & in PDF gửi Giảng viên (`TASK-SRV-03`) |
| **Teams** | `PATCH /api/v1/teams/{team_id}` | `competition_teams`, `mart_competition_explorer` | Bearer JWT (Leader/Admin) | Cập nhật thông tin đội, sĩ số tối đa hoặc đóng/mở tuyển |
| **Teams** | `DELETE /api/v1/teams/{team_id}` | `competition_teams` | Bearer JWT (Leader/Admin) | Giải tán đội thi (`ON DELETE CASCADE`) |
| **Teams** | `POST /api/v1/teams/{team_id}/join` | `competition_teams`, `team_memberships` | Bearer JWT | Gửi yêu cầu xin gia nhập đội (hoặc mở lại yêu cầu cũ) |
| **Teams** | `POST /api/v1/teams/{team_id}/leave` | `competition_teams`, `team_memberships` | Bearer JWT | Rút yêu cầu chờ duyệt hoặc rời khỏi đội (tự mở lại `recruiting` nếu đang `full`) |
| **Teams** | `PATCH /api/v1/teams/{team_id}/members/{membership_id}` | `competition_teams`, `team_memberships` | Bearer JWT (Leader/Admin) | Duyệt (`FOR UPDATE` + tự rút pending khác), từ chối hoặc mời rời đội |
| **RAG Copilot** | `POST /api/v1/rag/chat` (alias: `POST /api/v1/rag/query`) | Qdrant + LLM + `chat_sessions` + `chat_messages` | Bearer JWT (tùy chọn Guest ở bản demo có giới hạn) | Đặt câu hỏi thể lệ, trả câu trả lời kèm danh sách trích dẫn URL |
| **RAG Copilot** | `GET /api/v1/rag/sessions` | `chat_sessions` | Bearer JWT | Liệt kê lịch sử các phiên hỏi đáp của người dùng |
| **RAG Copilot** | `GET /api/v1/rag/sessions/{session_id}/messages` | `chat_messages` | Bearer JWT | Tải toàn bộ tin nhắn và trích dẫn trong một phiên |
| **RAG Copilot** | `DELETE /api/v1/rag/sessions/{session_id}` | `chat_sessions` | Bearer JWT | Xóa một phiên hội thoại thuộc quyền sở hữu người dùng |

### 2.4. Hợp đồng Pydantic v2 DTO Cốt lõi

```python
from datetime import datetime
from typing import Literal
from uuid import UUID
from pydantic import BaseModel, Field

class HealthResponse(BaseModel):
    status: Literal["ok", "degraded"]
    postgres: Literal["up", "down"]
    duckdb: Literal["up", "down"]
    qdrant: Literal["up", "degraded", "down"]
    gold_competitions_count: int = 0

class KpiOverviewDTO(BaseModel):
    total_competitions: int
    open_competitions: int
    total_prize_pool_vnd: int
    free_participation_pct: float
    scholarship_competitions: int
    avg_team_size_max: float = 0.0
    unique_domains: int
    unique_organizers: int

class DomainMetricDTO(BaseModel):
    domain_slug: str
    domain_group: str
    competition_count: int
    allocated_prize_vnd: int
    free_count: int

class SeasonalityMetricDTO(BaseModel):
    year: int | None
    month: int | None
    academic_year: str
    academic_term: Literal["HK1", "HK2", "Hè", "Không xác định"]
    competition_count: int
    total_prize_vnd: int

class ModeTeamMetricDTO(BaseModel):
    mode_canonical: Literal["Online", "Offline", "Hybrid", "Unknown"]
    team_profile: str
    competition_count: int
    total_prize_vnd: int

class OrganizerMetricDTO(BaseModel):
    organizer_slug: str
    organizer_name: str
    organizer_tier: str
    role_type: Literal["organizer", "partner_sponsor"]
    competition_count: int
    allocated_prize_vnd: int

class AnalyticsDashboardDTO(BaseModel):
    kpi: KpiOverviewDTO
    domains: list[DomainMetricDTO]
    seasonality: list[SeasonalityMetricDTO]
    mode_team_matrix: list[ModeTeamMetricDTO]
    top_organizers: list[OrganizerMetricDTO]

class CompetitionSummaryDTO(BaseModel):
    competition_key: str
    name: str
    tagline: str | None = None
    canonical_url: str
    mode_canonical: str
    is_free: bool
    total_prize_vnd: int
    registration_status: str | None = None
    registration_deadline_raw: str | None = None
    domain_groups: list[str]
    team_size_min: int | None = None
    team_size_max: int | None = None

class PrizeTierDTO(BaseModel):
    tier_rank: int
    tier_name: str
    reward_description: str
    estimated_value_vnd: int
    is_scholarship: bool

class TimelineStageDTO(BaseModel):
    stage_order: int
    stage_name: str
    start_date_raw: str | None = None
    end_date_raw: str | None = None
    description: str | None = None

class CompetitionDetailDTO(CompetitionSummaryDTO):
    summary: str | None = None
    target_audience: str | None = None
    location: str | None = None
    submission_platform: str | None = None
    challenge_overview: str | None = None
    organizers: list[str]
    partners_and_sponsors: list[str]
    prizes: list[PrizeTierDTO]
    timeline_stages: list[TimelineStageDTO]
    # 8 trường metadata bổ sung động từ silver_competitions_meta (TASK-FIN-06 WS4, không đổi schema Gold)
    official_rules_url: str | None = None
    organizer_contact: str | None = None
    requires_advisor: bool | None = None
    team_registration_deadline_raw: str | None = None
    required_skills: list[str] = Field(default_factory=list)
    allowed_majors: list[str] = Field(default_factory=list)
    is_individual_allowed: bool | None = None
    eligibility_level: str | None = None

class BookmarkCreateRequest(BaseModel):
    competition_key: str = Field(min_length=64, max_length=64)
    personal_note: str | None = Field(default=None, max_length=1000)
    notify_before_deadline: bool = True

class BookmarkDTO(BaseModel):
    id: UUID
    competition_key: str
    competition_name: str
    personal_note: str | None = None
    notify_before_deadline: bool
    is_archived: bool = False
    mode_canonical: str | None = None
    total_prize_vnd: int | None = None
    created_at: datetime

class RagChatRequest(BaseModel):
    session_id: UUID | None = None
    message: str = Field(min_length=2, max_length=2000)
    domain_filter: str | None = None

class RagCitationDTO(BaseModel):
    title: str
    url: str
    domain: str
    snippet: str

class RagChatResponse(BaseModel):
    session_id: UUID
    answer: str
    citations: list[RagCitationDTO]
    grounded: bool
    latency_ms: int
```

---

## 3. Core Processing Logic & Algorithms

### 3.1. Quản lý Kết nối DuckDB `httpfs` R2 & PostgreSQL Pool

1. **DuckDB `httpfs` & `GoldMartsTTLCache` (`duckdb_client.py` / `gold_queries.py`)**: Khởi tạo kết nối DuckDB `:memory:` nạp extension `httpfs` cùng `CREATE OR REPLACE SECRET r2_secret` (`s3://acdp-lakehouse/gold/*.parquet`), thi hành giới hạn RAM `SET memory_limit='256MB'; SET threads=2;`, vật thể hóa bảng tạm và lưu đệm 6 bảng `mart_*` qua `GoldMartsTTLCache` (`TTL=600s`) để giữ độ trễ warm `< 20 ms` và loại bỏ hoàn toàn phụ thuộc file `acdp.duckdb` cục bộ (`DIR-021`, `RFC-0001`).
2. **PostgreSQL Async Pool (`get_db_session`)**: Sử dụng `create_async_engine` kết hợp driver `asyncpg` với cấu hình `pool_size=5`, `max_overflow=5`, `pool_recycle=1800`, `pool_pre_ping=True` ở chế độ Session/Local và tự chuyển sang `NullPool` + `statement_cache_size=0` khi kết nối qua Supabase Supavisor Transaction Pooler (`:6543`).

### 3.2. Xác thực & Phân quyền (Authentication & RBAC)

1. **Mã hóa mật khẩu**: Sử dụng Argon2id (qua `pwdlib[argon2]`), không lưu mật khẩu thuần văn bản hoặc dùng thuật toán băm cũ thiếu salt.
2. **Dual-Token Flow**: Endpoint `/auth/login` trả về Access JWT (thuật toán HS256, thời hạn 15 phút, chứa `sub = user.id`, `role`) và Refresh Token (chuỗi ngẫu nhiên 256-bit gửi qua `HttpOnly; SameSite=Lax; Path=/api/v1/auth` cookie). Giá trị SHA-256 của Refresh Token được ghi vào `user_sessions`.
3. **Token Rotation**: Khi gọi `/auth/refresh`, hệ thống vô hiệu hóa bản ghi `user_sessions` cũ (`revoked_at = NOW()`) và tạo bản ghi mới. Nếu phát hiện dùng lại token đã bị thu hồi, toàn bộ phiên còn hiệu lực của `user_id` đó lập tức bị hủy để chống đánh cắp phiên.

### 3.3. Tích hợp Dual-Layer RAG Copilot & Chống Ảo giác (`DIR-004`, `RFC-0001`)

1. Tầng nạp dữ liệu [`src/acdp/v2/rag_ingest.py`](../../src/acdp/v2/rag_ingest.py) tách đoạn bằng `PercentileSemanticChunker` (không phụ thuộc `langchain-experimental`), tạo vector `1,024` chiều bằng Cloudflare Workers AI `@cf/baai/bge-m3` và nạp vào Qdrant collection `acdp_competitions_bge_m3` kèm metadata Gold từ `mart_competition_explorer`.
2. Tầng API (`src/acdp/api/services/rag_service.py`) triển khai **Online Hybrid Retrieval**: truy xuất dày (`QdrantClient v1.20+`, `@cf/baai/bge-m3`) kết hợp tìm kiếm từ khóa **BM25 thuần Python** và trộn thứ hạng **RRF** (tie-break theo điểm BM25), sau đó xếp hạng lại bằng **Cloudflare Workers AI `@cf/baai/bge-reranker-base`** Cross-Encoder Reranker (timeout `8s`, tự động lùi về thứ hạng RRF nếu gặp lỗi `429`/timeout). Tầng sinh câu trả lời dùng chuỗi LLM fallback (`gemini-3.5-flash-lite` -> `Groq` -> `OpenRouter :free`), giới hạn `rag_max_output_tokens=600` (`OWASP LLM10:2025`) và lưu cache TTL `300s`.
3. Mọi đoạn trả về từ Qdrant được chuyển hóa thành `RagCitationDTO` chứa tiêu đề, URL nguồn gốc và đoạn trích ngắn; nếu rỗng hoặc dưới ngưỡng tin cậy, API trả về `grounded = False` cùng thông điệp từ chối suy diễn thể lệ (`DIR-004`).
4. Khi có `user_id` hợp lệ, tin nhắn người dùng và phản hồi kèm `citations_json` được ghi nguyên vẹn vào `chat_sessions` và `chat_messages` trong PostgreSQL.
5. **Chống từ chối sai (false abstention) & đồng bộ Qdrant `v4` (`TASK-FIN-08`)**: `SYSTEM_PROMPT` bổ sung Rule 5 hướng dẫn coi các cuộc thi có tiêu chí mở/bao trùm (`sinh viên đại học/cao đẳng toàn quốc`, `15–24 tuổi`, `18–22 tuổi`, `kết hợp giữa các trường`, `hỗ trợ ghép đội`) là kết quả hợp lệ cho câu hỏi rộng như năm 1–2 hoặc liên trường; `_NEEDS_SILVER_RULEBOOK` mở rộng thêm `liên trường|khác trường|ghép nhóm|ghép đội`; `_filter_catalog_by_query()` lọc bỏ cuộc thi chỉ dành cho năm 3–4 khi hỏi năm 1–2 và chấm điểm `team_description` + `target_audience` cho câu hỏi liên trường; `is_abstention_answer()` giữ nguyên câu trả lời có cấu trúc gạch đầu dòng kèm URL (`>= 220` ký tự) không bị xóa citation nhầm. Collection Qdrant Cloud `acdp_competitions_bge_m3` được đồng bộ chính xác `55/55` khóa Gold `v4` (`480` điểm vector, `0` orphan).

### 3.4. Thuật toán Ghép đội theo Độ bù trừ Vector Kỹ năng (`src/acdp/api/services/team_matching.py`)

Endpoint `/api/v1/competitions/{competition_key}/teams` và dịch vụ ghép đội áp dụng hàm chấm điểm tất định dựa trên chuẩn hóa bí danh kỹ năng (alias vector) và vector khoảng trống `g = max(r - c, 0)` (`r`: kỹ năng yêu cầu của cuộc thi/đội, `c`: kỹ năng hiện có của đội). Tổng điểm tương thích được tính theo trọng số: **`55%` gap cosine + `25%` requirement cosine + `20%` role fit**, giúp giao diện hiển thị tỷ lệ `Phù hợp kỹ năng: XX%` và danh sách kỹ năng bù trừ (`+skill`).

### 3.5. Sắp xếp ISO `deadline_asc` & Bổ sung Metadata Silver (Không trôi Schema Gold)

- Truy vấn danh sách cuộc thi với `sort=deadline_asc` trong `src/acdp/api/services/gold_queries.py` thực hiện `JOIN` giữa `mart_competition_explorer` với `fact_competitions` và `dim_date` để sắp xếp theo ngày chuẩn ISO (`d.full_date ASC NULLS LAST, m.name ASC`).
- Tầng `duckdb_client.py` nạp tùy chọn bảng `silver_competitions_meta` từ `silver/competitions.parquet`; `gold_queries.py` kiểm tra cột động để điền 8 trường bổ sung vào `CompetitionDetailDTO` mà không phá vỡ bất biến 15 tệp Gold Parquet.

### 3.6. Quy trình Sinh Hợp đồng Kiểu Tĩnh (Spec-Driven Codegen)

1. Lập trình viên chỉnh sửa Pydantic v2 DTO tại `src/acdp/api/schemas/`.
2. Chạy lệnh trích xuất schema hoặc khởi động FastAPI lấy tệp JSON tại `/openapi.json` (chuẩn OpenAPI `3.1.0`).
3. Sinh lại tệp TypeScript tại Frontend bằng lệnh `npx openapi-typescript http://localhost:8000/openapi.json -o apps/web/types/api.d.ts` (hoặc từ tệp `openapi.json` tĩnh trong CI).
4. Bước `tsc --noEmit` ở Frontend sẽ báo lỗi biên dịch ngay lập tức nếu tên trường API thay đổi mà giao diện chưa cập nhật theo.

### 3.7. Lọc dữ liệu thực tế vs. mô phỏng (`include_simulated`) & Chuẩn hóa trạng thái hết hạn (`TASK-FIN-08`)

- Cả `GET /api/v1/analytics/overview` và `GET /api/v1/competitions` bổ sung query parameter tùy chọn `include_simulated: bool = True` (mặc định giữ nguyên hành vi tương thích ngược). Khi truyền `include_simulated=false`, `src/acdp/api/services/gold_queries.py` loại các bản ghi phái sinh `(Mô phỏng ...)` / `[Dữ liệu mô phỏng ...]` và tính trực tiếp KPI, `domains`, `seasonality`, `mode_team_matrix` cùng `top_organizers` từ các bảng Core Gold (`dim_competition`, `fact_competitions`, `bridge_*`) nhằm bảo toàn `bridge_diff = 0`.
- Hàm `_parse_expiry_date()` trong `src/acdp/v2/gold_star_schema.py` hỗ trợ thêm định dạng tháng+năm tiếng Anh (`December 2026`, `Nov 2026`) và tiếng Việt (`tháng 12 năm 2026`), còn `resolve_effective_registration_status()` tự chuyển về `closed` đối với cuộc thi không có hạn chót thuộc năm đã qua nếu không có `event_end`/`timeline_stages` tương lai.

---

## 4. Error Handling & Edge Cases

| Tình huống biên | Cơ chế phát hiện | Phản hồi HTTP & Xử lý |
| :--- | :--- | :--- |
| **EC-A1: R2 `httpfs` tạm thời chậm hoặc hết hạn cache** | Tải mạng S3/R2 khi cold start hoặc `GoldMartsTTLCache` hết TTL | `DuckDB` thiết lập `duckdb_r2_table_cache=True` vật thể hóa vào `:memory:` lúc khởi động và `GoldMartsTTLCache` giữ phản hồi warm `< 20 ms`; nếu truy vấn R2 lỗi, trả `503` có thông báo rõ ràng |
| **EC-A2: Bookmark trỏ tới cuộc thi đã bị gỡ ở Gold mới** | `LEFT JOIN mart_competition_explorer` trả về `NULL` ở kết quả ghép | Vẫn trả `200 OK` tại `GET /bookmarks` kèm `is_archived=True` và giữ nguyên `competition_name_snapshot` đã lưu trong PostgreSQL |
| **EC-A3: Nhấn lưu trùng một cuộc thi 2 lần liên tiếp** | Ràng buộc `uq_user_saved_competition` trong PostgreSQL | Endpoint `POST /bookmarks` kiểm tra hoặc dùng `ON CONFLICT (user_id, competition_key) DO UPDATE` để đảm bảo tính idempotent |
| **EC-A4: Qdrant ngừng hoạt động hoặc LLM vượt thời gian chờ** | `UnexpectedResponse` / `ConnectError` / `TimeoutError` (`> 25s`) | Các endpoint Analytics và Competition Explorer vẫn hoạt động bình thường `200 OK`; `/health` chuyển trạng thái thành `degraded`; `/rag/chat` trả `503 Service Unavailable` kèm thông điệp hướng dẫn thử lại |
| **EC-A5: Truy vấn tìm kiếm chứa ký tự SQL injection** | Kiểm tra dữ liệu đầu vào bằng Pydantic + Tham số hóa SQL | Tuyệt đối dùng prepared placeholders (`?` ở DuckDB, `$1` ở asyncpg), không bao giờ nội suy f-string vào điều kiện `WHERE`, `ORDER BY` ánh xạ qua whitelist cột hợp lệ |

---

## 5. Verification & Acceptance Criteria

1. **Xác thực hợp đồng OpenAPI 3.1:** Xuất thành công `openapi.json` từ `app.openapi()` mà không lỗi kiểu Pydantic; chạy `npx openapi-typescript` tạo `apps/web/types/api.d.ts` không cảnh báo.
2. **Kiểm thử tích hợp Pytest (`tests/api/`):** Toàn bộ endpoint `/health`, `/analytics/*`, `/competitions*`, `/auth/*`, `/bookmarks*` đạt trạng thái `PASSED` bằng `httpx.AsyncClient`.
3. **Kiểm thử bảo mật & sở hữu tài nguyên:** Tài khoản sinh viên A gọi `DELETE /bookmarks/{key}` hoặc `GET /rag/sessions/{id}/messages` của sinh viên B phải nhận về HTTP `403` hoặc `404` (không rò rỉ dữ liệu chéo tài khoản).
4. **Kiểm thử hiệu năng DuckDB read-only:** Truy vấn `GET /api/v1/analytics/overview` hoàn thành dưới `100 ms` trong giới hạn `memory_limit='256MB'`.
5. **Kiểm tra nguồn sự thật RAG:** Mọi phản hồi `grounded=True` từ `/api/v1/rag/chat` bắt buộc chứa tối thiểu 1 phần tử trong mảng `citations` có trường `url` hợp lệ.
