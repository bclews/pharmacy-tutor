# CLAUDE.md

## Project Overview

Pharmacy Tutor is an AI-powered patient simulator for Australian pharmacy students. It provides realistic OTC (over-the-counter) counselling role-plays with structured evaluation against Pharmacy Board of Australia (PBA) competency standards.

**Status:** Paused at Step 10 of 13 (feedback page complete). Built as a learning exercise; not actively developed or deployed. See the disclaimer in README.md.

## Key Architecture Decisions

- **Template-based scenario system:** Fixed medical facts + constrained demographic variables + creative LLM generation for personality/backstory. Templates are the source of clinical truth — the LLM follows them, not its training data.
- **Modality-agnostic core:** Text-first MVP. Voice (STT/TTS) added later via adapter pattern. All core services work with text regardless of input modality.
- **Evaluation:** Checklist-based (objective, binary) for history-taking, counselling points, and critical failures, plus a short written summary. The checklist is the trusted signal; the summary is indicative only. (Note: a separate "communication quality" score was discussed in ideation but is not implemented — the evaluation output is the checklist plus the summary.)
- **No RAG for MVP:** All clinical information is embedded directly in scenario templates. RAG (AMH/eTG integration) deferred until template-embedded knowledge becomes insufficient.

## Tech Stack

- **Backend:** Python 3.12, FastAPI (async)
- **Frontend:** React 18 + Vite + Tailwind CSS (lightweight SPA — Next.js dropped as unnecessary for a chat UI with no SSR/SEO needs)
- **Database:** SQLite for MVP (zero config, sufficient for beta scale). Migrate to PostgreSQL when needed.
- **LLM Provider:** Anthropic Claude (claude-sonnet-4-20250514). Selected for strong instruction-following and character maintenance. Formal comparison with GPT-4o/Gemini deferred to post-MVP — informal testing showed Claude was the strongest fit for patient roleplay.
- **Deployment:** VPS (e.g. Hetzner, DigitalOcean) with Docker + Caddy reverse proxy

## Project Structure

```
backend/
  Dockerfile
  requirements.txt            # Pinned Python dependencies
  app/
    __init__.py
    main.py                   # FastAPI app, health check
    config.py                 # Settings from env vars
    database.py               # SQLite schema and connection
  tests/
frontend/
  Dockerfile
  package.json
  vite.config.ts              # Vite config with /api proxy to backend
  tailwind.config.js
  src/
    App.tsx                   # React Router with 4 routes
    main.tsx
    pages/                    # EntryPage, ScenariosPage, ChatPage, FeedbackPage
templates/                    # YAML scenario templates (from P1)
data/                         # SQLite database (gitignored, .gitkeep tracked)
documentation/
  ideation/                   # Original brainstorming and design
  review/                     # Critical review of ideation material
  mvp_requirements.md         # Authoritative MVP specification
  implementation_plan.md      # Ordered build plan with acceptance criteria
docker-compose.yml            # Dev environment: backend + frontend services
Dockerfile.prod               # Multi-stage production build
.env.example                  # Template for required env vars
```

## Domain Context

- **Australian-specific:** All scenarios must comply with PBA guidelines, use AMH/eTG as authoritative references, and reflect Australian drug scheduling (S2/S3/S4).
- **Target users:** Pharmacy students (years 1-4) and pharmacy educators at Australian universities.
- **Monetisation:** D2C student subscriptions (validation phase) → B2B university site licences (growth phase).

## Important Constraints

- Clinical accuracy is non-negotiable. If unsure about a medical fact (drug interaction, dosing, scheduling), flag it rather than guess.
- The system prompt / scenario template contains the correct answers. It must never be exposed to students.
- Evaluation claims should be "consistent and structured," not "objective" — the AI assessment methodology is not yet validated against human expert assessment.
- Templates reference AMH and eTG as sources. These are proprietary — licensing status is unresolved.

## Common Commands

```bash
# First-time setup
cp .env.example .env          # Then add your ANTHROPIC_API_KEY

# Start development environment
docker compose up              # Backend on :8000, frontend on :5173

# Health check
curl http://localhost:8000/api/health

# Frontend (via Vite proxy)
open http://localhost:5173
```

### macOS Docker Desktop note

If you see "mounts denied" errors on first run, add the project directory to Docker Desktop's file sharing list: Docker -> Preferences -> Resources -> File Sharing.

## Pull Request Standards

Every PR must include a comment explaining how to verify each acceptance criterion from `documentation/implementation_plan.md`. Include runnable commands wherever possible (e.g. pytest invocations, curl commands, short scripts). The goal is that a reviewer can copy-paste the commands and confirm the criteria are met without reading the implementation.

## Development Principles

- Start minimal. The MVP is a text chat with checklist-based feedback. No auth, no payments, no analytics, no voice.
- Prove the hard things first: Does the AI assessment agree with expert pharmacists? Will students actually use this? Can quality templates be created efficiently?
- Keep the template schema as simple as possible while maintaining clinical accuracy. The detailed TypeScript interfaces in `documentation/ideation/08_curated_templates.md` are aspirational — MVP templates should be much simpler.
- Separate patient simulation and evaluation into distinct LLM calls. The patient simulation prompt should not contain the evaluation rubric.
