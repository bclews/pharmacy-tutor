# CLAUDE.md

## Project Overview

Pharmacy Tutor is an AI-powered patient simulator for Australian pharmacy students. It provides realistic OTC (over-the-counter) counselling role-plays with structured evaluation against Pharmacy Board of Australia (PBA) competency standards.

**Status:** Pre-development (ideation and design phase). No application code yet.

## Key Architecture Decisions

- **Template-based scenario system:** Fixed medical facts + constrained demographic variables + creative LLM generation for personality/backstory. Templates are the source of clinical truth — the LLM follows them, not its training data.
- **Modality-agnostic core:** Text-first MVP. Voice (STT/TTS) added later via adapter pattern. All core services work with text regardless of input modality.
- **Evaluation:** Checklist-based (objective, binary) for history-taking and recommendations. LLM-assessed (subjective) for communication quality. Checklist evaluation is the trusted signal; LLM communication scores are indicative only.
- **No RAG for MVP:** All clinical information is embedded directly in scenario templates. RAG (AMH/eTG integration) deferred until template-embedded knowledge becomes insufficient.

## Tech Stack

- **Backend:** Python 3.12, FastAPI (async)
- **Frontend:** React 18 + Vite + Tailwind CSS (lightweight SPA — Next.js dropped as unnecessary for a chat UI with no SSR/SEO needs)
- **Database:** SQLite for MVP (zero config, sufficient for beta scale). Migrate to PostgreSQL when needed.
- **LLM Provider:** Anthropic Claude (claude-sonnet-4-20250514). Selected for strong instruction-following and character maintenance. Formal comparison with GPT-4o/Gemini deferred to post-MVP — informal testing showed Claude was the strongest fit for patient roleplay.
- **Deployment:** VPS (e.g. Hetzner, DigitalOcean) with Docker + Caddy reverse proxy

## Project Structure

```
documentation/
  ideation/             # 10 files — original brainstorming and design (from LLM conversations)
  review/               # 9 files — systematic critical review of ideation material
  mvp_requirements.md   # Authoritative MVP specification (tech stack, API, data model, security)
  implementation_plan.md # Ordered build plan with acceptance criteria for each step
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

No application code exists yet. When development begins, document commands here.

## Development Principles

- Start minimal. The MVP is a text chat with checklist-based feedback. No auth, no payments, no analytics, no voice.
- Prove the hard things first: Does the AI assessment agree with expert pharmacists? Will students actually use this? Can quality templates be created efficiently?
- Keep the template schema as simple as possible while maintaining clinical accuracy. The detailed TypeScript interfaces in `documentation/ideation/08_curated_templates.md` are aspirational — MVP templates should be much simpler.
- Separate patient simulation and evaluation into distinct LLM calls. The patient simulation prompt should not contain the evaluation rubric.
