# MVP Requirements: Pharmacy Tutor

## 1. Purpose

Build a working text-based AI patient simulator that pharmacy students can use to practise OTC counselling and receive structured feedback. This MVP is a **conversation starter** — something to demo to students and educators, collect feedback, and validate the core concept before investing further.

**Success criteria:** A student can select a scenario, have a realistic counselling conversation with an AI patient, and receive checklist-based feedback identifying what they asked, what they missed, and any critical errors.

---

## 2. What This MVP Is (and Isn't)

### Is

- A text chat with an AI-simulated pharmacy patient
- 3 pre-built OTC scenarios at varying difficulty levels
- Post-session checklist evaluation (did the student ask X, counsel on Y)
- A flag button for reporting inaccurate AI responses
- Invite-code access for beta testers (no user accounts)

### Is Not

- A validated assessment tool (no marks, no pass/fail)
- A production system (no auth, no payments, no analytics)
- Voice-enabled
- A replacement for human-supervised practice

---

## 3. User Flow

```
1. Student opens the app
2. Enters an invite code (simple text input, validated against a list)
3. Server returns a session token; frontend stores it in memory (not localStorage — cleared on tab close)
4. Sees a scenario selection screen (3 scenarios with title, brief description, difficulty tag)
5. Selects a scenario
6. Chat interface opens — AI patient presents with an opening statement
7. Student and patient exchange messages (free text, streamed via SSE)
8. Student clicks "End Consultation" when done (or after a server-enforced maximum of 20 exchanges)
9. System runs post-session evaluation over the full transcript
10. Feedback screen displays:
    - Checklist: which essential questions were asked (tick/cross)
    - Checklist: which counselling points were covered (tick/cross)
    - Critical errors (if any)
    - The correct recommendation (revealed after session)
    - Option to flag any response as inaccurate
11. Student can return to scenario selection to try another
```

---

## 4. Tech Stack

| Component | Choice | Rationale |
|---|---|---|
| **Backend** | Python 3.12 + FastAPI | Async, good LLM library support, team already planned for it |
| **Frontend** | React 18 + Vite + Tailwind CSS | Lightweight SPA — no SSR/SSG complexity for a chat UI. Vite gives fast HMR in dev. |
| **Database** | SQLite | Zero config, no separate service, sufficient for beta. Migrate to PostgreSQL when needed |
| **LLM** | Anthropic Claude (claude-sonnet-4-20250514) | Strong instruction-following, good at maintaining character, good safety properties |
| **Local dev** | Docker Compose | One command (`docker compose up`) to run the full stack locally |
| **Production deploy** | VPS (e.g. Hetzner, DigitalOcean) | Full SSH access, simple Docker deployment, SQLite just works on disk. Same image as local dev. |
| **Monorepo** | Single repo, `frontend/` and `backend/` directories | Simple, one repo to manage |

### Key technical decisions

