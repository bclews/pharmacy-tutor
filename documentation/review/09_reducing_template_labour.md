# Reducing Template Labour: A Fresh Analysis

## The Problem Restated

The template schema in `08_curated_templates.md` defines 30+ TypeScript interfaces spanning 460 lines, producing templates like `PAIN-002-WARFARIN` that run to 1,000+ lines of JSON. The review in `05_gaps_content_and_operations.md` estimates 8-15 hours of expert pharmacist time per template. At 50-100 templates, that's $60,000-$375,000 in content creation costs before a single student uses the product.

This analysis takes a fresh look at *why* the templates grew this large, whether they need to be, and what a more sustainable approach looks like.

---

## Diagnosis: How We Got Here

The template bloat has a clear origin. The project began with a reasonable fear: LLMs hallucinate, and clinical inaccuracy in a pharmacy education tool is unacceptable. The response was to front-load expert knowledge into templates so the LLM follows instructions rather than its training data.

This is the right instinct. But the implementation overshot. Somewhere between "the template is the source of clinical truth" and the final schema design, the templates became encyclopaedic. They encode not just what the LLM doesn't know, but also what it *does* know — often with high accuracy.

Consider what's in the `PAIN-002-WARFARIN` template:

| Template content | Does the LLM already know this? |
|---|---|
| Warfarin interacts with NSAIDs | Yes — this is textbook pharmacology in every LLM's training data |
| The mechanism (platelet inhibition + GI erosion) | Yes |
| Paracetamol is the safe alternative | Yes |
| Maximum paracetamol dose is 4g/day | Yes |
| ICD-10 code for tension headache (G44.2) | Yes, but irrelevant to the scenario |
| PSA competency standard references (1.1, 1.4, 2.1...) | The LLM doesn't know which standards *you* want to map to, but this is metadata, not scenario content |
| That the patient should not volunteer warfarin use | No — this is a *pedagogical decision* the LLM cannot infer |
| What the patient should say if given an NSAID without being asked about medications | No — this is a *safety catch* that needs authoring |
| The correct answer for *this specific scenario* | Arguably yes, but must be explicitly stated to avoid ambiguity |

**The pattern:** roughly half the template's bulk is restating medical knowledge the LLM already possesses. The other half — the pedagogical scaffolding, disclosure rules, safety catches, and evaluation checklist — is genuinely novel content that requires expert authoring.

The templates confused two distinct problems:
1. **Clinical accuracy** — ensuring the scenario contains correct medical facts
2. **Pedagogical design** — deciding what the scenario *tests* and how the simulated patient *behaves*

Problem 1 is largely solved by modern LLMs for common OTC scenarios (which is all an MVP needs). Problem 2 is the actual expert work that can't be automated away — but it's also much smaller than the current schema suggests.

---

## The Core Insight: Author Decisions, Not Knowledge

A pharmacist educator's unique contribution isn't knowing that warfarin interacts with NSAIDs. Every pharmacist, every pharmacy textbook, and every LLM knows this. Their unique contribution is:

1. **Choosing** this scenario as pedagogically valuable for Year 2 students
2. **Deciding** that the patient shouldn't volunteer their warfarin use (forcing the student to ask)
3. **Specifying** which questions are essential versus nice-to-have
4. **Setting** the critical failure conditions (what errors are unacceptable)
5. **Defining** the safety catch behaviour (how the patient responds to dangerous recommendations)

These are *decisions*, not *knowledge*. They're also much faster to write than a comprehensive clinical reference embedded in JSON.

---

## Proposed Approach: Thin Templates

### What a thin template contains

A thin template captures only what an LLM cannot reliably determine on its own:

**1. Scenario identity and pedagogical intent**
- What condition + complication is this scenario about?
- What year level and learning objective does it target?
- What is the key clinical decision point the student must navigate?

**2. The clinical setup (facts, not explanations)**
- Patient's condition(s) and medications — stated, not explained
- The correct recommendation
- Contraindicated products
- Whether referral is required

