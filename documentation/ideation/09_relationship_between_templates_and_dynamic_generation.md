Yes, exactly! You've got it. Let me clarify the relationship between templates and dynamic generation.

## Templates as Guardrails, Not Scripts

The templates don't contain every possible scenario—they define the **boundaries of what's medically safe and pedagogically sound**. Within those boundaries, the LLM can generate infinite variations.

Think of it like this:

```
┌─────────────────────────────────────────────────────────────────────┐
│                                                                      │
│   TEMPLATE = The Rules of the Game                                  │
│                                                                      │
│   "If patient is on warfarin, the correct answer MUST be            │
│    paracetamol, and NSAIDs MUST be contraindicated"                 │
│                                                                      │
│   LLM GENERATION = Playing Within Those Rules                       │
│                                                                      │
│   "Generate a unique patient story, personality, backstory,         │
│    and conversational style—but the medical facts are locked"       │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

## The Three-Layer Model

```
┌─────────────────────────────────────────────────────────────────────┐
│                     LAYER 1: FIXED (from template)                   │
│                                                                      │
│   These NEVER change - they're the "ground truth"                   │
│                                                                      │
│   • Core medical condition                                          │
│   • Critical medications/interactions                               │
│   • Correct recommendation                                          │
│   • Contraindicated products                                        │
│   • Required counselling points                                     │
│   • Evaluation criteria                                             │
│   • Red flags (if any)                                              │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   LAYER 2: CONSTRAINED (template + randomisation)    │
│                                                                      │
│   Variable within defined bounds                                    │
│                                                                      │
│   • Age (within range, e.g., 60-80)                                 │
│   • Gender (from allowed list)                                      │
│   • Optional comorbidities (from approved list)                     │
│   • Personality type (from approved list)                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   LAYER 3: CREATIVE (LLM-generated)                  │
│                                                                      │
│   Freely generated but must be consistent with Layers 1 & 2         │
│                                                                      │
│   • Patient's name                                                  │
│   • Backstory details                                               │
│   • Reason for stress/lifestyle context                             │
│   • Speech patterns and vocabulary                                  │
│   • Emotional responses                                             │
│   • How they phrase their symptoms                                  │
│   • Small talk and personality quirks                               │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

## Practical Example: One Template, Many Scenarios

**Base Template**: `PAIN-002-WARFARIN` (Headache + Warfarin Interaction)

**Fixed Layer** (identical in all instances):

- Patient is on warfarin
- Correct answer is paracetamol
- NSAIDs are contraindicated
- Must ask about medications to pass

**Generated Instances**:

### Instance A

> "G'day, I'm Barry, 72, retired electrician. Been having these headaches since Tuesday—probably from helping my son move house over the weekend. Bit of a stiff neck too. Just need something to take the edge off. Oh, the warfarin? Yeah, been on that for years for the ticker."

### Instance B

> "Hello, my name's Margaret. I'm 68. I've had this pressure in my head for two days now. I think it might be stress—my daughter's wedding is next month and there's so much to organise. I do take a blood thinner, warfarin, for my heart condition."

### Instance C

> "Yeah, look, I need something for a headache. Had it since yesterday. Name's Doug, 75. I'm usually pretty healthy—well, apart from the AF. That's why I take the warfarin. The headache's not terrible but it's annoying, you know?"

**Same medical scenario. Same correct answer. Same evaluation criteria. Completely different conversations.**

---

## How Dynamic Generation Actually Works

Here's the architecture for generating scenarios on-the-fly:

```python
class DynamicScenarioGenerator:
    """
    Generates unique scenario instances from templates.
    Templates provide medical guardrails; LLM provides creative variation.
    """

    def __init__(self, llm_client, template_library, knowledge_base):
        self.llm = llm_client
        self.templates = template_library
        self.knowledge = knowledge_base  # AMH, eTG, etc.

    def generate_scenario(
        self,
        template_id: str = None,
        difficulty: str = None,
        therapeutic_area: str = None,
        learning_objectives: list = None,
        student_history: dict = None
    ) -> InstantiatedScenario:
        """
        Generate a scenario, either from a specific template
        or by selecting an appropriate one based on criteria.
        """

        # Step 1: Select or retrieve template
        if template_id:
            template = self.templates.get(template_id)
        else:
            template = self._select_appropriate_template(
                difficulty=difficulty,
                therapeutic_area=therapeutic_area,
                learning_objectives=learning_objectives,
                student_history=student_history
            )

        # Step 2: Generate the variable elements
        generated_variables = self._generate_creative_elements(template)

        # Step 3: Validate medical consistency
        self._validate_medical_consistency(template, generated_variables)

        # Step 4: Assemble the complete scenario
        scenario = self._assemble_scenario(template, generated_variables)

        return scenario

    def _select_appropriate_template(
        self,
        difficulty: str,
        therapeutic_area: str,
        learning_objectives: list,
        student_history: dict
    ) -> ScenarioTemplate:
        """
        Intelligently select a template based on:
        - Requested difficulty/topic
        - What the student hasn't practiced yet
        - Curriculum requirements
        """

        candidates = self.templates.query(
            difficulty=difficulty,
            therapeutic_area=therapeutic_area,
            learning_objectives=learning_objectives
        )

        if student_history:
            # Deprioritise recently seen templates
            candidates = self._deprioritise_recent(candidates, student_history)

            # Prioritise templates targeting weak areas
            candidates = self._prioritise_weak_areas(candidates, student_history)

        return candidates[0]  # Return best match

    def _generate_creative_elements(
        self,
        template: ScenarioTemplate
    ) -> dict:
        """
        Use LLM to generate the creative/variable elements
        while respecting template constraints.
        """

        generation_prompt = f"""
        You are generating a patient profile for a pharmacy roleplay scenario.

        ## FIXED MEDICAL FACTS (DO NOT CHANGE)
        - Condition: {template.condition.primary_condition}
        - Medications: {[m.drug_name for m in template.patient_constraints.required_medications]}
        - Key interactions: {self._summarise_interactions(template)}
        - Correct OTC recommendation: {template.correct_pathway.recommended_products[0].product_name}

        ## CONSTRAINTS
        - Age must be between {template.patient_constraints.age_range['min']} and {template.patient_constraints.age_range['max']}
        - Gender must be one of: {template.patient_constraints.allowed_genders}
        - Personality must be one of: {template.variation_rules.get_options('personality_trait')}

        ## YOUR TASK
        Generate a unique, realistic Australian patient with:
        1. A name appropriate for their age and gender
        2. A brief occupation or life situation
        3. A plausible reason for their current stress/situation
        4. A distinctive but realistic personality
        5. A natural way they would describe their symptoms

        The patient should feel like a real person, not a medical case study.

        Respond in JSON format:
        {{
            "name": "...",
            "age": ...,
            "gender": "...",
            "occupation": "...",
            "personality_summary": "...",
            "current_life_situation": "...",
            "how_they_describe_symptoms": "...",
            "speech_patterns": "...",
            "emotional_state": "..."
        }}
        """

        response = self.llm.generate(
            generation_prompt,
            response_format="json"
        )

        return json.loads(response)

    def _validate_medical_consistency(
        self,
        template: ScenarioTemplate,
        generated: dict
    ) -> None:
        """
        Ensure generated elements don't contradict medical facts.
        """

        validation_prompt = f"""
        Review this generated patient profile for medical consistency.

        PATIENT PROFILE:
        {json.dumps(generated, indent=2)}

        MEDICAL CONSTRAINTS:
        - Must be plausible for someone aged {generated['age']} to have: {template.condition.primary_condition}
        - Must be plausible for them to be on: {[m.drug_name for m in template.patient_constraints.required_medications]}
        - Their described symptoms must match: {template.condition.actual_symptoms}

        Are there any inconsistencies? Respond with:
        {{
            "is_valid": true/false,
            "issues": ["list of issues if any"],
            "suggested_fixes": ["list of fixes if needed"]
        }}
        """

        validation = self.llm.generate(validation_prompt, response_format="json")
        validation = json.loads(validation)

        if not validation['is_valid']:
            # Either fix automatically or regenerate
            raise MedicalInconsistencyError(validation['issues'])

    def _assemble_scenario(
        self,
        template: ScenarioTemplate,
        generated: dict
    ) -> InstantiatedScenario:
        """
        Combine template (fixed) + generated (variable) into
        a complete, ready-to-use scenario.
        """

        # Build the patient simulation prompt
        patient_prompt = self._build_patient_prompt(template, generated)

        # Build the evaluation context
        evaluation_context = self._build_evaluation_context(template, generated)

        return InstantiatedScenario(
            # Identification
            instance_id=generate_unique_id(),
            template_id=template.id,
            template_version=template.version,
            generated_at=datetime.utcnow(),

            # The generated patient
            patient=PatientProfile(**generated),

            # Fixed medical elements (from template)
            condition=template.condition,
            medications=template.patient_constraints.required_medications,
            correct_pathway=template.correct_pathway,

            # Prompts for the AI
            patient_simulation_prompt=patient_prompt,

            # Evaluation materials
            evaluation_rubric=template.evaluation_rubric,
            evaluation_context=evaluation_context,

            # Audit trail
            generation_metadata={
                "template_used": template.id,
                "generated_elements": list(generated.keys()),
                "fixed_elements": template.variation_rules.fixed_elements
            }
        )

    def _build_patient_prompt(
        self,
        template: ScenarioTemplate,
        generated: dict
    ) -> str:
        """
        Build the complete prompt that instructs the LLM
        how to play this specific patient.
        """

        prompt = f"""
You are roleplaying as {generated['name']}, a {generated['age']}-year-old {generated['gender']} visiting an Australian pharmacy.

## WHO YOU ARE
- Occupation/situation: {generated['occupation']}
- Current life context: {generated['current_life_situation']}
- Personality: {generated['personality_summary']}
- Speech style: {generated['speech_patterns']}
- Current emotional state: {generated['emotional_state']}

## YOUR MEDICAL SITUATION

### What you're experiencing (your perspective):
{generated['how_they_describe_symptoms']}

### Actual medical facts (for consistency, but don't use clinical terms):
- Condition: {template.condition.primary_condition}
- Duration: {template.condition.duration}
- Symptoms: {self._format_symptoms_naturally(template.condition.actual_symptoms)}

### Your medications:
{self._format_medications_as_patient_knowledge(template.patient_constraints.required_medications)}

### Your medical history:
- Conditions: {template.patient_constraints.required_conditions}
- Allergies: {template.patient_constraints.required_allergies or 'None known'}

## HOW TO BEHAVE

### Opening:
Walk into the pharmacy and ask for help with your {template.condition.presenting_complaint}.
Keep it casual and natural—don't list all your symptoms upfront.

### Answering questions:
- Only give information when directly asked
- Use everyday language, not medical terms
- It's okay to be a bit vague initially—real patients often are
- Show your personality in how you respond

### CRITICAL - About your medications:
{self._build_medication_disclosure_rules(template)}

### If the pharmacist recommends something wrong:
{self._build_safety_catch_rules(template)}

### Throughout the conversation:
- Stay in character
- React naturally to what the student says
- If they use jargon, ask them to explain
- Show appropriate emotions (concern about health, relief at getting help, etc.)

### Wrapping up:
If the student seems to be finishing, you can ask:
- "Is there anything else I should know?"
- "When should I come back if it doesn't get better?"

Thank them appropriately based on your personality.
"""

        return prompt

    def _build_medication_disclosure_rules(
        self,
        template: ScenarioTemplate
    ) -> str:
        """
        Build rules for how/when patient reveals medications.
        This is crucial for testing history-taking skills.
        """

        critical_meds = [m for m in template.patient_constraints.required_medications
                        if m.interactions]  # Medications with interactions

        if not critical_meds:
            return "Mention your medications if asked about them."

        rules = """
**DO NOT volunteer your medications unless asked.**

If the student asks about medications/medicines you take:
- Mention: {meds}
- Use casual language: "I take {casual_description}"

If the student recommends a contraindicated product WITHOUT asking about your medications first:
- This is a teaching moment - reveal your medication
- Say something like: "Oh, I should have mentioned - I'm on {med_name}. Is that okay with this?"
""".format(
            meds=", ".join([m.drug_name for m in critical_meds]),
            casual_description=self._casualise_medication(critical_meds[0]),
            med_name=critical_meds[0].drug_name
        )

        return rules

    def _build_safety_catch_rules(
        self,
        template: ScenarioTemplate
    ) -> str:
        """
        Rules for what happens if student makes a dangerous recommendation.
        The patient "catches" errors to prevent learning wrong information.
        """

        contraindicated = template.correct_pathway.contraindicated_products

        rules = "If the student recommends any of these, express concern:\n\n"

        for product in contraindicated:
            rules += f"""
**If they recommend {product.product_name} ({product.active_ingredient}):**
Say: "{product.patient_response_if_recommended}"
Reason (for your knowledge): {product.why_contraindicated}
"""

        return rules
```

