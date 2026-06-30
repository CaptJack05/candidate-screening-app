# Visl AI Candidate Screening Platform — System Workflow & Architecture

This document provides a comprehensive overview of the Visl AI candidate screening system, illustrating the flowcharts, component structures, and runtime mechanics of the application.

---

## 1. Overall System Architecture

The platform uses a decoupled client-server architecture:
- **Frontend**: A single-page application built with React, styled using tailwindcss utilities, and rendered via Babel standalone. It uses inline SVG components for native reactivity and DOM stability.
- **Backend**: A FastAPI server running Python 3.8+, using SQLite for local datastore persistency and SQLAlchemy ORM for relational mapping.
- **Integrations**:
  - **Groq API**: Performs high-speed LLM processing for semantic matching of candidate profiles against Job Descriptions (JDs).
  - **GitHub API**: Analyzes repository composition (READMEs, test suites, CI files, stars, forks, languages).
  - **Google Calendar API**: Performs offline OAuth2 key-exchange and schedules interviews with Google Meet video links.
  - **SMTP**: Connects to external servers (like Gmail) via SSL/TLS to send invitations and notifications.

```mermaid
graph TD
    subgraph Frontend [React SPA - localhost:8000]
        UI[Recruiter Dashboard] --> |AJAX Requests| API[FastAPI REST Engine]
    end

    subgraph Backend [FastAPI Service]
        API --> |Reads/Writes| DB[(SQLite Database)]
        API --> |Pipeline Triggers| Pipe[Screening Pipeline Manager]
    end

    subgraph External [External Services]
        Pipe --> |Semantic JD Matching| Groq[Groq Llama 3.1/3.3 API]
        Pipe --> |Repo Evaluation| Git[GitHub REST API]
        API --> |OAuth2 / Meet Links| Cal[Google Calendar API v3]
        API --> |SMTP Outbound| Mail[Gmail/SMTP Server]
    end
```

---

## 2. Ingestion & Parsing Workflow

When a recruiter uploads a CSV file, the platform automatically parses the file and standardizes column mappings.

```mermaid
sequenceDiagram
    autonumber
    actor Recruiter
    participant UI as Dashboard UI
    participant UploadAPI as /api/upload Endpoint
    participant Parser as CSV Parser Service
    participant DB as SQLite Database

    Recruiter->>UI: Upload CSV (Candidates or Test Results)
    UI->>UploadAPI: POST /api/upload/candidates (with file)
    UploadAPI->>Parser: parse_candidate_csv(file)
    Note over Parser: Map common variations (e.g. 'github_url', 'github_profile' -> 'github')
    Parser->>DB: Bulk insert or update Candidate records (Status: UPLOADED)
    DB-->>UploadAPI: Commit transaction
    UploadAPI-->>UI: Return HTTP 200 (Import Summary)
    UI-->>Recruiter: Display Toast Notification & Refresh Kanban
```

---

## 3. The AI Screening Pipeline Workflow

When the recruiter clicks **"Run AI Pipeline"**, the background manager sequentially processes candidates currently in the `UPLOADED` state.

```mermaid
flowchart TD
    Start([Run AI Pipeline]) --> Fetch[Fetch Candidates with Status 'UPLOADED' for active JD]
    Fetch --> Check{Any Candidates?}
    
    Check -- No --> End([Stop Pipeline])
    Check -- Yes --> Loop[Select Next Candidate]
    
    Loop --> Step1[1. Parse Resume Details & Extracted text]
    Step1 --> Step2[2. Scan GitHub Profile]
    
    Step2 --> CheckGit{GitHub URL present?}
    CheckGit -- Yes --> FetchGit[Fetch user repos & analyze files via GitHub API]
    FetchGit --> ScoreGit[Calculate Git Technical Score /30]
    CheckGit -- No --> ScoreGitZero[Set Git Score = 0.0]
    
    ScoreGit & ScoreGitZero --> LLM[3. Call Groq API Llama 3.1/3.3]
    Note over LLM: Evaluate semantic alignment of resume skills, projects, and branch against JD
    
    LLM --> CalcComposite[4. Calculate Composite Score]
    Note over CalcComposite: Weigh Resume (30%), Git (20%), Project (30%), and Academics (20%)
    
    CalcComposite --> DBUpdate[5. Write Scores to DB & Set Status to 'AI_SCORED']
    DBUpdate --> CheckNext{Has More?}
    
    CheckNext -- Yes --> Loop
    CheckNext -- No --> End
```

