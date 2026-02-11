# Implementation Plan: Pharmacy Tutor MVP

This document breaks the [MVP Requirements](./mvp_requirements.md) into ordered, testable work units. Each step builds on the last. The goal is a working vertical slice at every stage — never a pile of untested code.

**Estimated total effort:** 5-7 weeks (solo developer, part-time), depending on how long prompt iteration takes.

---

## Prerequisites

Before writing application code, complete these:

### P1. Template authoring (can overlap with Steps 1-3)

Author the 3 YAML scenario templates with pre-generated personas:

1. **Simple Headache (Beginner)** — healthy adult, tension headache, no complications
2. **Headache + Warfarin Interaction (Intermediate)** — elderly patient on warfarin
3. **Red Flag Referral (Advanced)** — symptoms requiring GP referral

Each template needs:
- The full YAML per the schema in the requirements doc (Section 6)
- 3-5 pre-generated patient personas (name, age, occupation, backstory, personality, speech style)
- Manually reviewed for clinical accuracy against AMH/eTG

**Why first:** Templates are the source of clinical truth. The patient simulation and evaluation services are built around them. If the template schema changes during authoring, it is cheaper to discover that before writing code that depends on it.

**Acceptance criteria:**
- [ ] 3 YAML files in `templates/` directory, valid YAML, conforming to the schema
- [ ] Each has 3-5 persona blocks
- [ ] Clinically reviewed (self-review is acceptable at this stage — formal pharmacist review happens during beta)

### P2. Prompt prototyping (can overlap with Steps 1-3)

Before building the services that use them, test the two LLM prompts manually using the Anthropic API console or a simple script:

1. **Patient simulation prompt:** Take a template + persona, construct the system prompt per Section 10, and have a conversation. Test:
   - Does the patient stay in character for 15-20 exchanges?
   - Do disclosure rules work (volunteers vs withholds)?
   - Do safety catches trigger correctly?
   - Can you extract the system prompt via obvious injection attempts?

2. **Evaluation prompt:** Take a transcript from (1) and run the evaluation prompt. Test:
   - Does the JSON output match the expected schema?
   - Are the yes/no assessments accurate against what actually happened?
   - Does the summary read well?

Do this for all 3 scenarios. Iterate on the prompts until they work reliably.

**Why first:** If the prompts don't work, nothing else matters. Prompt quality is the highest-risk element of the entire MVP. Discovering problems here — before building the services, API, and UI around them — saves enormous rework.

**Acceptance criteria:**
- [ ] Patient simulation prompt tested against all 3 scenarios, stays in character, follows rules
- [ ] Evaluation prompt tested against 3+ transcripts, produces accurate JSON output
- [ ] At least 2 prompt injection attempts tested per scenario (system prompt extraction, character breaking)
- [ ] Final prompt templates saved in `prompts/` directory (or alongside templates)

---

## Step 1: Project scaffolding

Set up the repo structure, Docker environment, and verify everything runs.

```
pharmacy-tutor/
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt          # Pinned versions
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py               # FastAPI app, health check, static file mount
│   │   ├── config.py             # Settings from env vars
│   │   └── database.py           # SQLite connection setup
│   └── tests/
├── frontend/
│   ├── Dockerfile
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.ts
│   ├── tailwind.config.js
│   └── src/
│       ├── App.tsx
│       ├── main.tsx
│       └── pages/                # Empty placeholder pages
├── templates/                    # YAML scenario templates (from P1)
├── data/                         # SQLite database (gitignored)
├── docker-compose.yml
├── Dockerfile.prod               # Multi-stage production build
├── .env.example
├── .gitignore                    # Includes .env, data/, node_modules/
└── CLAUDE.md
```

### What to build

- `docker-compose.yml` with backend and frontend services per requirements Section 5
- Backend: FastAPI app with a single `GET /api/health` endpoint returning `{"status": "ok"}`
- Frontend: Vite + React + Tailwind skeleton with React Router and 4 empty route placeholders
- `.gitignore` covering `.env`, `data/`, `node_modules/`, `__pycache__/`, `dist/`
- `.env.example` with `ANTHROPIC_API_KEY` and `INVITE_CODES`
- `requirements.txt` with pinned versions: `fastapi`, `uvicorn`, `anthropic`, `pyyaml`, `slowapi`
- `package.json` with: `react`, `react-dom`, `react-router-dom`, `tailwindcss`