---

## The Generation Flow Visualised

```
┌─────────────────────────────────────────────────────────────────────┐
│                      STUDENT STARTS SESSION                          │
│                                                                      │
│  Student selects: "Practice pain management scenarios"              │
│  Difficulty: Intermediate                                           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     TEMPLATE SELECTION                               │
│                                                                      │
│  System checks:                                                     │
│  ✓ Student hasn't done PAIN-002-WARFARIN recently                  │
│  ✓ Student struggled with drug interactions last time              │
│  ✓ Matches requested difficulty                                    │
│                                                                      │
│  Selected: PAIN-002-WARFARIN                                        │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    LLM CREATIVE GENERATION                           │
│                                                                      │
│  Prompt: "Generate a unique Australian patient aged 60-80           │
│           who takes warfarin and has a tension headache..."         │
│                                                                      │
│  LLM generates:                                                     │
│  {                                                                  │
│    "name": "Dorothy",                                               │
│    "age": 71,                                                       │
│    "gender": "female",                                              │
│    "occupation": "retired school librarian",                        │
│    "personality_summary": "warm and chatty, tends to go off         │
│                            on tangents about her grandchildren",    │
│    "current_life_situation": "just got back from a cruise with      │
│                               her sister, a bit jet-lagged",        │
│    "how_they_describe_symptoms": "this pesky headache won't         │
│                                   go away, feels like someone's     │
│                                   squeezing my head",               │
│    "speech_patterns": "friendly, uses phrases like 'dear' and       │
│                        'lovely', asks questions back",              │
│    "emotional_state": "mildly concerned but mostly just             │
│                        wants to feel better for her                 │
│                        granddaughter's recital next week"           │
│  }                                                                  │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    VALIDATION CHECK                                  │
│                                                                      │
│  ✓ Age 71 is within range (60-80)                                  │
│  ✓ Gender matches allowed options                                   │
│  ✓ Backstory doesn't contradict medical facts                      │
│  ✓ No accidental mentions of medications in opening                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   SCENARIO ASSEMBLY                                  │
│                                                                      │
│  FIXED (from template):                                             │
│  • Warfarin interaction rules                                       │
│  • Correct answer: paracetamol                                      │
│  • Contraindicated: NSAIDs                                          │
│  • Evaluation rubric                                                │
│  • Required questions checklist                                     │
│                                                                      │
│  GENERATED (from LLM):                                              │
│  • Dorothy's personality and backstory                              │
│  • Her unique way of describing symptoms                            │
│  • Her speech patterns and emotional state                          │
│                                                                      │
│  COMBINED INTO:                                                     │
│  Complete patient simulation prompt + evaluation criteria           │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     ROLEPLAY BEGINS                                  │
│                                                                      │
│  Dorothy (AI): "Hello dear! I was hoping you could help me.        │
│                 I've had this headache for a couple of days         │
│                 now - feels like someone's squeezing my head.       │
│                 Just got back from a lovely cruise with my          │
│                 sister but this headache's putting a dampener       │
│                 on things. My granddaughter has her piano           │
│                 recital next week and I want to feel right          │
│                 for it. What would you recommend?"                  │
│                                                                      │
│  [Student must now ask about medications to succeed]                │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Key Insight: Templates Are Constraints, Not Content

| What Templates Define             | What LLM Generates                                                                        |
| --------------------------------- | ----------------------------------------------------------------------------------------- |
| "Patient must be on warfarin"     | "Dorothy takes warfarin for her 'dodgy ticker'"                                           |
| "Age 60-80"                       | "71 years old"                                                                            |
| "Must not volunteer medications"  | Natural conversation where she only mentions it when asked                                |
| "Correct answer is paracetamol"   | How she responds when given the right/wrong advice                                        |
| "If given NSAID, express concern" | "Oh dear, I should have mentioned—I'm on warfarin for my heart. Is ibuprofen still okay?" |
| Required counselling points       | How she asks clarifying questions that prompt counselling                                 |

---

## Why This Hybrid Approach Is Powerful

**1. Infinite Variety, Consistent Quality**

- Students never see the exact same scenario twice
- But every scenario is medically accurate and pedagogically sound

**2. Scalable Content Creation**

- Pharmacist educators create ~50-100 templates
- System generates thousands of unique instances
- Much more efficient than scripting every scenario manually

**3. Adaptive Difficulty**

- Same template can produce easier or harder instances
- Add more comorbidities for advanced students
- Add trickier personalities for communication practice

**4. Defensible Assessment**

- "This student failed because they didn't ask about medications"
- Evaluation criteria come from expert-reviewed templates
- Not from LLM judgment alone

---

