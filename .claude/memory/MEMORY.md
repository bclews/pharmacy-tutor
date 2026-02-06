# Pharmacy Tutor Project

## Overview
AI-powered pharmacy counselling simulator for Australian pharmacy students. Simulates OTC patient encounters with structured evaluation against PBA competency standards.

## Key Architecture Decisions
- Template-based scenario system: fixed medical facts + constrained variables + creative LLM generation
- Modality-agnostic core (text-first MVP, voice added later)
- FastAPI backend + Next.js frontend
- Evaluation via checklist (objective) + LLM-assessed communication (subjective)

## Project Structure
- `documentation/ideation/` - 11 files covering idea, interface, tech stack, monetisation, accuracy, templates, architecture
- `documentation/review/` - 8-file systematic review created 2026-02-06

## Important Context
- Owner is a software developer who also teaches pharmacy students
- The original prompt was a ChatGPT prompt that works but needs a proper web interface
- Australian-specific (Pharmacy Board of Australia, AMH, eTG, TGA)
- B2B (university site licences) + D2C (student subscriptions) monetisation