### Acceptance criteria

- [ ] `docker compose up` starts both services without errors
- [ ] `curl http://localhost:8000/api/health` returns `{"status": "ok"}`
- [ ] `http://localhost:5173` shows the React app (blank page is fine)
- [ ] Frontend proxy to backend works (`http://localhost:5173/api/health` returns the health check)

---

## Step 2: Database and data layer

Create the SQLite schema and basic data access functions.

### What to build

- `app/database.py`: SQLite connection management using `aiosqlite` (async). Create tables on startup if they don't exist.
- All 4 tables per requirements Section 8: `sessions`, `tokens`, `flags`, `invite_codes`
- Seed `invite_codes` table from `INVITE_CODES` env var on first run (skip if table already has rows)
- Data access functions (not a full ORM — plain SQL with parameterized queries):
  - `create_session()`, `get_session()`, `update_session_transcript()`, `end_session()`, `set_evaluation()`
  - `create_token()`, `get_token()`, `delete_expired_tokens()`
  - `verify_invite_code()`
  - `create_flag()`, `get_flags_for_session()`, `count_flags_for_session()`

### Acceptance criteria

- [ ] Tables are created on app startup
- [ ] Invite codes are seeded from env var on first run, not on subsequent runs
- [ ] All data access functions work (tested via `pytest` with an in-memory SQLite database)
- [ ] Parameterized queries throughout (no string interpolation in SQL)

---

## Step 3: Auth flow

Implement invite code verification and token-based auth.

### What to build

- `POST /api/auth/verify` endpoint:
  - Accepts `{"invite_code": "..."}`, validates against `invite_codes` table
  - Rate limited: 5 requests per IP per minute
  - Input validation: max 50 chars, alphanumeric only
  - On success: generates a random 256-bit hex token, stores in `tokens` table with 24hr expiry, returns `{"token": "...", "expires_at": "..."}`
  - On failure: returns 401 with generic message (do not reveal whether code exists)
- Auth middleware (FastAPI dependency):
  - Extracts `Authorization: Bearer <token>` header
  - Validates token exists in `tokens` table and is not expired
  - Returns 401 if invalid/missing/expired
  - Makes token info available to route handlers
- Apply auth middleware to all `/api/*` endpoints except `/api/health` and `/api/auth/verify`

### Acceptance criteria

- [ ] Valid invite code returns a token
- [ ] Invalid invite code returns 401 (same error message for wrong code vs non-existent code)
- [ ] Token works as Bearer auth for subsequent requests
- [ ] Expired token returns 401
- [ ] Missing/malformed Authorization header returns 401
- [ ] Rate limiting works (6th request in a minute returns 429)
- [ ] Invite code input > 50 chars or with special characters returns 400

---

## Step 4: Scenario service

Load templates, select personas, build the scenario list endpoint.

### What to build

- `app/scenarios.py`: Load all YAML templates from `templates/` directory at startup. Parse and validate.
- `GET /api/scenarios` endpoint (requires auth):
  - Returns list of scenarios with `id`, `title`, `description`, `difficulty` only
  - Does NOT return clinical details, correct answers, or any internal fields
- Persona selection function: given a template ID, randomly select one of the pre-generated personas
- Prompt builder function: given a template + persona, construct the full patient simulation system prompt per requirements Section 10

### Acceptance criteria

- [ ] `GET /api/scenarios` returns 3 scenarios with correct metadata
- [ ] Scenario response does not contain correct_recommendation, essential_questions, safety_catches, or any answer-key data
- [ ] Prompt builder produces a well-formed system prompt from template + persona
- [ ] Invalid template ID is handled gracefully (used by session creation in Step 5)

---

## Step 5: Patient simulation (core)

This is the most important and complex step. The session lifecycle and LLM-powered patient conversation.

### What to build