- **React + Vite, not Next.js.** The frontend is 4 pages (invite code, scenario select, chat, feedback). No SSR, no SEO, no server components needed. Vite gives a fast dev server with HMR and produces a static build that FastAPI serves directly. One less framework to reason about.
- **Single deployment target.** In production, FastAPI serves the Vite build output as static files alongside the API. No CORS, no separate frontend hosting, one URL.
- **Docker Compose for local development.** Two services in dev (Vite dev server with HMR + FastAPI with hot reload). Single Dockerfile for production that builds the frontend and bundles it into the backend image.
- **REST API, not WebSockets.** Simpler to build and debug. Each student message is a POST request; the response is the patient's reply. **Use server-sent events (SSE) for streaming the LLM response to the frontend.** LLM responses take 2-4 seconds — without streaming, students stare at a blank screen after every message, which feels broken (especially on mobile). SSE is low effort with FastAPI's `StreamingResponse` and the Anthropic SDK's streaming mode.
- **Single LLM call per student message** for patient simulation. No real-time evaluation during the conversation — evaluation happens once after the session ends.
- **Retry with backoff for LLM API calls.** The Anthropic API can return 429 (rate limit), 500 (server error), or 529 (overloaded). Retry transient errors up to 3 times with exponential backoff (1s, 2s, 4s). Show a "The patient is thinking..." message to the student rather than an error during retries.
- **Model version pinning.** We pin to `claude-sonnet-4-20250514`. When Anthropic deprecates this version, update the pinned version and re-test the 3 scenarios manually before deploying.
- **Templates stored as YAML files** in the repo. No database table for templates at MVP scale (3 templates). Read from disk at startup.
- **Pre-generated patient personas.** Rather than making an LLM call at session start to generate a persona, pre-generate 3-5 personas per template during authoring and randomly select one at session start. This eliminates session creation latency and saves one LLM call per session.
- **Session state: SQLite is the source of truth.** Read from SQLite on every request, write back after every exchange. No in-memory session cache. At 20-50 users the overhead is negligible, and this gives crash recovery for free — if the container restarts during a deployment, active sessions survive in the database.
- **Invite codes** are stored in the `invite_codes` database table. The `INVITE_CODES` environment variable seeds the table on first run only. No admin UI to manage them.

---

## 5. Architecture

```
┌──────────────────────────────────────────────┐
│              FastAPI Application              │
│                                              │
│  ┌────────────────────────────────────────┐  │
│  │  Static Files (Vite build output)      │  │
│  │  (scenario select, chat UI, feedback)  │  │
│  └────────────────────────────────────────┘  │
│                                              │
│  ┌───────────┐  ┌────────────────┐           │
│  │  Session   │  │   Scenario     │           │
│  │  Manager   │  │   Service      │           │
│  └─────┬─────┘  └───────┬────────┘           │
│        │                │                    │
│  ┌─────▼────────────────▼────────┐           │
│  │    Patient Simulation Service  │           │
│  │    (LLM prompt + template)     │           │
│  └─────────────┬─────────────────┘           │
│                │                             │
│  ┌─────────────▼─────────────────┐           │
│  │    Evaluation Service          │           │
│  │    (post-session checklist)    │           │
│  └───────────────────────────────┘           │
│                                              │
│  ┌───────────────────────────────┐           │
│  │    SQLite (sessions, flags)    │           │
│  └───────────────────────────────┘           │
│                                              │
│  ┌───────────────────────────────┐           │
│  │    YAML Templates (on disk)    │           │
│  └───────────────────────────────┘           │
└──────────────────────────────────────────────┘
               │
               ▼
       Anthropic Claude API
```

### Docker Compose setup

**Development** (`docker compose up`):

```yaml
services:
  backend:
    build: ./backend
    ports: ["8000:8000"]
    volumes:
      - ./backend:/app          # Hot reload via uvicorn --reload
      - ./data:/data            # SQLite database persists here
      - ./templates:/templates  # YAML scenario templates
    environment:
      - ANTHROPIC_API_KEY=${ANTHROPIC_API_KEY}

  frontend:
    build: ./frontend
    ports: ["5173:5173"]
    volumes:
      - ./frontend:/app         # HMR via Vite dev server
      - /app/node_modules       # Prevent overwriting container's node_modules
    environment:
      - VITE_API_URL=http://localhost:8000
```

- Frontend dev server proxies `/api` requests to the backend container
- Both services hot-reload on file changes
- SQLite database and templates are volume-mounted for persistence

**Production** (single Dockerfile):

- Multi-stage build: Node stage builds the Vite frontend, Python stage copies the static output and runs FastAPI
- FastAPI serves the built frontend at `/` and the API at `/api`
- One container, one port, one deploy

### Backend services

**Session Manager**
- Creates a session (generates session ID, loads template, builds initial system prompt)
- Accepts student messages, appends to transcript, calls Patient Simulation Service
- Enforces max exchange limit (20 exchanges)
- Triggers evaluation when session ends

