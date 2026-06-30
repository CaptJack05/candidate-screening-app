# System Architecture

This document tracks database DDL schemas, core system constraints, and the approved libraries/dependencies list.

---

## 1. Database DDL Schemas (SQLite / SQLAlchemy ORM)

> All primary keys are UUIDs stored as VARCHAR. `created_at` / `updated_at` fields use server-side defaults. Cascade deletes are explicitly defined on all foreign keys.

```sql
-- ─────────────────────────────────────────────────
-- TABLE: jobs
-- ─────────────────────────────────────────────────
CREATE TABLE jobs (
    id          VARCHAR PRIMARY KEY,   -- UUID
    title       VARCHAR NOT NULL,
    description VARCHAR NOT NULL,
    created_at  DATETIME DEFAULT (CURRENT_TIMESTAMP)
);

-- ─────────────────────────────────────────────────
-- TABLE: candidates
-- ─────────────────────────────────────────────────
CREATE TABLE candidates (
    id                 VARCHAR PRIMARY KEY,              -- UUID
    job_id             VARCHAR REFERENCES jobs(id) ON DELETE CASCADE,
    s_no               INTEGER NOT NULL,                 -- Row identifier from upload sheet
    name               VARCHAR NOT NULL,
    email              VARCHAR NOT NULL,
    college            VARCHAR,
    branch             VARCHAR,
    cgpa               REAL,
    best_ai_project    VARCHAR,
    research_work      VARCHAR,
    github_url         VARCHAR,
    resume_drive_link  VARCHAR,
    resume_text        VARCHAR,                          -- Extracted plaintext from PDF/DOCX
    resume_status      VARCHAR DEFAULT 'PENDING',        -- PENDING | DOWNLOADED | EXTRACTED | UNAVAILABLE
    status             VARCHAR DEFAULT 'UPLOADED',       -- UPLOADED | RESUME_PROCESSED | GITHUB_ANALYZED |
                                                         -- AI_SCORED | SHORTLISTED | TEST_SENT |
                                                         -- TEST_SCORED | INTERVIEW_SCHEDULED
    composite_score    REAL,
    created_at         DATETIME DEFAULT (CURRENT_TIMESTAMP),
    updated_at         DATETIME DEFAULT (CURRENT_TIMESTAMP)
);
CREATE INDEX idx_candidates_job_id         ON candidates(job_id);
CREATE INDEX idx_candidates_email          ON candidates(email);
CREATE INDEX idx_candidates_composite_score ON candidates(composite_score DESC);

-- ─────────────────────────────────────────────────
-- TABLE: evaluations
-- ─────────────────────────────────────────────────
CREATE TABLE evaluations (
    id                        VARCHAR PRIMARY KEY,    -- UUID
    candidate_id              VARCHAR NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    job_id                    VARCHAR NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,

    -- JD Relevance (LLM)
    jd_relevance_score        REAL,                   -- 0.0 – 100.0
    jd_relevance_rationale    VARCHAR,
    jd_matched_skills         VARCHAR,                -- JSON array string
    jd_missing_skills         VARCHAR,                -- JSON array string

    -- Project / Research Quality (LLM)
    project_quality_score     REAL,
    project_quality_rationale VARCHAR,

    -- GitHub Technical (Deterministic rubric)
    github_technical_score    REAL,
    github_technical_rationale VARCHAR,

    -- Academic (Normalized CGPA)
    academic_score            REAL,

    -- Test Performance (40% LA + 60% Code)
    test_performance_score    REAL,

    -- Composite weighted sum
    composite_score           REAL,

    -- LLM Audit trail
    llm_prompt                VARCHAR,
    llm_response              VARCHAR,

    created_at                DATETIME DEFAULT (CURRENT_TIMESTAMP)
);
CREATE INDEX idx_evaluations_candidate_id ON evaluations(candidate_id);

-- ─────────────────────────────────────────────────
-- TABLE: github_analyses
-- ─────────────────────────────────────────────────
CREATE TABLE github_analyses (
    id                  VARCHAR PRIMARY KEY,   -- UUID
    candidate_id        VARCHAR NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    github_username     VARCHAR,
    total_repos         INTEGER DEFAULT 0,
    languages           VARCHAR,               -- JSON string: {"Python": 12, "JS": 3}
    total_stars         INTEGER DEFAULT 0,
    total_forks         INTEGER DEFAULT 0,
    recent_commit_count INTEGER DEFAULT 0,     -- Repos pushed in last 6 months
    has_readme_ratio    REAL DEFAULT 0.0,      -- Ratio of top repos with README
    has_tests_ratio     REAL DEFAULT 0.0,      -- Ratio of top repos with tests
    has_ci_ratio        REAL DEFAULT 0.0,      -- Ratio of top repos with CI config
    top_repos           VARCHAR,               -- JSON string: list of repo detail objects
    raw_api_response    VARCHAR,               -- Full cached GitHub API response JSON
    score               REAL DEFAULT 0.0,      -- 0 – 100
    created_at          DATETIME DEFAULT (CURRENT_TIMESTAMP)
);
CREATE INDEX idx_github_analyses_candidate_id ON github_analyses(candidate_id);

-- ─────────────────────────────────────────────────
-- TABLE: test_results
-- ─────────────────────────────────────────────────
CREATE TABLE test_results (
    id             VARCHAR PRIMARY KEY,   -- UUID
    candidate_id   VARCHAR NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    test_la        REAL DEFAULT 0.0,      -- Logical Aptitude score
    test_code      REAL DEFAULT 0.0,      -- Coding Assessment score
    combined_score REAL DEFAULT 0.0,      -- 0.4 * test_la + 0.6 * test_code
    uploaded_at    DATETIME DEFAULT (CURRENT_TIMESTAMP)
);
CREATE INDEX idx_test_results_candidate_id ON test_results(candidate_id);

-- ─────────────────────────────────────────────────
-- TABLE: interviews
-- ─────────────────────────────────────────────────
CREATE TABLE interviews (
    id               VARCHAR PRIMARY KEY,   -- UUID
    candidate_id     VARCHAR NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    job_id           VARCHAR NOT NULL REFERENCES jobs(id) ON DELETE CASCADE,
    scheduled_at     DATETIME NOT NULL,
    google_event_id  VARCHAR,               -- Google Calendar event ID (future OAuth)
    meet_link        VARCHAR,               -- Google Meet URL
    status           VARCHAR DEFAULT 'SCHEDULED',  -- SCHEDULED | COMPLETED | CANCELLED
    created_at       DATETIME DEFAULT (CURRENT_TIMESTAMP)
);
CREATE INDEX idx_interviews_candidate_id ON interviews(candidate_id);

-- ─────────────────────────────────────────────────
-- TABLE: email_logs
-- ─────────────────────────────────────────────────
CREATE TABLE email_logs (
    id               VARCHAR PRIMARY KEY,   -- UUID
    candidate_id     VARCHAR NOT NULL REFERENCES candidates(id) ON DELETE CASCADE,
    email_type       VARCHAR NOT NULL,      -- TEST_LINK | INTERVIEW_INVITE
    recipient_email  VARCHAR NOT NULL,
    subject          VARCHAR,
    body_preview     VARCHAR,              -- First 200 chars of HTML body
    status           VARCHAR DEFAULT 'SENT',  -- SENT | FAILED
    sent_at          DATETIME DEFAULT (CURRENT_TIMESTAMP)
);
CREATE INDEX idx_email_logs_candidate_id ON email_logs(candidate_id);

-- ─────────────────────────────────────────────────
-- TABLE: system_settings
-- ─────────────────────────────────────────────────
CREATE TABLE system_settings (
    key    VARCHAR PRIMARY KEY,   -- e.g. 'smtp_config', 'google_oauth_token'
    value  VARCHAR NOT NULL       -- Encrypted JSON configuration string (Fernet)
);
```

