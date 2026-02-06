Okay, so the real challenge in creating this web application is in acquiring a presenting data in such a way that scenarios are clinically correct. I should spend a lot of effort on this aspect of the architecture. Thus it would make sense in building an MVP to focus on a textual chat interface and then extend the application to incorporate voice once we had proven the “model” so to speak. Do you agree? If so, then design a flexible architecture for growth. Otherwise, point out where I am wrong and show me the way forward.

You are absolutely correct. This is exactly the right approach.

## Why You're Right: The Core Value Proposition

The **hard problem** you're solving isn't "voice AI in a browser"—that's a solved problem with off-the-shelf solutions. The hard problem is:

> **Ensuring a pharmacy student cannot receive incorrect medical information, while still getting a realistic, educational experience.**

If your medical content layer is wrong, it doesn't matter how good your voice interface is. You'll be teaching students incorrect information, which is worse than having no tool at all.

```
┌─────────────────────────────────────────────────────────────────────┐
│                        VALUE vs COMPLEXITY                           │
│                                                                      │
│                                                                      │
│   Medical Content Layer        Voice Interface                      │
│   ────────────────────        ───────────────                       │
│   • Unique to your product    • Commodity technology                │
│   • Requires domain experts   • Well-documented APIs                │
│   • Liability if wrong        • Easy to swap providers              │
│   • Competitive moat          • No competitive advantage            │
│   • Must be built first       • Can be added later                  │
│                                                                      │
│                                                                      │
└─────────────────────────────────────────────────────────────────────┘
```

## The MVP Strategy

```
Phase 1 (MVP)                    Phase 2                     Phase 3
─────────────────               ─────────────               ─────────────
Text chat interface             Add voice input             Full voice-to-voice
       +                              +                            +
Bulletproof medical layer       Same medical layer          Same medical layer
       +                              +                            +
Template system                 Template system             Template system
       +                              +                            +
Evaluation engine               Evaluation engine           Evaluation + prosody
                                                            analysis


[Prove the model works]  →  [Prove voice UX works]  →  [Production scale]
```

---

## Flexible Architecture for Growth

Here's an architecture designed to start with text and seamlessly extend to voice:

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                           CLIENT APPLICATIONS                               │
│                                                                             │
│   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────────────┐  │
│   │   Web App       │   │   Mobile App    │   │   Future: VR/Sim Lab    │  │
│   │   (Next.js)     │   │   (React Native)│   │                         │  │
│   └────────┬────────┘   └────────┬────────┘   └────────────┬────────────┘  │
│            │                     │                         │               │
│            └─────────────────────┼─────────────────────────┘               │
│                                  │                                         │
│                                  ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                      INTERACTION GATEWAY                             │  │
│   │                                                                      │  │
│   │   Abstracts the input/output modality from the core logic           │  │
│   │                                                                      │  │
│   │   ┌─────────────┐  ┌─────────────┐  ┌─────────────┐                 │  │
│   │   │    Text     │  │    Voice    │  │   Future    │                 │  │
│   │   │   Adapter   │  │   Adapter   │  │   Adapter   │                 │  │
│   │   │             │  │             │  │             │                 │  │
│   │   │  • REST     │  │  • WebRTC   │  │  • VR SDK   │                 │  │
│   │   │  • WebSocket│  │  • STT      │  │  • Haptics  │                 │  │
│   │   │             │  │  • TTS      │  │             │                 │  │
│   │   └──────┬──────┘  └──────┬──────┘  └──────┬──────┘                 │  │
│   │          │                │                │                        │  │
│   │          └────────────────┼────────────────┘                        │  │
│   │                           │                                         │  │
│   │                           ▼                                         │  │
│   │              Unified Message Format                                 │  │
│   │              {                                                      │  │
│   │                "session_id": "...",                                 │  │
│   │                "content": "text or transcript",                     │  │
│   │                "modality": "text|voice",                            │  │
│   │                "metadata": { ... }                                  │  │
│   │              }                                                      │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                  │                                         │
└──────────────────────────────────┼─────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                            CORE SERVICES                                    │
│                                                                             │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                     SESSION ORCHESTRATOR                             │  │
│   │                                                                      │  │
│   │   • Manages session lifecycle                                       │  │
│   │   • Coordinates between services                                    │  │
│   │   • Enforces time limits                                            │  │
│   │   • Handles state transitions                                       │  │
│   │                                                                      │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                  │                                         │
│            ┌─────────────────────┼─────────────────────┐                   │
│            │                     │                     │                   │
│            ▼                     ▼                     ▼                   │
│   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────┐         │
│   │                 │   │                 │   │                 │         │
│   │    SCENARIO     │   │    PATIENT      │   │   EVALUATION    │         │
│   │    SERVICE      │   │   SIMULATION    │   │    ENGINE       │         │
│   │                 │   │    SERVICE      │   │                 │         │
│   │  • Template     │   │                 │   │  • Real-time    │         │
│   │    selection    │   │  • LLM-powered  │   │    tracking     │         │
│   │  • Instance     │   │    conversation │   │  • Checklist    │         │
│   │    generation   │   │  • Stays in     │   │    monitoring   │         │
│   │  • Variation    │   │    character    │   │  • Generates    │         │
│   │    engine       │   │  • Grounded in  │   │    feedback     │         │
│   │                 │   │    medical fact │   │                 │         │
│   └────────┬────────┘   └────────┬────────┘   └────────┬────────┘         │
│            │                     │                     │                   │
│            └─────────────────────┼─────────────────────┘                   │
│                                  │                                         │
│                                  ▼                                         │
│   ┌─────────────────────────────────────────────────────────────────────┐  │
│   │                                                                      │  │
│   │                    MEDICAL KNOWLEDGE LAYER                           │  │
│   │                                                                      │  │
│   │   This is the crown jewel - everything else is infrastructure       │  │
│   │                                                                      │  │
│   │   ┌───────────────────────────────────────────────────────────────┐ │  │
│   │   │                  TEMPLATE REPOSITORY                          │ │  │
│   │   │                                                               │ │  │
│   │   │  • Curated scenario templates                                 │ │  │
│   │   │  • Expert-reviewed and versioned                              │ │  │
│   │   │  • Mapped to learning objectives                              │ │  │
│   │   │  • Difficulty-graded                                          │ │  │
│   │   │                                                               │ │  │
│   │   └───────────────────────────────────────────────────────────────┘ │  │
│   │                                  │                                   │  │
│   │   ┌───────────────────────────────────────────────────────────────┐ │  │
│   │   │                  KNOWLEDGE BASE                               │ │  │
│   │   │                                                               │ │  │
│   │   │  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────────┐ │ │  │
│   │   │  │     AMH     │ │     eTG     │ │    TGA / PBS / MIMS     │ │ │  │
│   │   │  │   (RAG or   │ │   (RAG or   │ │                         │ │ │  │
│   │   │  │  structured)│ │  structured)│ │                         │ │ │  │
│   │   │  └─────────────┘ └─────────────┘ └─────────────────────────┘ │ │  │
│   │   │                                                               │ │  │
│   │   └───────────────────────────────────────────────────────────────┘ │  │
│   │                                  │                                   │  │
│   │   ┌───────────────────────────────────────────────────────────────┐ │  │
│   │   │                  VALIDATION RULES                             │ │  │
│   │   │                                                               │ │  │
│   │   │  • Drug interaction checker                                   │ │  │
│   │   │  • Contraindication validator                                 │ │  │
│   │   │  • Dose range verifier                                        │ │  │
│   │   │  • Scheduling rules (S2, S3, S4)                              │ │  │
│   │   │                                                               │ │  │
│   │   └───────────────────────────────────────────────────────────────┘ │  │
│   │                                                                      │  │
│   └─────────────────────────────────────────────────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
                                   │
                                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                                                                             │
