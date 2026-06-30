# Architecture & Schema Change Log

This document lists a chronological audit trail of all schema modifications, architectural adjustments, and library updates.

## [2026-06-30] Initial Workspace & Multi-Agent Framework Setup
*   **Author**: Lead Architect
*   **Description**: Setup the workspace document structure under `docs/` and root level `HANDOFF.md`.
*   **Approved Plan**: Sprint v1.0
*   **Details**:
    *   Setup agent governance rules and context directories.
    *   Set strict scopes for Backend and Frontend agents to prevent codebase corruption.

## [2026-06-30] Sprint v2.0 — Backend Completion & Frontend Overhaul
*   **Author**: Lead Architect / Backend Agent / Frontend Agent
*   **Approved Plan**: Sprint v2.0
*   **Details**:
    *   **Bug Fixes**:
        *   `emailer.py`: Added missing `from typing import Optional, Dict, Any` (runtime NameError fix).
        *   `scorer.py`: Added missing `from typing import Optional` (runtime NameError fix).
        *   `pipeline.py`: Initialized `details = {}` before the GitHub URL guard block (NameError crash fix for candidates without a GitHub URL).
    *   **New API Endpoints**:
        *   `POST /api/candidates/{id}/send-test` — Sends assessment link email via SMTP, updates candidate to `TEST_SENT`.
        *   `POST /api/candidates/{id}/schedule-interview` — Creates Interview record, sends confirmation email, updates to `INTERVIEW_SCHEDULED`.
        *   `GET /api/settings/status` — Returns SMTP + Google OAuth configured state for the frontend dashboard.
    *   **Frontend Overhaul** (`src/frontend/index.html`):
        *   Added "Run AI Pipeline" button (header) with loading spinner and auto-refresh polling every 8s while pipeline runs.
        *   Replaced all `alert()` calls with a non-blocking toast notification system (success/error/info/warning).
        *   Candidate Detail Drawer: Full score breakdown scorecard (JD/Project/GitHub/Academic/Test), animated score bars, matched/missing skill chips.
        *   Candidate Detail Drawer: GitHub analysis summary (repos, stars, active repos, top-3 repo quality indicators).
        *   Candidate Detail Drawer: "Send Test Link" modal and "Schedule Interview" modal with ISO datetime picker.
        *   Settings page: Functional SMTP configuration form with Test Connection + Save + live status badges.
    *   **Documentation**:
        *   `docs/MASTER/ARCHITECTURE.md`: Populated with full DDL schemas for all 8 tables, indices, constraints, and approved tech stack tables.
        *   `src/backend/.env.example`: Created template with all required/optional env vars and instructions.
        *   `startup.bat`: One-click Windows dev launch script (venv creation, pip install, uvicorn).