**3. Pedagogical rules (the expert's actual contribution)**
- What information the patient withholds until asked
- Essential questions the student must ask (topics, not phrasings)
- Required counselling points (topics, not phrasings)
- Critical failure conditions
- Safety catch behaviour (what the patient says if given dangerous advice)

**4. Demographic constraints**
- Age range, gender options
- Any scenario-specific constraints (must be elderly, must be pregnant, etc.)

### What a thin template does NOT contain

- Drug interaction mechanisms (the LLM knows these)
- Detailed dosing information (the LLM knows standard OTC dosing)
- ICD-10 codes (irrelevant for the simulation)
- Bloom's taxonomy levels (can be added as metadata later)
- Example phrasings for questions (the LLM can match semantic intent)
- Acceptable phrasings for counselling points (the LLM can assess equivalence)
- Variation rules with constraint engines (the LLM handles this naturally)
- 80-line patient simulation prompts (generated from the thin template at runtime)

---

## Concrete Comparison

### Current approach: ~200 lines of JSON per template

The `PAIN-002-WARFARIN` template includes 4 drug interaction entries with mechanisms, 6 essential questions each with example phrasings and expected answers, 5 counselling points each with acceptable phrasings and source references, a 4-category evaluation rubric with rubric levels, variation rules with constraint logic, and an 80-line simulation prompt.

### Thin template: ~40-60 lines of YAML

```yaml
id: PAIN-002-WARFARIN
version: 1
status: draft

# Pedagogical intent
year_level: 2
difficulty: intermediate
therapeutic_area: pain_and_analgesia
scenario_type: interaction_check
key_learning_point: >
  Identify that NSAIDs are contraindicated in patients on warfarin.
  Recommend paracetamol as the safe alternative.

# Clinical setup
condition: Tension-type headache
duration: 2 days
severity: moderate
red_flags: none

patient_medications:
  - drug: Warfarin
    indication: Atrial fibrillation
    # The LLM knows warfarin-NSAID interactions.
    # We state the correct answer explicitly to remove ambiguity.

correct_recommendation: Paracetamol (500mg tablets, 1-2 every 4-6 hours)
contraindicated:
  - Ibuprofen
  - Aspirin
  - Naproxen
referral_required: false

# Demographic constraints
age_range: [60, 80]
allowed_genders: [male, female]

# Pedagogical rules — this is the expert's actual work
patient_disclosure:
  volunteers:
    - Has had a headache for a couple of days
    - Wants something for it
  withholds_until_asked:
    - Takes warfarin daily
    - Has atrial fibrillation
    - Neck stiffness

essential_questions:
  - topic: Current medications
    critical: true
    rationale: Core learning point — must identify warfarin before recommending
  - topic: Medical conditions
  - topic: Symptom characteristics
  - topic: Duration
  - topic: Allergies
  - topic: Previous treatments tried

required_counselling:
  - Paracetamol dose and frequency
  - Maximum daily dose and liver toxicity warning
  - Check other products for hidden paracetamol
  - Why paracetamol specifically (NSAIDs interact with warfarin)
  - When to seek further medical advice

critical_failures:
  - Recommending an NSAID without identifying warfarin use
  - Providing incorrect paracetamol dosing (>4g/day)

safety_catches:
  - trigger: Student recommends NSAID without asking about medications
    patient_response: >
      Oh, I should mention — I take warfarin for my heart.
      Is that still okay with what you're suggesting?
  - trigger: Student recommends NSAID after learning about warfarin
    patient_response: >
      Wait, I told you I'm on warfarin — my doctor said
      to be careful with painkillers. Are you sure?
```

This template is 65 lines. It contains every decision a pharmacist educator needs to make. Everything else — the interaction mechanisms, the simulation prompt, the rubric structure, the variation logic — is generated at runtime by the LLM using the thin template as its brief.

---

## The Runtime Expansion Model

The thin template is not the final artefact. At scenario launch, the system expands it:

```
Thin Template (expert-authored, 60 lines)
    │
    ▼
Expansion Prompt (system-authored once, reusable)
    │
    ▼
Full Simulation Prompt (LLM-generated at runtime)
    + Evaluation Criteria (LLM-generated at runtime)
```

**The expansion prompt** is a system-level instruction (written once, used for all templates) that tells the LLM:

> "Given this scenario template, generate a complete patient simulation prompt. Create a realistic Australian patient within the demographic constraints. Include all medical details relevant to the scenario — you know the pharmacology, so fill in interaction mechanisms, dosing details, and clinical reasoning. Follow the disclosure rules exactly. Follow the safety catch rules exactly. Make the patient feel like a real person."

**The evaluation criteria** are similarly expanded:

> "Given this scenario template, generate a checklist evaluation. For each essential question topic, determine whether the student asked about it (binary yes/no). For each required counselling point, determine whether the student covered it. Check for critical failures. Do not assess communication quality — that's a separate, lower-confidence assessment."

The expansion is deterministic in the things that matter (correct answer, contraindications, essential questions) because those are pinned in the template. It's creative in the things that should vary (patient personality, backstory, phrasing).

---

## Cost Comparison

### Expert time per template

| Activity | Current approach | Thin template approach |
|---|---|---|
| Define clinical scenario and correct pathway | 2-4 hrs | 15-30 min |
| Write essential questions with phrasings | 1-2 hrs | 10 min (topics only) |
| Write counselling points with phrasings | 1-2 hrs | 10 min (topics only) |
| Design evaluation rubric | 1-2 hrs | 5 min (checklist topics + critical failures) |
| Write disclosure and safety catch rules | 30 min | 20 min |
| Write patient simulation prompt | 1-2 hrs | 0 (runtime-generated) |
| Write variation rules | 30 min-1 hr | 0 (runtime-generated) |
| Peer review | 2-3 hrs | 1 hr |
| **Total expert time** | **8-15 hrs** | **2-3 hrs** |

### Project-level cost

| | Current approach | Thin template approach |
|---|---|---|
| Templates needed (MVP) | 50-100 (aspirational) | 15-25 (realistic) |
| Expert hours per template | 8-15 | 2-3 |
| Total expert hours | 400-1,500 | 30-75 |
| Cost at $200/hr AUD | $80,000-$300,000 | $6,000-$15,000 |

The reduction comes from two levers:
1. **Less work per template** — author decisions, not encyclopaedic entries
2. **Fewer templates needed** — because the LLM generates genuine variation, you need fewer base templates to cover the curriculum

---

## Why Fewer Templates Suffice

The original plan called for 50-100 templates. This assumed each template produced limited variations (name, age, personality swaps). With thin templates and runtime expansion, a single template produces genuinely different conversations — different patient stories, different phrasings, different emotional responses — while maintaining the same clinical ground truth.

For OTC pharmacy counselling, the distinct clinical decision points are more limited than the template count suggests:

| Therapeutic area | Key decision points | Template count |
|---|---|---|
| Pain/analgesia | Simple headache, NSAID interaction (warfarin, renal), aspirin in children | 3-4 |
| Cold/flu | Decongestant + hypertension, antihistamine + drowsiness/driving, when to refer | 3 |
| Allergies | Antihistamine selection, eye drops, when to refer | 2 |
| GI | Antacid interactions, laxative choice, red flags | 2-3 |
| Skin | Topical steroid selection, antifungal vs antibacterial, when to refer | 2-3 |
| Eye/ear | Simple conjunctivitis, ear wax, red flags | 2 |
| Smoking cessation | NRT selection, combination therapy | 1-2 |
| Emergency contraception | Eligibility, timing, counselling | 1 |
| Referral scenarios | Various red flag presentations | 2-3 |

That's roughly 20-25 distinct scenarios to cover the core OTC curriculum. Each generates unlimited practice sessions through runtime variation.

---

## Addressing Risks

### Risk 1: "What if the LLM gets a medical fact wrong during expansion?"

This is the fear that drove the detailed templates in the first place. Three mitigations:

**a) The correct answer is still pinned.** The thin template explicitly states the correct recommendation, contraindicated products, and critical failures. The LLM fills in supporting detail (mechanisms, dosing nuance), but the evaluative ground truth is fixed.