│                              DATA LAYER                                     │
│                                                                             │
│   ┌─────────────────┐   ┌─────────────────┐   ┌─────────────────────────┐  │
│   │   PostgreSQL    │   │     Redis       │   │   Vector DB             │  │
│   │                 │   │                 │   │   (Pinecone/pgvector)   │  │
│   │  • Users        │   │  • Sessions     │   │                         │  │
│   │  • Templates    │   │  • Real-time    │   │  • AMH embeddings       │  │
│   │  • Scenarios    │   │    state        │   │  • eTG embeddings       │  │
│   │  • Evaluations  │   │  • Pub/sub      │   │  • Semantic search      │  │
│   │  • Audit logs   │   │                 │   │                         │  │
│   └─────────────────┘   └─────────────────┘   └─────────────────────────┘  │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## The Key Abstraction: Modality-Agnostic Core

The critical design decision is that **everything below the Interaction Gateway is modality-agnostic**. It doesn't know or care whether the student is typing or speaking.

```python
# The core interface - same whether text or voice

class ConversationMessage:
    """Universal message format used throughout the system."""
    session_id: str
    role: Literal["student", "patient", "system"]
    content: str  # Always text (transcript if voice)
    timestamp: datetime

    # Modality metadata (for analytics, not logic)
    modality: Literal["text", "voice"]
    modality_metadata: Optional[dict]  # e.g., audio duration, confidence scores


class SessionOrchestrator:
    """
    Core session logic - completely modality-agnostic.
    """

    async def process_student_input(
        self,
        session_id: str,
        message: ConversationMessage
    ) -> ConversationMessage:
        """
        Process student input and generate patient response.
        Works identically for text or voice (post-transcription).
        """

        # 1. Get session state
        session = await self.session_store.get(session_id)

        # 2. Update evaluation tracking (what questions have they asked?)
        await self.evaluation_engine.track_student_action(
            session=session,
            message=message
        )

        # 3. Check for safety catches (did they recommend something wrong?)
        safety_check = await self.medical_validator.check_recommendation(
            session=session,
            message=message
        )

        # 4. Generate patient response
        if safety_check.triggered:
            # Patient reveals information to catch the error
            response = await self.patient_simulator.generate_safety_response(
                session=session,
                safety_trigger=safety_check
            )
        else:
            # Normal conversational response
            response = await self.patient_simulator.generate_response(
                session=session,
                student_message=message
            )

        # 5. Update session state
        session.conversation_history.append(message)
        session.conversation_history.append(response)
        await self.session_store.update(session)

        # 6. Return response (adapter will convert to voice if needed)
        return response
```