---

## 2. Core System Constraints

- **Security & Encryption**: Sensitive configuration (SMTP password, OAuth tokens) encrypted with `cryptography.fernet` using the `ENCRYPTION_KEY` env var. Passwords never stored in plaintext.
- **Data Integrity**: All foreign keys use `ON DELETE CASCADE`. `created_at` / `updated_at` use server-side defaults.
- **Performance Constraints**:
  - No single synchronous query should exceed 200ms.
  - All foreign key columns and high-frequency filter columns (`email`, `job_id`, `composite_score`) have dedicated indices.
  - Pipeline processing runs in FastAPI `BackgroundTasks` (non-blocking).
- **Idempotency**: Re-running the pipeline on an existing candidate clears and replaces its `evaluations` and `github_analyses` records.
- **Duplicate Emails**: Dataset may have duplicate emails. Candidates are uniquely identified by UUID generated at ingest time. Test results are matched by `(email + s_no)` composite key, with `(email + name)` and `email-only` fallbacks.

---

## 3. Approved Tech Stack

### Backend
| Layer          | Library / Tool           | Version   |
|----------------|--------------------------|-----------|
| Runtime        | Python                   | 3.10+     |
| Framework      | FastAPI                  | ≥ 0.100.0 |
| ASGI Server    | Uvicorn                  | ≥ 0.22.0  |
| ORM            | SQLAlchemy               | ≥ 2.0.0   |
| Database       | SQLite (dev) / PostgreSQL (prod) | —   |
| Migrations     | Alembic                  | ≥ 1.11.0  |
| Data Parsing   | Pandas + openpyxl        | ≥ 2.0.0   |
| PDF Extraction | pdfplumber               | ≥ 0.10.0  |
| DOCX Parsing   | python-docx              | ≥ 0.8.11  |
| OCR Fallback   | pytesseract              | ≥ 0.3.10  |
| HTTP Client    | httpx                    | ≥ 0.24.0  |
| LLM Provider   | Groq API (llama3-70b)    | —         |
| Encryption     | cryptography (Fernet)    | ≥ 41.0.0  |
| Auth           | passlib[bcrypt]          | ≥ 1.7.4   |
| Google APIs    | google-auth, google-api-python-client | ≥ 2.0 |
| Config         | pydantic-settings        | ≥ 2.0.0   |
| Templates      | Jinja2                   | ≥ 3.1.0   |

### Frontend
| Layer            | Library / Tool   | Notes                              |
|------------------|------------------|------------------------------------|
| UI Framework     | React 18         | CDN (UMD), compiled via Babel Standalone |
| Styling          | TailwindCSS      | CDN config, custom brand palette   |
| Icons            | Lucide           | CDN script version                 |
| Font             | Outfit (Google Fonts) | 300–700 weight                |
| Served by        | FastAPI StaticFiles | Single `index.html` SPA          |