**Scenario Service**
- Loads thin YAML templates from disk at startup
- Each template includes 3-5 pre-generated patient personas (authored alongside the template, not generated at runtime)
- At session start, randomly selects a persona and builds the full patient simulation prompt from template + persona
- Returns scenario list for the selection screen

**Patient Simulation Service**
- Manages the LLM conversation for patient roleplay
- System prompt = expanded template (patient persona + medical facts + disclosure rules + safety catches)
- Sends full conversation history with each request (stateless LLM calls)
- Does NOT evaluate during the conversation

**Evaluation Service**
- Takes the full session transcript + thin template as input
- Makes a single LLM call to assess the transcript against the template's checklist
- Returns structured JSON: essential questions asked (yes/no each), counselling points covered (yes/no each), critical failures triggered (yes/no each), correct recommendation
- This is a separate LLM call from the patient simulation — different system prompt, different purpose

---

## 6. Scenario Templates

Templates use the "thin template" approach: author pedagogical decisions, not medical knowledge. YAML format, ~60 lines each.

### Template schema

```yaml
id: string                    # Unique identifier (e.g., PAIN-001-SIMPLE)
version: integer
status: draft | approved

# Pedagogical intent
title: string                 # Display name for scenario selection
description: string           # 1-2 sentence description shown to student
difficulty: beginner | intermediate | advanced
therapeutic_area: string
key_learning_point: string    # What this scenario tests

# Clinical setup
condition: string
duration: string
severity: string
red_flags: list | "none"

patient_medications:          # List of current medications (empty for healthy patients)
  - drug: string
    indication: string

correct_recommendation: string
contraindicated: list         # Products to never recommend for this patient
referral_required: boolean
referral_reason: string       # If referral_required is true

# Demographic constraints
age_range: [min, max]
allowed_genders: list

# Pedagogical rules
patient_disclosure:
  volunteers: list            # What the patient says upfront
  withholds_until_asked: list # What the patient only reveals if asked

essential_questions:
  - topic: string
    critical: boolean         # If true, missing this is a critical failure
    rationale: string         # Why this question matters (for feedback)

required_counselling:
  - string                    # Topic-level description

critical_failures:
  - string                    # Conditions that represent dangerous errors

safety_catches:
  - trigger: string           # What the student does wrong
    patient_response: string  # How the patient reacts to protect themselves
```

### MVP scenarios

**Scenario 1: Simple Headache (Beginner)**
- Healthy adult, tension headache, no medications, no complications
- Tests: basic history-taking (WWHAM-style), appropriate OTC recommendation, standard counselling
- Correct recommendation: Paracetamol or ibuprofen

**Scenario 2: Headache + Warfarin Interaction (Intermediate)**
- Elderly patient on warfarin, tension headache
- Tests: medication history-taking, identifying drug interaction, safe alternative
- Correct recommendation: Paracetamol (NSAIDs contraindicated)
- Key safety catch: patient reveals warfarin if student recommends NSAID without asking about medications

**Scenario 3: Red Flag Referral (Advanced)**
- Patient presenting with symptoms requiring GP referral (e.g., severe persistent headache with neurological symptoms)
- Tests: recognising red flag symptoms, appropriate referral, not recommending OTC treatment for serious conditions
- Correct recommendation: Refer to GP/emergency

---

## 7. API Design

### Authentication flow

1. Student submits invite code via `POST /api/auth/verify`
2. Server validates the code, returns a short-lived opaque session token (random 256-bit hex string, stored in a `tokens` table with expiry)
3. All subsequent API calls require this token in the `Authorization: Bearer <token>` header
4. Token expires after 24 hours. Student re-enters invite code to get a new one.

This keeps the invite code out of subsequent requests (it is only sent once) and provides a revocation point.

### Endpoints