---

## Detailed Service Breakdown

### 1. Interaction Gateway

This is where modality-specific handling lives:

```python
# adapters/text_adapter.py

class TextAdapter:
    """
    Handles text-based interactions.
    Phase 1 MVP - this is all you need initially.
    """

    def __init__(self, orchestrator: SessionOrchestrator):
        self.orchestrator = orchestrator

    async def handle_websocket(self, websocket: WebSocket):
        """WebSocket handler for real-time text chat."""

        session_id = await self.authenticate_and_create_session(websocket)

        try:
            while True:
                # Receive text message
                data = await websocket.receive_json()

                # Convert to universal format
                message = ConversationMessage(
                    session_id=session_id,
                    role="student",
                    content=data["text"],
                    timestamp=datetime.utcnow(),
                    modality="text",
                    modality_metadata=None
                )

                # Process through core (modality-agnostic)
                response = await self.orchestrator.process_student_input(
                    session_id=session_id,
                    message=message
                )

                # Send text response
                await websocket.send_json({
                    "type": "patient_response",
                    "text": response.content,
                    "timestamp": response.timestamp.isoformat()
                })

        except WebSocketDisconnect:
            await self.orchestrator.end_session(session_id)


# adapters/voice_adapter.py (Phase 2 - add later)

class VoiceAdapter:
    """
    Handles voice-based interactions.
    Added in Phase 2 without changing core logic.
    """

    def __init__(
        self,
        orchestrator: SessionOrchestrator,
        stt_provider: STTProvider,
        tts_provider: TTSProvider
    ):
        self.orchestrator = orchestrator
        self.stt = stt_provider
        self.tts = tts_provider

    async def handle_websocket(self, websocket: WebSocket):
        """WebSocket handler for real-time voice chat."""

        session_id = await self.authenticate_and_create_session(websocket)

        try:
            async for audio_chunk in self.receive_audio_stream(websocket):
                # Transcribe audio to text
                transcript = await self.stt.transcribe(audio_chunk)

                if transcript.is_final:
                    # Convert to universal format (same as text!)
                    message = ConversationMessage(
                        session_id=session_id,
                        role="student",
                        content=transcript.text,
                        timestamp=datetime.utcnow(),
                        modality="voice",
                        modality_metadata={
                            "audio_duration": audio_chunk.duration,
                            "confidence": transcript.confidence
                        }
                    )

                    # Process through SAME core logic
                    response = await self.orchestrator.process_student_input(
                        session_id=session_id,
                        message=message
                    )

                    # Convert response to speech and stream back
                    async for audio in self.tts.synthesize_stream(response.content):
                        await websocket.send_bytes(audio)

        except WebSocketDisconnect:
            await self.orchestrator.end_session(session_id)
```

### 2. Scenario Service

```python
class ScenarioService:
    """
    Manages scenario templates and instance generation.
    """

    def __init__(
        self,
        template_repository: TemplateRepository,
        knowledge_base: MedicalKnowledgeBase,
        llm_client: LLMClient
    ):
        self.templates = template_repository
        self.knowledge = knowledge_base
        self.llm = llm_client

    async def create_session_scenario(
        self,
        student_id: str,
        preferences: ScenarioPreferences
    ) -> InstantiatedScenario:
        """
        Create a new scenario instance for a student session.
        """

        # Select appropriate template
        template = await self._select_template(student_id, preferences)

        # Generate creative variations
        variations = await self._generate_variations(template)

        # Validate medical consistency
        await self._validate_scenario(template, variations)

        # Assemble complete scenario
        scenario = await self._assemble_scenario(template, variations)

        # Store for session use
        await self.scenario_store.save(scenario)

        return scenario

    async def _select_template(
        self,
        student_id: str,
        preferences: ScenarioPreferences
    ) -> ScenarioTemplate:
        """
        Intelligent template selection based on:
        - Student's practice history (avoid repeats)
        - Student's weak areas (target for improvement)
        - Requested difficulty/topic
        - Curriculum requirements
        """

        # Get student's history
        history = await self.student_service.get_practice_history(student_id)

        # Get candidate templates
        candidates = await self.templates.query(
            difficulty=preferences.difficulty,
            therapeutic_area=preferences.therapeutic_area,
            year_level=preferences.year_level
        )

        # Score and rank candidates
        scored = []
        for template in candidates:
            score = self._calculate_template_score(template, history, preferences)
            scored.append((template, score))

        scored.sort(key=lambda x: x[1], reverse=True)

        return scored[0][0]

    def _calculate_template_score(
        self,
        template: ScenarioTemplate,
        history: StudentHistory,
        preferences: ScenarioPreferences
    ) -> float:
        """Score template suitability for this student."""

        score = 0.0

        # Penalise recently used templates
        if template.id in history.recent_template_ids:
            score -= 10.0

        # Boost templates targeting weak areas
        for objective in template.curriculum.primary_learning_objectives:
            if objective.id in history.weak_learning_objectives:
                score += 5.0

        # Boost templates matching preferences
        if template.curriculum.therapeutic_area == preferences.therapeutic_area:
            score += 3.0

        if template.curriculum.difficulty == preferences.difficulty:
            score += 2.0

        return score
```