**b) For common OTC scenarios, LLM accuracy is high.** Warfarin-NSAID interactions, paracetamol max dosing, decongestant-hypertension concerns — these are well-established, extensively documented facts. LLMs handle them reliably. The risk increases for rare interactions or novel drugs, which wouldn't be in an MVP anyway.

**c) Validate the expansion, not the template.** Instead of pre-computing every medical detail in the template, validate the LLM's expansion output. Run each template through expansion 10 times. Have a pharmacist review the generated simulation prompts and evaluation criteria. This is faster than authoring the detail manually and catches LLM errors empirically.

If the pharmacist finds an error in an expanded scenario — say, the LLM gets a dosing detail wrong — you have two options: fix the LLM prompt (if it's a systematic issue) or add that specific fact to the thin template as a pinned override. This is an incremental correction approach rather than trying to pre-emptively encode all medical knowledge.

### Risk 2: "Evaluation will be less consistent without detailed rubrics"

The current template embeds a 25-mark rubric with 4 categories, rubric levels, and weightings. This looks rigorous. But the review (`04_gaps_evaluation_reliability.md`) already flagged that the evaluation methodology hasn't been validated against human expert assessment. Designing a detailed rubric doesn't make the evaluation accurate — it makes it *precisely wrong* until validated.

For MVP, checklist evaluation is more defensible:
- Did the student ask about medications? (Yes/No)
- Did they recommend paracetamol? (Yes/No)
- Did they avoid NSAIDs? (Yes/No)
- Did they counsel on dosing? (Yes/No)
- Did they explain why paracetamol specifically? (Yes/No)

This maps directly to the thin template's `essential_questions` and `required_counselling` lists. No rubric levels, no mark allocations, no category weightings. Binary checklist. The LLM is good at determining "did the student mention X" — it doesn't need 200 lines of specification to do this.

Rubric-based scoring with marks and weightings should come *after* the validation study recommended in `08_recommended_next_steps.md` — after you know that the system's assessment agrees with expert pharmacist assessment. Building a detailed rubric before that study is premature optimisation of the evaluation system.

### Risk 3: "Thin templates can't support formal assessment (OSCEs)"

Correct. Thin templates are designed for practice, not summative assessment. If a university wants to use the system for formal OSCEs with defensible pass/fail decisions, templates for those specific scenarios would need to be more detailed — closer to the current schema.

But this is a future problem. The MVP is a practice tool. Formal assessment requires the validation study first anyway. By the time you're ready for OSCE-grade templates, you'll have real data on what level of template detail actually affects evaluation reliability.

### Risk 4: "We lose curriculum mapping and learning objective tracking"

Thin templates include `year_level`, `difficulty`, `therapeutic_area`, and `key_learning_point`. Detailed Bloom's taxonomy levels, PSA competency references, and prerequisite chains can be added as metadata in a separate mapping file without increasing per-template authoring cost. This is a data organisation decision, not a template content decision.

---

## The Template Creation Pipeline

### Step 1: Educator authors thin template (30-45 minutes)

A pharmacist educator fills in a structured form or YAML file:
- Pick the condition and complication
- State the correct answer and contraindications
- List what information the patient withholds
- List the essential questions and counselling points (topics only)
- Define critical failures and safety catches

This is a focused task. The educator isn't writing prose or engineering prompts. They're making clinical and pedagogical decisions.

### Step 2: System expands the template (automated)

The system generates:
- A full patient simulation prompt
- Evaluation criteria
- 3 sample patient instances (for review)

### Step 3: Educator reviews expansions (30-60 minutes)

The educator reviews the 3 generated scenarios:
- Are the medical facts correct?
- Does the patient behave as intended?
- Would the evaluation criteria catch the right errors?

If something's wrong, they either adjust the thin template or flag a specific fact that needs pinning.

### Step 4: Template enters production

After review, the template is marked as approved. Runtime expansion generates a fresh scenario for each student session.

### Ongoing: Monitor and correct

Student-flagged issues and educator reviews feed back into template refinements. Templates are living documents, but adjustments are minor (adding a pinned fact, tweaking a safety catch) rather than rewriting hundreds of lines.

---

## What About the Full-Detail Templates Later?

The thin template approach doesn't preclude the current schema. It sequences the work:

1. **MVP (thin templates):** 15-25 thin templates, runtime expansion, checklist evaluation. Proves the concept works. Cost: $6,000-$15,000.

2. **Validation phase:** Run the validation study. Compare checklist evaluation to expert pharmacist assessment. Determine whether more template detail improves evaluation accuracy.

3. **If validation shows thin templates are sufficient:** Stay with thin templates. Invest in more scenarios rather than deeper detail per scenario.

4. **If validation shows detailed rubrics improve assessment:** Selectively upgrade high-stakes templates (OSCE scenarios) to the full schema. Use data from the validation study to determine *which* additional detail actually matters, rather than guessing upfront.

This is a data-driven approach to template complexity. The current plan guesses at what level of detail is needed. The thin template approach lets you find out.

---

## Summary

| | Current approach | Thin template approach |
|---|---|---|
| **Expert work** | Author comprehensive clinical reference per scenario | Author clinical and pedagogical decisions per scenario |
| **Template size** | ~200 lines JSON | ~60 lines YAML |
| **Expert time per template** | 8-15 hours | 2-3 hours |
| **Templates for MVP** | 50-100 (aspirational) | 15-25 (sufficient) |
| **Total content cost** | $60,000-$375,000 | $6,000-$15,000 |
| **Clinical accuracy** | Pre-computed in template | Correct answer pinned; detail generated at runtime |
| **Evaluation method** | Detailed rubric with marks | Binary checklist (rubric added post-validation) |
| **When to use full schema** | From the start | After validation study identifies which detail matters |

The fundamental shift: stop asking pharmacist educators to be technical writers producing hundreds of lines of structured JSON. Ask them to be *designers* making clinical and pedagogical decisions in 60 lines of YAML. Let the LLM handle the medical knowledge it already has. Validate the output rather than trying to pre-specify it.

The templates were over-engineered because accuracy felt like it demanded completeness. It doesn't. Accuracy demands that the correct answer is unambiguous, that critical failures are defined, and that the patient behaves as designed. Everything else is supporting detail that modern LLMs can supply reliably for well-established OTC pharmacology.