```
POST   /api/auth/verify          # Verify invite code, return session token
GET    /api/scenarios             # List available scenarios (requires token)
POST   /api/sessions              # Start a new session (requires token)
GET    /api/sessions/:id          # Get session state — transcript only, no internal fields (requires token)
POST   /api/sessions/:id/message  # Send a student message, get patient reply (requires token)
POST   /api/sessions/:id/end      # End session, trigger evaluation (requires token)
GET    /api/sessions/:id/feedback  # Get evaluation results — only available after session ends (requires token)
POST   /api/sessions/:id/flag     # Flag a specific message as inaccurate (requires token)
```

### Key request/response shapes

**POST /api/auth/verify**
```json
// Request
{ "invite_code": "abc123" }

// Response
{
  "token": "a1b2c3...",
  "expires_at": "2025-06-15T12:00:00Z"
}
```

**POST /api/sessions**
```json
// Request (Authorization: Bearer <token>)
{ "scenario_id": "PAIN-002-WARFARIN" }

// Response
{
  "session_id": "uuid",
  "patient_greeting": "Hi there, I was hoping you could help me...",
  "scenario": { "title": "...", "difficulty": "..." }
}
```

**POST /api/sessions/:id/message**
```json
// Request (Authorization: Bearer <token>)
{ "message": "Can you tell me about any medications you're currently taking?" }

// Response (SSE stream)
{
  "patient_message": "Oh yes, I take warfarin every day for my heart.",
  "exchange_count": 5,
  "max_exchanges": 20
}
```

**GET /api/sessions/:id/feedback**
```json
// Only available when session status is "evaluated"
{
  "essential_questions": [
    { "topic": "Current medications", "asked": true, "critical": true },
    { "topic": "Medical conditions", "asked": true, "critical": false },
    { "topic": "Allergies", "asked": false, "critical": false }
  ],
  "counselling_points": [
    { "topic": "Paracetamol dose and frequency", "covered": true },
    { "topic": "Maximum daily dose warning", "covered": false }
  ],
  "critical_failures": [
    { "description": "Recommending NSAID without identifying warfarin", "triggered": false }
  ],
  "correct_recommendation": "Paracetamol (500mg, 1-2 tablets every 4-6 hours, max 4g/day)",
  "summary": "You correctly identified the warfarin interaction and recommended paracetamol. You missed counselling on the maximum daily dose."
}
```

### API security rules

- **`GET /api/sessions/:id`** returns only: `session_id`, `scenario_id`, `status`, `transcript`, `exchange_count`. It NEVER returns `patient_prompt`, `evaluation`, or any internal fields.
- **`GET /api/sessions/:id/feedback`** returns 404 if the session status is not `evaluated`. This prevents early access to the correct recommendation.
- **`POST /api/sessions/:id/message`** returns 400 if the session status is not `active`. Once a session is ended, no further messages can be sent.
- **Session IDs** are UUIDv4 (cryptographically random, 122 bits of entropy).

---

## 8. Data Model (SQLite)

Four tables.

```sql
CREATE TABLE sessions (
    id TEXT PRIMARY KEY,              -- UUIDv4
    scenario_id TEXT NOT NULL,         -- Template ID (e.g., PAIN-002-WARFARIN)
    persona_id TEXT NOT NULL,          -- Which pre-generated persona was used
    token_id TEXT NOT NULL REFERENCES tokens(id),  -- Which auth token created this session
    transcript TEXT NOT NULL,          -- JSON array of {role, content, timestamp}
    status TEXT NOT NULL DEFAULT 'active',  -- active | completed | evaluated
    evaluation TEXT,                   -- JSON evaluation result (null until evaluated)
    created_at TEXT NOT NULL,
    completed_at TEXT
);
-- NOTE: patient_prompt is deliberately NOT stored here. The expanded simulation
-- prompt contains the answer key (correct answers, disclosure rules, safety catches).
-- Storing it in the database creates a leak risk. For debugging, log prompts to a
-- separate log file that is not served by the application.

CREATE TABLE tokens (
    id TEXT PRIMARY KEY,              -- Random 256-bit hex string
    invite_code TEXT NOT NULL,         -- Which invite code was used to create this token
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL           -- 24-hour expiry
);

CREATE TABLE flags (
    id TEXT PRIMARY KEY,
    session_id TEXT NOT NULL REFERENCES sessions(id),
    message_index INTEGER NOT NULL,    -- Which message in the transcript
    comment TEXT,                       -- Optional student comment (max 500 chars, HTML stripped)
    created_at TEXT NOT NULL
);

CREATE TABLE invite_codes (
    code TEXT PRIMARY KEY,
    label TEXT,                         -- Optional label (e.g., "beta-group-1")
    active INTEGER NOT NULL DEFAULT 1
);
```