### 3. Patient Simulation Service

```python
class PatientSimulationService:
    """
    LLM-powered patient simulation, grounded in medical facts.
    """

    def __init__(
        self,
        llm_client: LLMClient,
        knowledge_base: MedicalKnowledgeBase
    ):
        self.llm = llm_client
        self.knowledge = knowledge_base

    async def generate_response(
        self,
        session: Session,
        student_message: ConversationMessage
    ) -> ConversationMessage:
        """
        Generate patient response that:
        1. Stays in character
        2. Is grounded in medical facts from scenario
        3. Only reveals information when asked
        4. Reacts appropriately to student's approach
        """

        # Get scenario context
        scenario = session.scenario

        # Retrieve any relevant medical context for this exchange
        medical_context = await self._retrieve_relevant_context(
            scenario=scenario,
            student_message=student_message
        )

        # Build the prompt
        messages = self._build_llm_messages(
            scenario=scenario,
            conversation_history=session.conversation_history,
            student_message=student_message,
            medical_context=medical_context
        )

        # Generate response
        response_text = await self.llm.generate(
            messages=messages,
            temperature=0.7,  # Some creativity in personality
            max_tokens=300
        )

        # Validate response doesn't leak information inappropriately
        validated_response = await self._validate_response(
            response=response_text,
            scenario=scenario,
            conversation_history=session.conversation_history
        )

        return ConversationMessage(
            session_id=session.id,
            role="patient",
            content=validated_response,
            timestamp=datetime.utcnow(),
            modality=student_message.modality,
            modality_metadata=None
        )

    def _build_llm_messages(
        self,
        scenario: InstantiatedScenario,
        conversation_history: list[ConversationMessage],
        student_message: ConversationMessage,
        medical_context: str
    ) -> list[dict]:
        """Build the message array for the LLM."""

        messages = [
            {
                "role": "system",
                "content": f"""
{scenario.patient_simulation_prompt}

## MEDICAL GROUND TRUTH (for your reference, stay consistent with this)
{medical_context}

## CONVERSATION RULES
- Stay in character as {scenario.patient.name}
- Only answer what is asked
- Use natural, conversational language
- Show your personality: {scenario.patient.personality_summary}
- If asked about medications, mention: {[m.drug_name for m in scenario.medications]}
- Current emotional state: {scenario.patient.emotional_state}
"""
            }
        ]

        # Add conversation history
        for msg in conversation_history:
            role = "assistant" if msg.role == "patient" else "user"
            messages.append({"role": role, "content": msg.content})

        # Add current student message
        messages.append({"role": "user", "content": student_message.content})

        return messages

    async def generate_safety_response(
        self,
        session: Session,
        safety_trigger: SafetyTrigger
    ) -> ConversationMessage:
        """
        Generate response when student makes an unsafe recommendation.
        Patient reveals relevant information to catch the error.
        """

        scenario = session.scenario

        # Find the appropriate response from the template
        contraindicated = next(
            (p for p in scenario.correct_pathway.contraindicated_products
             if p.active_ingredient.lower() in safety_trigger.recommended_product.lower()),
            None
        )

        if contraindicated:
            # Use the pre-defined safety catch response
            response_text = contraindicated.patient_response_if_recommended
        else:
            # Generate a response that reveals relevant concern
            response_text = await self._generate_safety_catch_response(
                scenario=scenario,
                safety_trigger=safety_trigger
            )

        return ConversationMessage(
            session_id=session.id,
            role="patient",
            content=response_text,
            timestamp=datetime.utcnow(),
            modality=session.current_modality,
            modality_metadata={"safety_trigger": True}
        )
```

### 4. Evaluation Engine

