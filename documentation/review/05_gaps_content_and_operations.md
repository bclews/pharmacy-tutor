# Gap: Content Creation, Competition, and User Research

## 1. The Template Creation Labour Problem

The template schema in `08_curated_templates.md` is impressively detailed. The `PAIN-002-WARFARIN` example includes:
- Condition definition with ICD-10 codes
- Full medication profiles with interactions, mechanisms, and source references
- 6 essential questions with example phrasings, expected answers, marks, and criticality flags
- 5 required counselling points with acceptable phrasings and source references
- An evaluation rubric with 25 total marks across 4 categories
- Variation rules with constraints
- A complete patient simulation prompt (~80 lines)

**This is excellent for quality. It's terrible for scalability.**

Creating one template at this level of detail requires:
- A clinical pharmacist to define the medical content (2-4 hours)
- A pharmacy educator to map learning objectives and design the rubric (1-2 hours)
- A peer review by 2-3 additional experts (1 hour each)
- Prompt engineering and testing (2-4 hours)

That's roughly 8-15 hours of expert time per template. At 50-100 templates, you're looking at 400-1500 hours of expert pharmacist/educator time. At typical consulting rates for clinical pharmacists ($150-250/hr AUD), the content creation budget alone is $60,000-$375,000.

**This isn't acknowledged anywhere in the ideation documents.** The 4-week MVP plan allocates "Week 3: 10 Golden Records" but doesn't account for the actual template creation work.

**Options to address this:**
1. **Reduce template complexity for MVP.** Start with 5 templates at reduced fidelity — skip ICD-10 codes, simplify rubrics, use fewer variation rules. Prove the concept before investing in full-detail templates.
2. **Partner with a university.** Find a pharmacy faculty willing to co-develop templates as a research project. Academics get a publication; you get free expert content.
3. **Use LLMs to draft templates, then have experts review.** Invert the creation process — generate the first draft of a template with AI, then have a pharmacist validate and correct it. This could cut expert time by 50-70%.
4. **Budget for it.** If you're serious about this product, allocate a realistic content creation budget and timeline.

## 2. Zero Competitive Analysis

The ideation documents contain no mention of existing products in this space. This is a significant omission. Here's what already exists:

### Direct Competitors
- **Shadow Health** — AI-powered virtual patient simulations for nursing and allied health. Used by hundreds of US universities. Offers standardised assessments with AI-driven patient responses. This is the closest existing product to what you're building.
- **Body Interact** — Virtual patient simulator with branching scenarios. Used in medical and pharmacy education internationally.
- **SimPHARM** — Pharmacy-specific simulation platform (less AI-focused, more branching scenario).

### Adjacent Products
- **MyDispense** — Monash University's free pharmacy dispensing simulator. Used widely in Australian pharmacy programs. Not AI-powered but very established.
- **PharmaSim** — Online pharmacy simulation games for education.
- **Various OSCE prep tools** — Multiple apps and platforms for clinical communication practice.

### AI-Native Competitors (Emerging)
- **OpenAI/Anthropic/Google** themselves offering increasingly capable voice AI roleplay — students could just use ChatGPT voice mode directly.
- Various startups building AI standardised patients for medical education (the medical school market is ahead of pharmacy here).

**What you need to answer:**
- Why would a university choose your product over Shadow Health, which is already established and validated?
- What happens when a student discovers they can just talk to ChatGPT and get a similar (if unvalidated) experience for free?
- Is the Australian-specific focus a sufficient differentiator, or is it a limitation that restricts your market?

**Your actual competitive advantages** (if you build this right):
1. Australian pharmacy-specific — no existing product is deeply tailored to PBA competency standards
2. Template-based ground truth — Shadow Health uses branching scenarios, not LLM roleplay with validated medical facts
3. Potentially cheaper than Shadow Health's institutional licensing

But you need to articulate this explicitly and design your product to exploit these advantages.

## 3. No User Research

There is no evidence in the ideation documents that you have:
- Talked to pharmacy students about their counselling practice needs
- Talked to pharmacy educators about their assessment pain points (beyond the general "15 minutes per student" framing)
- Surveyed students about willingness to pay
- Observed actual OSCE assessments to understand what the tool needs to replicate
- Tested the existing prompt with students and gathered structured feedback

The elevator pitch mentions "25% improvement in clinical decision-making" — but this is a fabricated number with no supporting data. Using unsubstantiated claims in a pitch to academic institutions will destroy credibility.

**Minimum viable user research before building:**
1. Interview 5-10 pharmacy students about their counselling practice habits
2. Interview 3-5 pharmacy educators about assessment challenges
3. Run 10-15 sessions with the existing ChatGPT prompt and gather qualitative feedback
4. Survey 50+ students about willingness to pay

This can be done in 2-3 weeks and will significantly de-risk your development effort.

## 4. Student Engagement and Gaming

No discussion of how to keep students engaged or prevent gaming:

**Engagement:**
- What motivates a student to voluntarily practice counselling? Fear of failing OSCEs? Desire to improve? Curiosity?
- How do you make the experience rewarding enough that students return?
- Is gamification appropriate (points, streaks, leaderboards) or does it undermine the professional context?
- Should there be a guided curriculum mode vs. free practice?

**Gaming:**
- Students will quickly learn that they need to ask about medications, allergies, and conditions. They'll develop a checklist approach that passes the AI but doesn't develop real counselling skills.
- Some students will experiment with the system to find its limits (prompt injection, bizarre responses, trying to break character).
- How do you detect and respond to a student who is clearly not engaging seriously?

These aren't edge cases — they're core to whether the product actually improves learning outcomes.