---

## 9. Frontend Requirements

### Pages

1. **Entry page** — Invite code input. Single text field + "Enter" button. On success, stores the returned auth token in memory (not localStorage — cleared on tab close).
2. **Scenario selection** — Cards for each scenario showing title, description, difficulty badge. Click to start.
3. **Chat interface** — Message list (alternating student/patient), text input at bottom, "End Consultation" button in header. Show exchange count (e.g., "5 of 20"). Patient messages should stream in or appear with a brief typing indicator for realism.
4. **Feedback page** — Checklist display with tick/cross icons. Critical failures highlighted in red. Correct recommendation revealed. Summary text. "Flag a response" option. "Try another scenario" button.

### Design principles

- Mobile-responsive from the start (students will use phones)
- Clean, professional appearance (this will be shown to university educators)
- No complex state management library — React state + context is sufficient
- Accessible (semantic HTML, keyboard navigation, sufficient contrast)
- React Router for client-side routing (4 routes — no server-side routing needed)

---

## 10. LLM Prompts

Two distinct prompts, used in separate LLM calls. Never mixed.

### Patient simulation prompt (per-session)

Built at session start by expanding the thin template. Structure:

```
You are a simulated pharmacy patient in an Australian pharmacy.

[Generated patient persona: name, age, occupation, backstory, personality, speech style]

You have come to the pharmacy because: [presenting complaint from template]

YOUR MEDICAL SITUATION (do not share unless asked):
- Condition: [from template]
- Current medications: [from template]
- [Other relevant history]

DISCLOSURE RULES:
- You volunteer: [from template.patient_disclosure.volunteers]
- You only share if directly asked: [from template.patient_disclosure.withholds_until_asked]

SAFETY CATCHES:
[from template.safety_catches — if student does X, respond with Y]

BEHAVIOUR RULES:
- Stay in character at all times
- Respond naturally as a real patient would — you don't use medical jargon
- If the student asks a question you wouldn't know the answer to, say so
- Never reveal that you are an AI or break character
- Keep responses concise (2-4 sentences typical)
- Use Australian English
```

### Evaluation prompt (post-session)

```
You are an evaluation assistant for a pharmacy counselling training system.

Below is a transcript of a counselling session between a pharmacy student and a simulated patient. Evaluate the student's performance against the following checklist.

SCENARIO TEMPLATE:
[Full thin template YAML]

TRANSCRIPT:
[Full conversation transcript]

Evaluate and return JSON in this exact format:
{
  "essential_questions": [
    {"topic": "...", "asked": true/false, "critical": true/false}
  ],
  "counselling_points": [
    {"topic": "...", "covered": true/false}
  ],
  "critical_failures": [
    {"description": "...", "triggered": true/false}
  ],
  "summary": "2-3 sentence plain-English summary of what the student did well and what they missed"
}

Rules:
- Assess semantic intent, not exact phrasing. If the student asked about medications in any reasonable way, mark it as asked.
- Be generous on phrasing but strict on whether the topic was actually addressed.
- For counselling points, the student must have provided the information, not just mentioned the topic.
- The summary should be constructive and specific.
```

---

## 11. Local Development

```bash
# Clone the repo
git clone <repo-url> && cd pharmacy-tutor

# Copy env file and add your Anthropic API key
cp .env.example .env

# Start everything
docker compose up
```