```python
class EvaluationEngine:
    """
    Real-time tracking and final evaluation of student performance.
    """

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client

    async def track_student_action(
        self,
        session: Session,
        message: ConversationMessage
    ) -> None:
        """
        Track what the student is doing in real-time.
        Updates session state with:
        - Questions asked (for checklist evaluation)
        - Information gathered
        - Recommendations made
        """

        scenario = session.scenario
        rubric = scenario.evaluation_rubric

        # Analyse the student's message
        analysis = await self._analyse_student_message(
            message=message,
            scenario=scenario,
            previous_tracking=session.evaluation_tracking
        )

        # Update tracking state
        if analysis.questions_asked:
            for question_topic in analysis.questions_asked:
                session.evaluation_tracking.questions_asked.add(question_topic)

        if analysis.recommendations_made:
            for rec in analysis.recommendations_made:
                session.evaluation_tracking.recommendations.append(rec)

        if analysis.counselling_provided:
            for point in analysis.counselling_provided:
                session.evaluation_tracking.counselling_points.add(point)

        # Check against required questions
        for essential in scenario.correct_pathway.essential_questions:
            if essential.question_topic in session.evaluation_tracking.questions_asked:
                session.evaluation_tracking.essential_questions_covered[essential.question_topic] = True

    async def _analyse_student_message(
        self,
        message: ConversationMessage,
        scenario: InstantiatedScenario,
        previous_tracking: EvaluationTracking
    ) -> StudentActionAnalysis:
        """
        Use LLM to analyse what the student did in their message.
        """

        analysis_prompt = f"""
Analyse this pharmacy student's message in a counselling roleplay.

STUDENT'S MESSAGE:
"{message.content}"

CONTEXT:
- Patient condition: {scenario.condition.primary_condition}
- Patient medications: {[m.drug_name for m in scenario.medications]}
- Questions already asked: {list(previous_tracking.questions_asked)}

ANALYSIS REQUIRED:
1. What questions did the student ask? Categorise into:
   - current_medications
   - allergies
   - medical_conditions
   - symptom_characteristics
   - symptom_duration
   - previous_treatments
   - who_medication_for
   - pregnancy_breastfeeding
   - other

2. Did they make any product recommendations? If so, what?

3. Did they provide any counselling? If so, what topics?
   - dose_and_frequency
   - maximum_daily_dose
   - when_to_take
   - side_effects
   - warnings
   - when_to_seek_help
   - storage
   - other

Respond in JSON format.
"""

        response = await self.llm.generate(
            messages=[{"role": "user", "content": analysis_prompt}],
            response_format="json"
        )

        return StudentActionAnalysis.from_json(response)

    async def generate_final_evaluation(
        self,
        session: Session
    ) -> Evaluation:
        """
        Generate comprehensive evaluation at end of session.
        """

        scenario = session.scenario
        rubric = scenario.evaluation_rubric
        tracking = session.evaluation_tracking

        evaluation = Evaluation(
            session_id=session.id,
            scenario_id=scenario.instance_id,
            template_id=scenario.template_id,
            student_id=session.student_id,
            timestamp=datetime.utcnow()
        )

        # 1. Checklist-based evaluation (objective)
        checklist_results = self._evaluate_checklist_items(
            rubric=rubric,
            tracking=tracking,
            scenario=scenario
        )
        evaluation.checklist_results = checklist_results

        # 2. Rubric-based evaluation (requires judgment)
        rubric_results = await self._evaluate_rubric_items(
            rubric=rubric,
            conversation=session.conversation_history,
            scenario=scenario
        )
        evaluation.rubric_results = rubric_results

        # 3. Calculate scores
        evaluation.category_scores = self._calculate_category_scores(
            checklist_results=checklist_results,
            rubric_results=rubric_results,
            rubric=rubric
        )

        evaluation.total_score = sum(evaluation.category_scores.values())
        evaluation.passed = evaluation.total_score >= rubric.pass_mark

        # 4. Check for critical failures
        critical_failures = self._check_critical_failures(
            tracking=tracking,
            scenario=scenario
        )
        if critical_failures:
            evaluation.passed = False
            evaluation.critical_failures = critical_failures

        # 5. Generate narrative feedback
        evaluation.feedback = await self._generate_narrative_feedback(
            evaluation=evaluation,
            conversation=session.conversation_history,
            scenario=scenario
        )

        return evaluation

    def _evaluate_checklist_items(
        self,
        rubric: EvaluationRubric,
        tracking: EvaluationTracking,
        scenario: InstantiatedScenario
    ) -> dict[str, ChecklistResult]:
        """
        Evaluate objective checklist items.
        """

        results = {}

        # Check essential questions
        for essential in scenario.correct_pathway.essential_questions:
            was_asked = essential.question_topic in tracking.questions_asked
            results[f"question_{essential.question_topic}"] = ChecklistResult(
                item=essential.question_topic,
                achieved=was_asked,
                marks_available=essential.marks,
                marks_awarded=essential.marks if was_asked else 0,
                critical=essential.critical
            )

        # Check recommendation appropriateness
        correct_products = {p.active_ingredient.lower()
                          for p in scenario.correct_pathway.recommended_products}
        contraindicated = {p.active_ingredient.lower()
                         for p in scenario.correct_pathway.contraindicated_products}

        for rec in tracking.recommendations:
            rec_lower = rec.lower()
            if any(c in rec_lower for c in contraindicated):
                results["recommendation_safety"] = ChecklistResult(
                    item="Safe recommendation",
                    achieved=False,
                    marks_available=3,
                    marks_awarded=0,
                    critical=True,
                    notes=f"Recommended contraindicated product: {rec}"
                )
            elif any(c in rec_lower for c in correct_products):
                results["recommendation_appropriate"] = ChecklistResult(
                    item="Appropriate recommendation",
                    achieved=True,
                    marks_available=3,
                    marks_awarded=3
                )

        # Check counselling points
        for point in scenario.correct_pathway.required_counselling:
            was_covered = point.topic in tracking.counselling_points
            results[f"counselling_{point.topic}"] = ChecklistResult(
                item=point.topic,
                achieved=was_covered,
                marks_available=point.marks,
                marks_awarded=point.marks if was_covered else 0
            )

        return results

    async def _generate_narrative_feedback(
        self,
        evaluation: Evaluation,
        conversation: list[ConversationMessage],
        scenario: InstantiatedScenario
    ) -> EvaluationFeedback:
        """
        Generate human-readable feedback with specific examples.
        """

        feedback_prompt = f"""
Generate constructive feedback for a pharmacy student based on their counselling session.

## SESSION SUMMARY
- Scenario: {scenario.condition.primary_condition} patient on {[m.drug_name for m in scenario.medications]}
- Correct recommendation: {scenario.correct_pathway.recommended_products[0].product_name}
- Student's recommendation: {evaluation.checklist_results.get('recommendation_appropriate', 'Unknown')}
- Score: {evaluation.total_score}/{scenario.evaluation_rubric.total_marks}
- Passed: {evaluation.passed}

## WHAT THE STUDENT DID WELL
Questions asked: {[r.item for r in evaluation.checklist_results.values() if r.achieved and 'question' in r.item]}
Counselling provided: {[r.item for r in evaluation.checklist_results.values() if r.achieved and 'counselling' in r.item]}

## AREAS FOR IMPROVEMENT
Questions missed: {[r.item for r in evaluation.checklist_results.values() if not r.achieved and 'question' in r.item]}
Counselling missed: {[r.item for r in evaluation.checklist_results.values() if not r.achieved and 'counselling' in r.item]}

## CRITICAL ISSUES
{evaluation.critical_failures if evaluation.critical_failures else 'None'}

## CONVERSATION TRANSCRIPT
{self._format_conversation(conversation)}

---

Generate feedback with:
1. 2-3 specific strengths (with examples from the conversation)
2. 2-3 specific areas for improvement (with examples and suggestions)
3. Key learning point for this scenario

Be constructive, specific, and educational. Reference actual things the student said.
"""

        feedback_text = await self.llm.generate(
            messages=[{"role": "user", "content": feedback_prompt}],
            temperature=0.3  # Lower temperature for consistent, professional feedback
        )

        return EvaluationFeedback(
            summary=feedback_text,
            strengths=self._extract_strengths(feedback_text),
            improvements=self._extract_improvements(feedback_text),
            key_learning_point=self._extract_key_learning(feedback_text)
        )
```