- `POST /api/sessions` endpoint (requires auth):
  - Validates scenario_id against loaded templates
  - Creates a session (UUIDv4 ID), selects a random persona, builds the system prompt
  - Stores session in SQLite (status: `active`, empty transcript)
  - Makes an initial LLM call to generate the patient's opening statement (using the system prompt + a meta-instruction like "Introduce yourself to the pharmacy student as if you've just walked up to the counter")
  - Returns `session_id`, `patient_greeting`, scenario metadata
  - Rate limited: 3 per token per minute

- `GET /api/sessions/:id` endpoint (requires auth):
  - Returns only: `session_id`, `scenario_id`, `status`, `transcript`, `exchange_count`
  - Returns 404 if session doesn't exist or belongs to a different token

- `POST /api/sessions/:id/message` endpoint (requires auth):
  - Input validation: max 500 characters, reject known injection phrases
  - Returns 400 if session is not `active`
  - Appends student message to transcript
  - Calls Anthropic API with system prompt + full conversation history
  - **Streams the response via SSE** (FastAPI `StreamingResponse` + Anthropic streaming SDK)
  - Appends patient response to transcript, persists to SQLite
  - If exchange count reaches 20, auto-ends the session (set status to `completed`)
  - Retry on transient API errors: up to 3 attempts with 1s/2s/4s backoff
  - Rate limited: 1 per session per 3 seconds

- `POST /api/sessions/:id/end` endpoint (requires auth):
  - Sets session status to `completed`
  - Returns 400 if session is not `active`
  - Triggers evaluation asynchronously (or synchronously if simpler — see discussion below)

### Session state flow

```
active → completed (student ends or 20 exchanges) → evaluated (evaluation finishes)
```

Once `completed`, no more messages accepted. Once `evaluated`, feedback is available.

### SSE streaming detail

The `/message` endpoint returns `Content-Type: text/event-stream`. Events:

```
event: token
data: {"text": "Oh"}

event: token
data: {"text": " yes"}

event: token
data: {"text": ", I"}

...

event: done
data: {"patient_message": "Oh yes, I take warfarin...", "exchange_count": 5, "max_exchanges": 20}
```

The frontend accumulates tokens for display, then uses the `done` event for final state.

### Sync vs async evaluation

For the MVP, **synchronous evaluation is simpler**: when the student ends the session, the server runs the evaluation LLM call and returns the result. The student sees a "Generating feedback..." loading state for 5-10 seconds. This avoids polling, background workers, or task queues. The tradeoff is a slow response on the `/end` endpoint, which is acceptable — the student expects to wait for feedback.

If this proves too slow (>15 seconds), switch to: `/end` returns immediately with status `completed`, evaluation runs in a background `asyncio.create_task`, frontend polls `GET /api/sessions/:id` until status is `evaluated`, then fetches `/feedback`.

Start with synchronous. Switch only if needed.

### Acceptance criteria

- [ ] Can create a session and receive a patient greeting
- [ ] Can exchange messages with the AI patient
- [ ] Patient stays in character across 15+ exchanges
- [ ] Patient follows disclosure rules (volunteers vs withholds)
- [ ] Safety catches trigger correctly (e.g., patient reveals warfarin if NSAID recommended without asking about medications)
- [ ] Responses stream via SSE
- [ ] Session auto-ends at 20 exchanges
- [ ] Ended session rejects further messages (400)
- [ ] Rate limiting works
- [ ] Injection phrase rejection works
- [ ] API retry works on simulated transient error
- [ ] All tested against all 3 scenario templates

---

## Step 6: Evaluation service

Post-session checklist evaluation via a separate LLM call.

### What to build

- `app/evaluation.py`: Takes a full transcript + thin template YAML, constructs the evaluation prompt per requirements Section 10, calls the Anthropic API, parses the JSON response.
- Response parsing should handle:
  - Valid JSON extraction (the LLM may wrap JSON in markdown code blocks — strip those)
  - Schema validation (all expected fields present, correct types)
  - Retry once if JSON is malformed
- Store evaluation result as JSON in the `sessions.evaluation` column
- Set session status to `evaluated`

