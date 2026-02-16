# Pharmacy Tutor

> AI-powered patient simulation for Australian pharmacy students

Pharmacy Tutor provides realistic OTC (over-the-counter) counselling role-plays with structured evaluation against Pharmacy Board of Australia (PBA) competency standards. Students practice history-taking, clinical reasoning, and communication skills in a safe, repeatable environment.

**Current Status:** MVP development — Step 10 complete (feedback page with evaluation display and flag submission)

---

## Table of Contents

- [Overview](#overview)
- [Architecture](#architecture)
- [Tech Stack](#tech-stack)
- [Getting Started](#getting-started)
- [Running Tests](#running-tests)
- [Project Structure](#project-structure)
- [Development Workflow](#development-workflow)
- [Documentation](#documentation)
- [License](#license)

---

## Overview

### What it does

1. **Patient Simulation:** Students interact with an AI-powered patient (via Claude) who presents with a realistic OTC scenario
2. **Template-Based Accuracy:** All clinical facts are embedded in YAML templates — the AI follows these, not its training data
3. **Structured Evaluation:** After the consultation, students receive:
   - Checklist-based assessment of history-taking and recommendations
   - LLM-assessed communication quality scores
   - The correct recommendation and rationale
   - A constructive summary of their performance

### Key Features

- **Text-based chat interface** (voice integration planned for later)
- **3 scenario difficulties:** Beginner (simple headache) → Intermediate (drug interaction) → Advanced (red flag referral)
- **Australian-specific:** Complies with PBA guidelines, uses AMH/eTG references, follows Australian drug scheduling
- **Invite code access control** with token-based auth (24-hour sessions)
- **Flag system** for reporting medically inaccurate AI responses

---

## Architecture

### High-Level Design

```
┌─────────────┐         ┌──────────────┐         ┌─────────────────┐
│   Student   │◄───────►│   Frontend   │◄───────►│    Backend      │
│  (Browser)  │         │ React + Vite │         │    FastAPI      │
└─────────────┘         └──────────────┘         └─────────────────┘
                                                          │
                        ┌─────────────────────────────────┼─────────────┐
                        │                                 │             │
                   ┌────▼────┐                      ┌─────▼─────┐ ┌────▼────┐
                   │ SQLite  │                      │ Templates │ │ Claude  │
                   │Database │                      │   (YAML)  │ │   API   │
                   └─────────┘                      └───────────┘ └─────────┘
```

### Core Principles

1. **Template-Based Clinical Truth**
   All medical facts (symptoms, drug interactions, correct recommendations) are defined in YAML templates. The LLM simulates personality and conversation flow, but does NOT determine clinical correctness.

2. **Modality-Agnostic Core**
   The backend services work with text messages regardless of input modality. Voice (STT/TTS) can be added later via an adapter pattern without changing core logic.

3. **Separation of Simulation and Evaluation**
   Patient simulation and post-session evaluation are distinct LLM calls. The patient never sees the evaluation rubric, preventing it from "teaching to the test."

4. **No RAG for MVP**
   All clinical information is embedded directly in scenario templates. Integration with AMH/eTG databases (RAG) is deferred until template-embedded knowledge becomes insufficient.

---

## Tech Stack

### Backend
- **Python 3.12** with **FastAPI** (async web framework)
- **SQLite** (zero-config database, sufficient for beta scale)
- **Anthropic Claude** (`claude-sonnet-4-20250514`) for patient simulation and evaluation
- **aiosqlite** for async database access
- **SlowAPI** for rate limiting
- **PyYAML** for template parsing

### Frontend
- **React 18** with **TypeScript**
- **Vite** (build tool and dev server)
- **Tailwind CSS** (utility-first styling)
- **React Router** (client-side routing)

### Deployment (Production)
- **Docker** + **Docker Compose** for containerization
- **Caddy** reverse proxy with automatic HTTPS
- VPS hosting (Hetzner, DigitalOcean, etc.)

---

## Getting Started

### Prerequisites

- **Docker** and **Docker Compose** installed
- **Anthropic API key** ([get one here](https://console.anthropic.com/))

### First-Time Setup

1. **Clone the repository**
   ```bash
   git clone https://github.com/bclews/pharmacy-tutor.git
   cd pharmacy-tutor
   ```

2. **Set up environment variables**
   ```bash
   cp .env.example .env
   ```

   Edit `.env` and add your credentials:
   ```bash
   ANTHROPIC_API_KEY=sk-ant-...
   INVITE_CODES=beta1,beta2,beta3
   ```

3. **Start the development environment**
   ```bash
   docker compose up
   ```

   This will:
   - Build both backend and frontend containers
   - Start the backend on `http://localhost:8000`
   - Start the frontend dev server on `http://localhost:5173`
   - Set up hot-reload for both services

4. **Verify the backend is running**
   ```bash
   curl http://localhost:8000/api/health
   # Should return: {"status":"ok"}
   ```

5. **Access the application**

   Open your browser to `http://localhost:5173`

   Enter one of your invite codes (e.g., `beta1`) to access the app.

### macOS Docker Desktop Note

If you see "mounts denied" errors on first run, add the project directory to Docker Desktop's file sharing list:
**Docker → Preferences → Resources → File Sharing**

---

## Running Tests

### Backend Tests (Python/pytest)

The backend has comprehensive test coverage for auth, database, scenarios, sessions, and evaluation.

**Run all backend tests:**
```bash
docker compose exec backend pytest
```

**Run a specific test file:**
```bash
docker compose exec backend pytest tests/test_auth.py
```

**Run with verbose output:**
```bash
docker compose exec backend pytest -v
```

**Run tests with coverage:**
```bash
docker compose exec backend pytest --cov=app --cov-report=term-missing
```

### Frontend Tests

Frontend tests are not yet implemented (planned for post-MVP).

### Manual Testing

The `prompts/test_harness.py` script allows manual testing of the patient simulation and evaluation prompts outside the web interface:

```bash
cd prompts
python test_harness.py
```

---

## Project Structure

```
pharmacy-tutor/
├── backend/
│   ├── Dockerfile                  # Backend container definition
│   ├── requirements.txt            # Python dependencies (pinned)
│   ├── app/
│   │   ├── main.py                 # FastAPI app, routes, startup
│   │   ├── config.py               # Settings from environment variables
│   │   ├── database.py             # SQLite schema and data access
│   │   ├── auth.py                 # Invite code verification, token auth
│   │   ├── scenarios.py            # Template loading and scenario list
│   │   ├── simulation.py           # Patient simulation service (LLM)
│   │   ├── evaluation.py           # Post-session evaluation service (LLM)
│   │   └── flags.py                # Flag submission for inaccurate responses
│   └── tests/                      # Pytest test suite
│       ├── test_auth.py
│       ├── test_database.py
│       ├── test_scenarios.py
│       ├── test_sessions.py
│       └── test_evaluation.py
│
├── frontend/
│   ├── Dockerfile                  # Frontend container definition
│   ├── package.json                # Node dependencies
│   ├── vite.config.ts              # Vite config (includes /api proxy)
│   ├── tailwind.config.js          # Tailwind CSS config
│   └── src/
│       ├── App.tsx                 # React Router with 4 routes
│       ├── main.tsx                # React entry point
│       ├── pages/
│       │   ├── EntryPage.tsx       # Invite code entry
│       │   ├── ScenariosPage.tsx   # Scenario selection
│       │   ├── ChatPage.tsx        # Patient conversation (SSE streaming)
│       │   └── FeedbackPage.tsx    # Post-session evaluation display
│       └── components/             # Reusable UI components
│
├── templates/                      # YAML scenario templates (clinical source of truth)
│   ├── PAIN-001-SIMPLE.yaml        # Beginner: simple tension headache
│   ├── PAIN-002-WARFARIN.yaml      # Intermediate: NSAID/warfarin interaction
│   └── PAIN-003-REDFLAG.yaml       # Advanced: red flag referral
│
├── prompts/                        # LLM prompt templates and test harness
│   └── test_harness.py             # Manual prompt testing script
│
├── data/                           # SQLite database (gitignored)
│   └── pharmacy_tutor.db           # Created on first run
│
├── documentation/
│   ├── ideation/                   # Original design documents
│   ├── review/                     # Critical review of ideation
│   ├── mvp_requirements.md         # Authoritative MVP specification
│   └── implementation_plan.md      # Ordered build plan (Steps 1-13)
│
├── docker-compose.yml              # Development environment orchestration
├── Dockerfile.prod                 # Multi-stage production build
├── .env.example                    # Environment variable template
├── CLAUDE.md                       # AI assistant project instructions
└── README.md                       # This file
```

---

## Development Workflow

### Daily Development

1. **Start the environment**
   ```bash
   docker compose up
   ```

2. **Make changes**
   - Backend: Edit files in `backend/app/` — changes auto-reload
   - Frontend: Edit files in `frontend/src/` — Vite hot-reloads automatically
   - Templates: Edit YAML files in `templates/` — restart backend to reload

3. **Run tests after changes**
   ```bash
   docker compose exec backend pytest
   ```

4. **View logs**
   ```bash
   # All services
   docker compose logs -f

   # Backend only
   docker compose logs -f backend

   # Frontend only
   docker compose logs -f frontend
   ```

### Common Tasks

**Reset the database:**
```bash
rm data/pharmacy_tutor.db
docker compose restart backend
```

**Rebuild containers after dependency changes:**
```bash
docker compose down
docker compose build
docker compose up
```

**Access the backend container shell:**
```bash
docker compose exec backend sh
```

**Access the frontend container shell:**
```bash
docker compose exec frontend sh
```

---

## Documentation

- **[CLAUDE.md](./CLAUDE.md)** — Project overview and development principles (for AI assistants and new developers)
- **[documentation/mvp_requirements.md](./documentation/mvp_requirements.md)** — Authoritative MVP specification
- **[documentation/implementation_plan.md](./documentation/implementation_plan.md)** — Ordered build plan with acceptance criteria (Steps 1-13)
- **[documentation/ideation/](./documentation/ideation/)** — Original brainstorming and design documents
- **[documentation/review/](./documentation/review/)** — Critical review of ideation material

---

## API Endpoints

### Public Endpoints
- `GET /api/health` — Health check (no auth required)
- `POST /api/auth/verify` — Verify invite code, receive auth token

### Authenticated Endpoints
All require `Authorization: Bearer <token>` header:

- `GET /api/scenarios` — List available scenarios
- `POST /api/sessions` — Create a new patient session
- `GET /api/sessions/:id` — Get session state
- `POST /api/sessions/:id/message` — Send message, receive streaming response (SSE)
- `POST /api/sessions/:id/end` — End session and trigger evaluation
- `GET /api/sessions/:id/feedback` — Get evaluation results
- `POST /api/sessions/:id/flag` — Flag a patient response as inaccurate

---

## Contributing

This is currently a solo project for beta validation. Contributions are not being accepted at this time, but feel free to fork the project for your own use.

If you find a bug or have a suggestion, please open an issue.

---

## License

**Proprietary** — All rights reserved.

This software is not open source. The code is shared for review and collaboration purposes only. No license is granted for use, modification, or distribution without explicit written permission.

---

## Contact

**Project Owner:** Ben Lewis
**Purpose:** Pharmacy student education and assessment
**Target Market:** Australian universities and pharmacy students

For access or inquiries, please contact the project owner.