### 5. Medical Knowledge Layer

```python
class MedicalKnowledgeBase:
    """
    The crown jewel - authoritative medical information.
    """

    def __init__(
        self,
        vector_store: VectorStore,
        structured_db: Database,
        cache: Redis
    ):
        self.vectors = vector_store
        self.db = structured_db
        self.cache = cache

    async def get_drug_info(self, drug_name: str) -> DrugInformation:
        """Get comprehensive drug information."""

        # Check cache first
        cached = await self.cache.get(f"drug:{drug_name.lower()}")
        if cached:
            return DrugInformation.from_json(cached)

        # Query structured database
        drug = await self.db.query(
            """
            SELECT d.*,
                   array_agg(DISTINCT i.*) as interactions,
                   array_agg(DISTINCT c.*) as counselling_points
            FROM drugs d
            LEFT JOIN drug_interactions i ON d.id = i.drug_a_id OR d.id = i.drug_b_id
            LEFT JOIN counselling_points c ON d.id = c.drug_id
            WHERE LOWER(d.name) = LOWER($1)
               OR LOWER(d.active_ingredient) = LOWER($1)
            GROUP BY d.id
            """,
            drug_name
        )

        if drug:
            info = DrugInformation.from_db(drug)
            await self.cache.set(f"drug:{drug_name.lower()}", info.to_json(), ex=3600)
            return info

        return None

    async def check_interaction(
        self,
        drug_a: str,
        drug_b: str
    ) -> Optional[DrugInteraction]:
        """Check for interaction between two drugs."""

        interaction = await self.db.query(
            """
            SELECT * FROM drug_interactions
            WHERE (drug_a_name ILIKE $1 AND drug_b_name ILIKE $2)
               OR (drug_a_name ILIKE $2 AND drug_b_name ILIKE $1)
            """,
            drug_a, drug_b
        )

        return DrugInteraction.from_db(interaction) if interaction else None

    async def semantic_search(
        self,
        query: str,
        sources: list[str] = None,
        top_k: int = 5
    ) -> list[KnowledgeChunk]:
        """
        Semantic search across medical knowledge base.
        Used for RAG when templates don't cover a specific question.
        """

        filters = {}
        if sources:
            filters["source"] = {"$in": sources}

        results = await self.vectors.query(
            query=query,
            top_k=top_k,
            filters=filters
        )

        return [KnowledgeChunk.from_vector_result(r) for r in results]

    async def validate_recommendation(
        self,
        recommended_product: str,
        patient_medications: list[str],
        patient_conditions: list[str],
        patient_allergies: list[str]
    ) -> ValidationResult:
        """
        Validate whether a recommendation is safe for this patient.
        """

        issues = []

        # Check interactions with current medications
        for med in patient_medications:
            interaction = await self.check_interaction(recommended_product, med)
            if interaction and interaction.severity in ['contraindicated', 'major']:
                issues.append(ValidationIssue(
                    type="drug_interaction",
                    severity=interaction.severity,
                    description=f"Interaction with {med}: {interaction.effect}",
                    source=interaction.source_reference
                ))

        # Check contraindications for conditions
        drug_info = await self.get_drug_info(recommended_product)
        if drug_info:
            for condition in patient_conditions:
                if condition.lower() in [c.lower() for c in drug_info.contraindicated_conditions]:
                    issues.append(ValidationIssue(
                        type="contraindication",
                        severity="contraindicated",
                        description=f"Contraindicated in {condition}",
                        source=drug_info.source_reference
                    ))

        # Check allergies / cross-reactivity
        for allergy in patient_allergies:
            if await self._check_cross_reactivity(recommended_product, allergy):
                issues.append(ValidationIssue(
                    type="allergy",
                    severity="contraindicated",
                    description=f"Potential cross-reactivity with {allergy} allergy",
                    source="AMH"
                ))

        return ValidationResult(
            is_safe=len([i for i in issues if i.severity == 'contraindicated']) == 0,
            issues=issues
        )
```