- `GET /api/sessions/:id/feedback` endpoint (requires auth):
  - Returns 404 if session status is not `evaluated`
  - Returns the evaluation JSON + `correct_recommendation` from the template
  - Does NOT return the raw evaluation prompt or template internals

### Acceptance criteria

- [ ] Evaluation runs after session ends
- [ ] Feedback endpoint returns structured checklist data matching the requirements schema
- [ ] Essential questions are assessed accurately (tested against known transcripts from P2)
- [ ] Counselling points are assessed accurately
- [ ] Critical failures are detected when they should be, not triggered when they shouldn't be
- [ ] Correct recommendation is revealed in the feedback
- [ ] Feedback is not accessible before the session is evaluated (404)
- [ ] Tested against all 3 scenarios with at least 2 transcripts each

---

## Step 7: Flag system

Simple — lowest-risk backend feature.

### What to build

- `POST /api/sessions/:id/flag` endpoint (requires auth):
  - Accepts `{"message_index": 3, "comment": "This response was medically inaccurate"}`
  - Input validation: `message_index` must be within transcript bounds, `comment` max 500 chars with HTML stripped
  - Rate limited: 5 flags per session total
  - Stores in `flags` table

### Acceptance criteria

- [ ] Can flag a message with a comment
- [ ] Can flag a message without a comment
- [ ] Invalid message_index returns 400
- [ ] 6th flag on the same session returns 429
- [ ] HTML in comment is stripped
- [ ] Comment > 500 chars returns 400

---

## Step 8: Frontend — Entry and scenario selection pages

Start the frontend. Build the first two pages against the working API.

### What to build

- **Entry page** (`/`):
  - Single text input for invite code, "Enter" button
  - Calls `POST /api/auth/verify`, stores returned token in React context (in memory, not localStorage)
  - Shows error message on invalid code
  - Redirects to `/scenarios` on success

- **Scenario selection page** (`/scenarios`):
  - Fetches `GET /api/scenarios` with Bearer token
  - Displays scenario cards with title, description, difficulty badge
  - Difficulty badge colour coding (green/amber/red for beginner/intermediate/advanced)
  - Click a card to start a session (`POST /api/sessions`), redirect to `/chat/:sessionId`
  - Redirects to `/` if no token in context

- **Auth context provider**:
  - React context holding the token
  - Wrapper component that redirects to `/` if token is missing
  - Passes token to all API calls via `Authorization` header

- **API client utility**:
  - Thin wrapper around `fetch` that adds the Bearer token header
  - Handles 401 responses by clearing token and redirecting to `/`

### Acceptance criteria

- [ ] Can enter a valid invite code and see the scenario list
- [ ] Invalid code shows an error (not a crash or blank screen)
- [ ] Scenarios display with correct title, description, difficulty
- [ ] Clicking a scenario creates a session and navigates to chat
- [ ] Refreshing the page (token lost) redirects to invite code entry
- [ ] Works on mobile viewport (responsive layout)

---

## Step 9: Frontend — Chat interface

The most complex frontend page. Streaming SSE, message list, exchange counter.

### What to build

- **Chat page** (`/chat/:sessionId`):
  - On mount: fetch session state via `GET /api/sessions/:id` to recover if page was refreshed mid-conversation
  - Display patient greeting as the first message
  - Message list: alternating student (right-aligned) and patient (left-aligned) bubbles
  - Text input at bottom with send button
  - "End Consultation" button in header
  - Exchange counter: "5 of 20"

- **SSE streaming**:
  - On message send: POST to `/api/sessions/:id/message` with `Accept: text/event-stream`
  - Show a typing indicator while tokens arrive
  - Accumulate streamed tokens and display as they arrive (character by character or chunk by chunk)
  - On `done` event: update exchange count, enable input again

- **End consultation flow**:
  - "End Consultation" button calls `POST /api/sessions/:id/end`
  - Show "Generating feedback..." loading state
  - On success, navigate to `/feedback/:sessionId`

