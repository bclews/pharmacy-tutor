# Challenged Assumptions

These are specific assumptions in the ideation documents that should be tested before committing to them.

---

## Assumption 1: "Students can't just use ChatGPT directly"

**Your reasoning:** Students will copy-paste the prompt. A web interface prevents this.

**Challenge:** The web interface prevents them from seeing *your* prompt, but students can already talk to ChatGPT voice mode and say "pretend you're a patient in an Australian pharmacy with a headache." It won't be as good as your structured system, but it's free and immediate.

**The real question:** What does your product offer that a student can't get from a general-purpose AI chatbot? The answer should be: validated clinical accuracy, structured assessment against a rubric, curriculum-aligned progression, and institutional reporting. If you can't clearly articulate why your product is worth paying for when ChatGPT is free, you have a positioning problem.

**Test it:** Ask 10 pharmacy students to do a counselling practice session with ChatGPT and then with your system. Document the differences they notice.

---

## Assumption 2: "RAG is necessary for the MVP"

**Your reasoning:** LLMs hallucinate medical information, so you need RAG to ground responses in authoritative sources.

**Challenge:** For the template-based approach, the template already contains all the correct medical information. The LLM doesn't need to "know" pharmacology — it needs to follow the script in the template. The patient simulation prompt tells it exactly what medications the patient takes, what to say if an NSAID is recommended, and what the correct answer is.

RAG adds value when:
- Students ask questions the template doesn't anticipate
- You're generating scenarios dynamically without templates
- You need to validate student recommendations against a comprehensive drug database

But for the MVP with 5-10 curated templates covering simple OTC scenarios, the template IS the knowledge base. RAG adds complexity, cost, and licensing challenges without proportional benefit at this stage.

**Revised position:** Skip RAG for MVP. Embed all necessary clinical information in the templates. Revisit RAG when you expand to complex scenarios where template-embedded knowledge becomes insufficient.

---

## Assumption 3: "The AI assessment is objective"

**Your elevator pitch says:** "Students get instant, objective, and structured feedback."

**Challenge:** The assessment is structured (checklist + rubric), but it's not objective. It's an LLM interpreting free-text conversation and making judgments. Two runs of the same conversation might produce different scores. The same student performance might be rated differently depending on how the student phrases their questions.

"Objective" is a strong claim that invites scrutiny from academics. If you can't demonstrate inter-rater reliability, this claim undermines credibility.

**Better framing:** "Students get instant, consistent, and structured feedback." Consistency (the system applies the same criteria every time) is defensible. Objectivity (the assessment is bias-free and accurate) requires validation you don't yet have.

---

## Assumption 4: "Text-based practice improves verbal counselling skills"

**Your MVP is text-based. Your target skill is verbal counselling.**

**Challenge:** Does practising counselling via text chat actually transfer to verbal counselling performance? There's a meaningful gap:
- Text removes time pressure (students can think before typing)
- Text removes non-verbal communication (tone, body language, eye contact)
- Text removes the anxiety of speaking in real-time
- Text allows editing and polishing responses

A student who performs well in text may still struggle in a live verbal encounter.

**Counterargument:** Text practice still develops:
- Clinical decision-making (same regardless of modality)
- History-taking structure (knowing what to ask)
- Knowledge of drug interactions and counselling points
- Comfort with the scenario format

**Implication:** For your MVP, be honest about what text-based practice develops (clinical knowledge and history-taking structure) vs. what it doesn't (verbal communication skills). Don't claim it replaces verbal practice — claim it supplements it by giving students unlimited reps on the knowledge component.

---

## Assumption 5: "Universities will pay for a site licence"

**Your monetisation plan:** B2B site licences to pharmacy faculties.

**Challenge:**
- University procurement cycles are 6-12 months. Faculty need to get budget approval, often through competitive tendering.
- Pharmacy faculties already have budgets allocated to existing simulation tools and standardised patient actors. Your product needs to displace existing spending, not create new budget.
- The decision-maker isn't the tutor who sees the daily pain — it's the Head of School or Dean who controls budget. They care about accreditation compliance, not tutor workload.
- If you're a solo developer with no track record in EdTech, universities will perceive you as a risk. They'll ask about uptime guarantees, data sovereignty, and your bus factor.

**De-risk this by:**
1. Starting D2C to build a user base and social proof (as your roadmap suggests — this is correct)
2. Getting a research partnership with one university to validate the tool (joint publication = credibility)
3. Having real student outcome data before approaching procurement teams
4. Being prepared for a long sales cycle

---

## Assumption 6: "The 4-week timeline is realistic"

**Your roadmap:** MVP in 4 weeks.

**Challenge:** The 4-week plan in `06_mvp_roadmap.md` is aggressive. It allocates:
- Week 1: Tech stack + API + 1-2 scenarios + legal review
- Week 2: Full frontend + state management + feedback mechanism + 10 golden records
- Week 3: Regression testing + deployment + landing page
- Week 4: Beta recruitment + data collection + iteration

This assumes:
- No significant debugging or iteration on the system prompt
- Scenario templates can be created in hours, not days
- Deployment goes smoothly on the first attempt
- Legal review can happen in parallel with development

For a solo developer balancing this with other commitments, 8-12 weeks is more realistic. The later roadmap in `10_real_challenge.md` acknowledges this (8-12 weeks for Phase 1), which is more credible.

---

## Assumption 7: "Gemini 1.5 Flash is the best LLM choice"

**Your tech stack says:** Gemini 1.5 Flash for speed and context window.

**Challenge:**
- Gemini 1.5 Flash is optimised for speed, not for nuanced roleplay or medical accuracy
- Claude models (Sonnet, Haiku) tend to be stronger at maintaining character in roleplay scenarios and following complex multi-part instructions
- OpenAI's GPT-4o offers strong conversational ability at competitive pricing
- The "massive context window" advantage matters less with your template approach — you're sending ~2000 tokens of system prompt, not 100K tokens of RAG context

**The real criteria for model selection:**
1. Can it reliably maintain patient character for 20+ exchanges?
2. Does it follow disclosure rules (don't volunteer medications unless asked)?
3. Does it trigger safety catches reliably?
4. What does it cost per session?
5. What's the average response latency?

Test before committing. The best model 6 months ago may not be the best model today.

---

## Assumption 8: "Australian English is a requirement for TTS"

**Your tech stack says:** ElevenLabs because it has Australian accents.

**Challenge:** Your original system prompt says "Use International English terminology. Avoid using Australian English and colloquialisms." But the generated scenario examples use very Australian dialogue ("G'day, I'm Barry"). These contradict each other.

**Resolve this:** Decide whether the patient should sound Australian or neutral. For educational purposes, either is defensible. But be consistent. If you want Australian English, update the system prompt. If you want International English, the TTS accent matters less.

For the text-based MVP, this is irrelevant. Revisit when you add voice.