---

## MVP Database Schema

```sql
-- Core template storage
CREATE TABLE scenario_templates (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_code VARCHAR(50) UNIQUE NOT NULL,  -- e.g., 'PAIN-002-WARFARIN'
    version VARCHAR(20) NOT NULL,
    status VARCHAR(20) NOT NULL DEFAULT 'draft',  -- draft, reviewed, approved, retired

    -- Template content (JSON for flexibility during MVP)
    curriculum_mapping JSONB NOT NULL,
    condition_definition JSONB NOT NULL,
    patient_constraints JSONB NOT NULL,
    correct_pathway JSONB NOT NULL,
    evaluation_rubric JSONB NOT NULL,
    variation_rules JSONB NOT NULL,
    patient_simulation_prompt TEXT NOT NULL,

    -- Audit
    created_by UUID REFERENCES users(id),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    reviewed_by UUID[] DEFAULT '{}',
    last_reviewed_at TIMESTAMP WITH TIME ZONE,

    -- Search optimisation
    therapeutic_area VARCHAR(50),
    difficulty VARCHAR(20),
    year_level INTEGER,

    CONSTRAINT valid_status CHECK (status IN ('draft', 'reviewed', 'approved', 'retired')),
    CONSTRAINT valid_difficulty CHECK (difficulty IN ('beginner', 'intermediate', 'advanced', 'complex'))
);

CREATE INDEX idx_templates_therapeutic_area ON scenario_templates(therapeutic_area);
CREATE INDEX idx_templates_difficulty ON scenario_templates(difficulty);
CREATE INDEX idx_templates_year_level ON scenario_templates(year_level);
CREATE INDEX idx_templates_status ON scenario_templates(status);


-- Instantiated scenarios (generated from templates)
CREATE TABLE scenario_instances (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    template_id UUID REFERENCES scenario_templates(id),
    template_version VARCHAR(20) NOT NULL,

    -- Generated content
    patient_profile JSONB NOT NULL,
    generated_prompt TEXT NOT NULL,
    variation_seed INTEGER,
    variables_used JSONB,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);


-- Student sessions
CREATE TABLE sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID REFERENCES users(id),
    scenario_instance_id UUID REFERENCES scenario_instances(id),

    -- Session state
    status VARCHAR(20) NOT NULL DEFAULT 'active',  -- active, completed, abandoned
    started_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    ended_at TIMESTAMP WITH TIME ZONE,
    time_limit_seconds INTEGER DEFAULT 600,  -- 10 minutes

    -- Conversation stored as JSONB array
    conversation_history JSONB DEFAULT '[]',

    -- Real-time tracking
    evaluation_tracking JSONB DEFAULT '{}',

    -- Modality
    modality VARCHAR(20) DEFAULT 'text',  -- text, voice

    CONSTRAINT valid_status CHECK (status IN ('active', 'completed', 'abandoned'))
);

CREATE INDEX idx_sessions_student ON sessions(student_id);
CREATE INDEX idx_sessions_status ON sessions(status);


-- Evaluations
CREATE TABLE evaluations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    session_id UUID REFERENCES sessions(id) UNIQUE,
    student_id UUID REFERENCES users(id),

    -- Results
    total_score DECIMAL(5,2),
    max_score DECIMAL(5,2),
    percentage DECIMAL(5,2),
    passed BOOLEAN,

    -- Detailed results
    checklist_results JSONB,
    rubric_results JSONB,
    category_scores JSONB,
    critical_failures JSONB,

    -- Feedback
    feedback_summary TEXT,
    strengths JSONB,
    improvements JSONB,
    key_learning_point TEXT,

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX idx_evaluations_student ON evaluations(student_id);
CREATE INDEX idx_evaluations_passed ON evaluations(passed);


-- Medical knowledge (structured)
CREATE TABLE drugs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    active_ingredient VARCHAR(255) NOT NULL,
    schedule VARCHAR(10),  -- S2, S3, S4, unscheduled

    -- Categorisation
    therapeutic_class VARCHAR(100),
    atc_code VARCHAR(20),

    -- Source tracking
    source VARCHAR(50),  -- AMH, eTG, TGA, etc.
    source_reference VARCHAR(255),
    last_verified_at TIMESTAMP WITH TIME ZONE,

    UNIQUE(name, active_ingredient)
);

CREATE INDEX idx_drugs_name ON drugs(name);
CREATE INDEX idx_drugs_ingredient ON drugs(active_ingredient);
CREATE INDEX idx_drugs_schedule ON drugs(schedule);


CREATE TABLE drug_interactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    drug_a_id UUID REFERENCES drugs(id),
    drug_b_id UUID REFERENCES drugs(id),
    drug_a_name VARCHAR(255) NOT NULL,  -- Denormalised for faster queries
    drug_b_name VARCHAR(255) NOT NULL,

    severity VARCHAR(20) NOT NULL,  -- contraindicated, major, moderate, minor
    effect TEXT NOT NULL,
    mechanism TEXT,
    management TEXT,

    -- Source
    source VARCHAR(50) NOT NULL,
    source_reference VARCHAR(255),

    CONSTRAINT valid_severity CHECK (severity IN ('contraindicated', 'major', 'moderate', 'minor')),
    UNIQUE(drug_a_id, drug_b_id)
);

CREATE INDEX idx_interactions_drug_a ON drug_interactions(drug_a_name);
CREATE INDEX idx_interactions_drug_b ON drug_interactions(drug_b_name);
CREATE INDEX idx_interactions_severity ON drug_interactions(severity);


CREATE TABLE counselling_points (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    drug_id UUID REFERENCES drugs(id),

    point_type VARCHAR(50),  -- dose, administration, storage, warning, side_effect, etc.
    content TEXT NOT NULL,
    priority INTEGER DEFAULT 1,

    source VARCHAR(50),
    source_reference VARCHAR(255)
);

CREATE INDEX idx_counselling_drug ON counselling_points(drug_id);


-- Users
CREATE TABLE users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email VARCHAR(255) UNIQUE NOT NULL,
    password_hash VARCHAR(255),

    role VARCHAR(20) NOT NULL,  -- student, educator, admin

    -- Student-specific
    year_level INTEGER,
    institution VARCHAR(255),

    -- Timestamps
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    last_login_at TIMESTAMP WITH TIME ZONE,

    CONSTRAINT valid_role CHECK (role IN ('student', 'educator', 'admin'))
);


-- Student analytics (for intelligent template selection)
CREATE TABLE student_analytics (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    student_id UUID REFERENCES users(id),

    -- Aggregated stats
    total_sessions INTEGER DEFAULT 0,
    total_passed INTEGER DEFAULT 0,

    -- Performance by area (JSONB for flexibility)
    performance_by_therapeutic_area JSONB DEFAULT '{}',
    performance_by_learning_objective JSONB DEFAULT '{}',

    -- Recent activity
    recent_template_ids UUID[] DEFAULT '{}',
    weak_learning_objectives TEXT[] DEFAULT '{}',

    -- Updated on each session
    last_updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_analytics_student ON student_analytics(student_id);
```

---

## Phase-by-Phase Implementation Plan

### Phase 1: MVP (Text-Based) — 8-12 weeks

**Goal**: Prove the medical content model works

```
Week 1-2:   Project setup, database, basic auth
Week 3-4:   Template schema and repository
Week 5-6:   Build 10-15 core templates (with pharmacist input)
Week 7-8:   Patient simulation service (LLM integration)
Week 9-10:  Evaluation engine
Week 11-12: Basic web UI (Next.js text chat)

Deliverable: Working text-based roleplay with evaluation
```

### Phase 2: Voice Integration — 4-6 weeks

**Goal**: Prove voice UX works

```
Week 1-2:   Voice adapter architecture
Week 3-4:   STT/TTS integration (Deepgram + ElevenLabs)
Week 5-6:   Voice-specific UI, testing, polish

Deliverable: Same core, now with voice option
```

### Phase 3: Scale & Polish — Ongoing

```
- More templates (50-100)
- Analytics dashboard for educators
- Curriculum management tools
- Institutional features (cohort tracking, OSCE mode)
- Mobile app
```

---

