# Recommended Next Steps

Based on this review, here's what I'd recommend doing before committing to full development. The goal is to de-risk the three biggest uncertainties: market demand, assessment validity, and clinical accuracy.

---

## Phase 0: Validate Before You Build (2-4 weeks)

These actions should happen before you write production code. They cost almost nothing but dramatically reduce the risk of building something nobody wants or can't use.

### 1. User Research (Week 1-2)

**Talk to students:**
- Interview 5-10 pharmacy students (ideally across year levels)
- Ask: How do you currently practise counselling? What's hardest about it? Would you use an AI practice tool? Would you pay for it?
- Run 5 students through your existing ChatGPT prompt and gather feedback on realism, usefulness, and what's missing

**Talk to educators:**
- Interview 3-5 pharmacy tutors/lecturers
- Ask: What are your biggest pain points in assessing counselling? What would you need to see to adopt an AI tool? What are the accreditation constraints?
- Ask specifically about their current assessment rubrics — these are your validation target

### 2. Competitive Analysis (Week 1)

- Sign up for Shadow Health's demo or trial
- Review MyDispense (it's free and Australian)
- Search for "AI standardised patient" products and map the landscape
- Document: What does each competitor do well? What gaps exist? Where does your approach differ?

### 3. Regulatory Inquiry (Week 2-3)

- Contact the Australian Pharmacy Council to ask about requirements for AI-based assessment tools in accredited programs
- Consult a lawyer (even a brief 1-hour session) about:
  - Liability for incorrect medical information in an educational tool
  - Privacy obligations for student data
  - IP protection for your system prompt and template design
- Contact AMH and Therapeutic Guidelines Ltd. about licensing for AI/RAG use — even if just to understand the cost and feasibility

### 4. LLM Comparison (Week 2-3)

- Run the same 5 scenarios across Claude Sonnet, GPT-4o, and Gemini Flash
- For each, evaluate: character consistency, rule following (medication disclosure), safety catch reliability, response latency, and cost
- Document results and pick a primary provider

---

## Phase 1: Minimal MVP (4-6 weeks of development)

Based on the gaps identified, here's a revised MVP scope that's more realistic than the current roadmap:

### Scope (ruthlessly minimal):

- **2-3 scenario templates** (not 10-15). One simple (headache, healthy adult), one intermediate (headache + warfarin), one referral-required (red flag symptoms). Create them at reduced fidelity — skip ICD-10 codes, simplify rubrics.
- **Text-only chat interface.** Simple REST API, not WebSockets. No timer on screen (track time server-side).
- **Single LLM for patient simulation.** No real-time evaluation tracking. Do a single post-session evaluation pass over the full transcript.
- **Checklist-based evaluation only.** No LLM-assessed communication scores. Track: Did they ask about medications? Allergies? Conditions? Did they recommend the correct product? Did they cover required counselling points?
- **No RAG.** All clinical information embedded in templates.
- **No authentication.** Use simple invite codes for beta testers. Add auth later.
- **Flag button.** Students/testers can flag any response as inaccurate.
- **Minimal UI.** Chat window, scenario selection, feedback display. Nothing else.

### Not in MVP:
- Audio/voice
- User accounts and history
- Admin dashboard
- Subscription/payments
- RAG pipeline
- WebSockets
- Mobile app
- Analytics

### Deliverable:
A working text chat where a student can select a scenario, role-play with an AI patient, and receive checklist-based feedback at the end.

---

## Phase 1.5: Validation Study (2-3 weeks, overlaps with beta)

Run a preliminary validation:

1. Collect 20-30 session transcripts from beta testers
2. Have 2-3 pharmacist educators independently score these transcripts using your checklist rubric
3. Have the AI evaluation engine score the same transcripts
4. Calculate agreement (Cohen's kappa or percentage agreement)
5. Document the results

This gives you:
- Evidence that the AI assessment correlates with expert assessment (or identifies where it doesn't)
- Data for your pitch to universities
- Insights into where the system prompt or evaluation logic needs improvement

---

## Phase 2: Commercial Readiness (after validation)

Only proceed here if Phase 1 validates that:
- Students find it useful
- The AI assessment is reasonably reliable
- The template system produces clinically accurate scenarios

Then:
- Add authentication and user accounts
- Expand to 10-15 templates
- Add LLM-based communication feedback (clearly labelled as indicative, not objective)
- Build student practice history
- Add Stripe for D2C subscriptions
- Investigate AMH/eTG licensing for RAG integration
- Add voice (if demand supports the cost)

---

## Key Principle: Prove the Hard Things First

The hard things are not technical. You can build a FastAPI + Next.js chat app. The hard things are:

1. **Does the AI assessment agree with expert pharmacists?** (Validation)
2. **Will students actually use this?** (Demand)
3. **Can you create enough quality templates to cover the curriculum?** (Content)
4. **Is the regulatory environment navigable?** (Compliance)

Answer these four questions before optimising your tech stack or designing your database schema. If any of them comes back negative, you'll want to know before you've spent 12 weeks building infrastructure.