- **Edge cases**:
  - Disable send button while waiting for patient response
  - Show exchange count; after 20, auto-navigate to feedback
  - Handle API errors gracefully (show toast/banner, don't crash)

### Acceptance criteria

- [ ] Patient greeting appears as the first message
- [ ] Can send messages and receive streamed responses
- [ ] Typing indicator shows while response streams
- [ ] Exchange counter updates correctly
- [ ] "End Consultation" triggers evaluation and navigates to feedback
- [ ] Auto-end at 20 exchanges works
- [ ] Input is disabled while waiting for response
- [ ] Page works on mobile (scrollable message list, input stays at bottom)
- [ ] Refreshing mid-conversation recovers the session state

---

## Step 10: Frontend — Feedback page

Display the evaluation results.

### What to build

- **Feedback page** (`/feedback/:sessionId`):
  - Fetches `GET /api/sessions/:id/feedback`
  - Displays:
    - Essential questions checklist (tick/cross icons, critical items highlighted)
    - Counselling points checklist (tick/cross)
    - Critical failures (highlighted in red if triggered, green if avoided)
    - Correct recommendation (revealed)
    - Summary text
  - "Flag a Response" section: dropdown to select a message from the transcript, optional comment, submit button
  - "Try Another Scenario" button (navigates to `/scenarios`)

### Acceptance criteria

- [ ] Checklist displays with correct tick/cross for each item
- [ ] Critical items are visually distinct from non-critical
- [ ] Critical failures that were triggered are clearly alarming (red)
- [ ] Correct recommendation is shown
- [ ] Summary text displays
- [ ] Flag submission works
- [ ] "Try Another Scenario" navigates back to scenario selection
- [ ] Works on mobile

---

## Step 11: Security hardening

Apply the security requirements from Section 13 of the requirements doc. Much of this is already built into earlier steps (auth, rate limiting, input validation), but this step catches everything else.

### What to build

- **Production FastAPI config**: `debug=False`, explicit `allow_origins` CORS list
- **Static files path isolation**: startup check that the static files directory and the data directory do not overlap
- **Dependency audit**: run `pip audit` and `npm audit`, fix any findings
- **Error handling**: ensure all error responses return generic messages (no stack traces, no internal paths, no echoed input)
- **Logging**: implement the logging policy from requirements Section 13:
  - Log: auth attempts, session events, flag submissions, LLM errors, rate limit violations
  - Do NOT log: patient prompts, full student messages, API keys, full LLM responses
- **Token cleanup**: periodic deletion of expired tokens (run on startup and hourly via background task)

### Acceptance criteria

- [ ] `debug=False` in production config
- [ ] CORS policy rejects requests from unknown origins
- [ ] Static files path does not serve the data directory
- [ ] `pip audit` and `npm audit` pass (or findings are documented as acceptable)
- [ ] API error responses do not leak internal details
- [ ] Logging works per policy (verify by inspecting logs during a test session)
- [ ] Expired tokens are cleaned up

---

## Step 12: Production deployment

Get it running on a VPS with HTTPS.

### What to build

- **Production Dockerfile** (multi-stage):
  - Stage 1: Node — `npm ci && npm run build` (produces `dist/`)
  - Stage 2: Python — copy `dist/` into static files directory, install Python deps, run uvicorn
- **Caddy config**: reverse proxy to FastAPI on port 8000, automatic HTTPS
- **VPS setup script or documented steps**:
  - Provision VPS (Hetzner CX22 or similar)
  - Install Docker + Caddy
  - Create `.env` on VPS with production API key and invite codes
  - Create Docker volume for SQLite persistence
  - Pull and run the production image
- **Backup cron**: daily SQLite copy off the VPS
- **Health check**: verify `/api/health` is accessible via HTTPS on the production domain
- **UptimeRobot** (or similar): set up free monitoring for the production URL

### Acceptance criteria

- [ ] Production Docker image builds successfully
- [ ] Image runs locally and serves both frontend and API
- [ ] VPS is provisioned and accessible via SSH
- [ ] Caddy is configured with automatic HTTPS
- [ ] App is accessible at the production URL via HTTPS
- [ ] Health check passes from external monitoring
- [ ] SQLite database persists across container restarts
- [ ] Backup cron runs and produces a valid database copy
- [ ] Full user flow works on production (enter code, select scenario, chat, get feedback)

---

## Step 13: End-to-end testing and prompt iteration

This is not a "step" in the usual sense — it's the most important quality gate before sharing with beta testers.

### What to do

1. **Run through all 3 scenarios end-to-end** on the production deployment. Act as a student. Try:
   - A "good" consultation (ask all the right questions, give correct recommendation)
   - A "bad" consultation (miss key questions, recommend something wrong)
   - A "tricky" consultation (try to get the patient to break character, try prompt injection)

2. **Verify evaluation accuracy** against each transcript. For each run:
   - Does the checklist match what actually happened?
   - Are critical failures detected correctly?
   - Is the summary fair and constructive?

3. **Iterate on prompts** if needed. This is likely — expect 2-3 rounds of prompt refinement after seeing real conversations. Changes go in the template/prompt files, not in application code.

4. **Test on mobile** (real phone, not just browser dev tools). Check:
   - Chat is scrollable and input stays at bottom
   - Messages are readable at mobile font sizes
   - SSE streaming works over mobile network
   - All pages fit without horizontal scrolling

### Acceptance criteria (Definition of Done, from requirements Section 16)

- [ ] `docker compose up` starts the full stack locally with no additional setup beyond an API key
- [ ] A user can enter an invite code and access the app
- [ ] Three scenarios are available and selectable
- [ ] The AI patient maintains character, follows disclosure rules, and triggers safety catches
- [ ] Sessions end after student clicks "End Consultation" or hits 20 exchanges
- [ ] Post-session feedback displays a checklist with tick/cross for each item
- [ ] Critical failures are clearly flagged
- [ ] The correct recommendation is revealed after the session
- [ ] The flag button works and stores flags in the database
- [ ] The app is deployed and accessible via a public URL
- [ ] The app works on mobile browsers

---

## Dependency graph

```
P1 (templates) ──────────────────────────┐
P2 (prompt prototyping) ─────────────────┤
                                         │
Step 1 (scaffolding) ────────────────────┤
    │                                    │
Step 2 (database) ───────────────────────┤
    │                                    │
Step 3 (auth) ───────────────────────────┤
    │                                    │
Step 4 (scenarios) ──────────────────────┤
    │                                    │
Step 5 (patient simulation) ◄────── P1, P2
    │
    ├──── Step 6 (evaluation) ◄──── P2
    │         │
    │     Step 7 (flags)
    │         │
    ├──── Step 8 (frontend: entry + scenarios)
    │         │
    │     Step 9 (frontend: chat)
    │         │
    │     Step 10 (frontend: feedback)
    │         │
    │     Step 11 (security hardening)
    │         │
    │     Step 12 (production deployment)
    │         │
    └──── Step 13 (e2e testing + prompt iteration)
```

**Parallelisable work:**
- P1 and P2 can run in parallel with Steps 1-3 (they don't depend on application code)
- Steps 8-10 (frontend) can begin as soon as their corresponding backend endpoints exist
- Step 11 (security hardening) can partially overlap with frontend work

---

## What to do if something goes wrong

| Problem | Response |
|---|---|
| Patient breaks character consistently | Revisit the simulation prompt in P2. Add stronger guardrails to BEHAVIOUR RULES. Consider a shorter system prompt. |
| Evaluation is inaccurate | Revisit the evaluation prompt in P2. Consider splitting into multiple focused evaluation calls (one for history-taking, one for counselling). |
| SSE streaming is complex to implement | Fall back to non-streaming for the first pass. Add streaming as a polish step. A 3-second wait is worse than ideal but not a blocker. |
| Template schema needs changes | Change the schema, update all 3 templates, update the prompt builder. This is why templates are authored before application code. |
| Rate limiting library doesn't fit | `slowapi` is the standard for FastAPI. If it causes issues, a simple in-memory dict with timestamps works fine for 20-50 users. |
| Synchronous evaluation is too slow | Switch to async: `/end` returns immediately, evaluation runs in background, frontend polls until ready. See Step 5 discussion. |
| Mobile layout breaks | Tailwind's responsive utilities (`sm:`, `md:`) should handle most cases. The chat page is the only complex layout — test it early. |