---

## 4. Interview Scheduling & Google Calendar Sync

When scheduling an interview, the platform checks if the recruiter has connected their Google Account. If connected, it auto-schedules the event and creates a Google Meet link.

```mermaid
sequenceDiagram
    autonumber
    actor Recruiter
    participant UI as Dashboard UI
    participant API as /schedule-interview Endpoint
    participant Cal as Google Calendar Service
    participant Mail as SMTP Emailer Service
    participant DB as SQLite Database

    Recruiter->>UI: Select Candidate & Click 'Schedule'
    Note over UI: Pre-fills Date/Time and toggles Meet link
    UI->>API: POST /api/candidates/{id}/schedule-interview
    
    alt Google OAuth Connected & Use Google Calendar Checked
        API->>Cal: get_calendar_service()
        Note over Cal: Decrypts Refresh Token & authenticates offline
        Cal->>Cal: Create Event Payload with Meet ConferenceData
        Cal->>Google: API Call: insert event (calendarId='primary')
        Google-->>Cal: Event Created (with meetLink)
        API->>DB: Save Scheduled Date & Meet Link to Candidate Record
    else Manual Scheduling
        API->>DB: Save Scheduled Date & Recruiter's Manual Link
    end
    
    API->>Mail: send_interview_invitation_email()
    Note over Mail: Sends HTML invitation containing Meet link to Candidate
    Mail-->>API: SMTP success
    API->>DB: Set Candidate status to 'INTERVIEW_SCHEDULED'
    DB-->>UI: Return Success Response
    UI-->>Recruiter: Close modal, show Success toast
```

---

## 5. SMTP Email Notification Workflow

Outbound emails are encrypted and saved in System Settings. Below is the notification dispatch flow:

```mermaid
flowchart LR
    Trigger[Notification Triggered] --> GetCreds[Retrieve SMTP Settings from DB]
    GetCreds --> Decrypt[Decrypt Password using Fernet Key]
    Decrypt --> Connect[Establish SMTP Connection]
    Note over Connect: Connects to Host:Port (e.g. smtp.gmail.com:587) with STARTTLS
    Connect --> Auth[Login with Username & Decrypted Password]
    Auth --> Send[Send MIME Multipart HTML Email]
    Send --> Close[Close Connection]
```

---

## 6. Project Directory Reference

- **[`src/backend/app/main.py`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/main.py)**: Platform entryway, registers endpoints and manages lifecycle.
- **[`src/backend/app/api/`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/api/)**: Holds routing files (`candidates.py`, `upload.py`, `settings.py`, `calendar.py`).
- **[`src/backend/app/services/`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/services/)**: House core business logic helpers:
  - [`pipeline.py`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/services/pipeline.py): Manages screening states.
  - [`github.py`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/services/github.py): Orchestrates API crawls and calculations.
  - [`calendar.py`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/services/calendar.py): Manages Google Calendar event creation and authentication.
  - [`emailer.py`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/services/emailer.py): Dispatches system emails.
  - [`scorer.py`](file:///c:/Users/DELL/Desktop/projects/screening/src/backend/app/services/scorer.py): Weighs scores and prompts LLM.
- **[`src/frontend/index.html`](file:///c:/Users/DELL/Desktop/projects/screening/src/frontend/index.html)**: Front-facing user dashboard.