- Frontend: `http://localhost:5173` (Vite dev server with HMR)
- Backend API: `http://localhost:8000/api` (FastAPI with auto-reload)
- No Python/Node version management needed — Docker handles it

### .env.example

```
ANTHROPIC_API_KEY=sk-ant-...
INVITE_CODES=beta1,beta2,beta3    # Seeds the invite_codes DB table on first run only
```

**Important:** `.env` must be in `.gitignore`. Never commit secrets to the repo.

---

## 12. Production Deployment (VPS)

A single cheap VPS running the same Docker image you develop with locally.

### Server setup (one-time)

- Provision a small VPS (e.g. Hetzner CX22: 2 vCPU, 4GB RAM, ~$4/month)
- Install Docker
- Set up Caddy as a reverse proxy (automatic HTTPS via Let's Encrypt)
- Pull and run the production Docker image

### Deployment flow

```
1. Build the production Docker image (multi-stage: Vite build → FastAPI)
2. Push to a container registry (GitHub Container Registry, free for public repos)
3. SSH into the VPS, pull the new image, restart the container
```

This can be automated later with a simple GitHub Action, but manual deploy is fine for beta.

### Production architecture

```
Internet → Caddy (HTTPS + reverse proxy) → Docker container (FastAPI on port 8000)
                                              ├── API at /api
                                              ├── Static frontend at /
                                              └── SQLite database on disk
```

### Backups

- Daily cron job copies the SQLite database file off the VPS (e.g., `scp` to another machine or upload to an S3-compatible bucket)
- SQLite on a single VPS is a single point of failure — session data is not critical, but invite codes and flags would be annoying to lose
- 10 minutes of setup, protects against disk failure

### Environment

- Environment variables via `.env` file on the VPS: `ANTHROPIC_API_KEY`, `INVITE_CODES`
- `.env` must be in `.gitignore` — never commit secrets to the repo
- SQLite database stored in a Docker volume (persists across container restarts)
- Set a spending limit on the Anthropic API key via the Anthropic dashboard to cap exposure if the key leaks
- Health check endpoint at `/api/health`

### Cost estimate (beta with ~20-50 users)

| Item | Estimated monthly cost |
|---|---|
| VPS (Hetzner CX22 or DigitalOcean basic) | $4-6 |
| Anthropic API (~200 sessions/month) | $30-60 |
| Domain name | $12/year |
| **Total** | **~$35-65/month** |

---

## 13. Security

Even for a beta, this system makes paid API calls on every interaction and contains sensitive educational content (answer keys). Security is not deferred — these are MVP requirements.

### Rate limiting

| Endpoint | Limit | Rationale |
|---|---|---|
| `POST /api/auth/verify` | 5 requests per IP per minute | Prevents invite code brute-forcing |
| `POST /api/sessions` | 3 requests per token per minute | Prevents session spam |
| `POST /api/sessions/:id/message` | 1 request per session per 3 seconds | Prevents rapid-fire LLM calls that burn API budget |
| `POST /api/sessions/:id/flag` | 5 flags per session total | Prevents flag spam |

Use a simple in-memory rate limiter (e.g., `slowapi` for FastAPI). No need for Redis at this scale.

### Input validation

| Field | Constraint |
|---|---|
| Invite code | Max 50 characters, alphanumeric only |
| Student message | Max 500 characters (a pharmacy consultation message doesn't need more) |
| Flag comment | Max 500 characters, HTML tags stripped |
| Scenario ID | Must match a known template ID |
| Session ID | Must be valid UUIDv4 format |

Reject invalid input with a 400 response. Do not echo back the invalid input in error messages (prevents reflected XSS).

### Prompt injection defence

Prompt injection cannot be fully prevented. The mitigations are layered:

1. **Input screening:** Reject messages containing known injection phrases ("system prompt", "ignore previous instructions", "you are an AI", "reveal your instructions", etc.). This raises the bar without claiming to solve the problem.
2. **Max message length:** 500 characters. Limits the surface area for injection payloads.
3. **Session immutability:** Once ended, a session cannot accept further messages. This prevents end-then-continue attacks to access evaluation results while still chatting.
4. **Separate prompts:** Simulation and evaluation use different LLM calls with different system prompts. Compromising the patient persona does not reveal the evaluation rubric.
5. **Acceptance:** This is a learning tool, not a formal assessment. If a student extracts the answer key via prompt injection, they only cheat themselves. Document this assumption explicitly in user-facing materials.

### Production hardening

- **Disable FastAPI debug mode** in production (`debug=False`). Debug mode exposes stack traces with file paths, config values, and potentially environment variables.
- **Restrictive CORS policy.** Even though same-origin serving makes CORS unnecessary, set an explicit `allow_origins` list matching only the production domain. Defence in depth.
- **Static files path isolation.** Verify at startup that the static files mount point does not overlap with the data directory. Prevents accidental exposure of the SQLite database as a downloadable file.
- **Dependency pinning.** Use `requirements.txt` with pinned versions (backend) and `package-lock.json` (frontend). Run `pip audit` / `npm audit` before deployments.
- **Cookie security.** If session tokens are stored in cookies (rather than Authorization headers), set `Secure; HttpOnly; SameSite=Strict`.

### Logging policy

Log:
- All auth verify attempts (code used, IP, success/failure)
- Session creation and completion events
- Flag submissions
- LLM API errors and retries
- Rate limit violations

Do NOT log:
- The expanded patient prompt (contains answer keys)
- Full student message content (potential PII)
- The Anthropic API key
- Full LLM responses

---

## 14. Out of Scope

These are explicitly deferred. Do not build them.

- User accounts, authentication, or registration
- Voice/audio (STT/TTS)
- Real-time evaluation during conversation
- LLM-assessed communication quality scores
- RAG pipeline or external knowledge base
- WebSocket connections
- Admin dashboard or educator portal
- Analytics or usage tracking (beyond what's in SQLite)
- Payments or subscription management
- Mobile app
- Multi-language support
- Scenario creation UI (templates are hand-authored YAML)
- Automated testing of template expansions (do this manually for 3 templates)

---

## 15. Risks and Mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| LLM breaks character or reveals system prompt | Medium | Separate simulation and evaluation prompts. Enforce max message length (500 chars). Reject messages containing known injection phrases ("system prompt", "ignore previous instructions", etc.). Accept that prompt injection cannot be fully prevented — the real mitigation is that this is a learning tool, not a formal assessment. If a student games the system, they only cheat themselves. |
| LLM generates medically inaccurate information | Low (for common OTC) | Correct answer is pinned in template. Safety catches handle dangerous recommendations. Flag button lets testers report issues. |
| Evaluation checklist is unreliable | Medium | Keep it binary (asked/didn't ask). Validate against manual review of transcripts during beta. |
| Students game the checklist | Low (for beta) | Not a concern at beta stage. Address if the tool moves toward formal assessment. |
| API costs spike from abuse | Low | 20 exchanges max per session. Rate limiting on message endpoint (1 msg per 3s per session). Per-IP rate limiting on auth/verify (5 attempts/min). Anthropic API key spending limit set via dashboard. |
| VPS goes down without monitoring | Low | Use a simple uptime check (e.g. UptimeRobot free tier). VPS is always-on — no cold start issues. |

---

## 16. Definition of Done

The MVP is complete when:

1. `docker compose up` starts the full stack locally with no additional setup beyond an API key
2. A user can enter an invite code and access the app
3. Three scenarios are available and selectable
4. The AI patient maintains character, follows disclosure rules, and triggers safety catches
5. Sessions end after student clicks "End Consultation" or hits 20 exchanges
6. Post-session feedback displays a checklist with tick/cross for each item
7. Critical failures are clearly flagged
8. The correct recommendation is revealed after the session
9. The flag button works and stores flags in the database
10. The app is deployed and accessible via a public URL
11. The app works on mobile browsers
