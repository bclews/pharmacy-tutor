# Gap: Evaluation Reliability

The evaluation engine is central to the product's value proposition. If the feedback isn't trustworthy, the product fails — regardless of how good the simulation is. The current design has significant unexamined risks.

## 1. The Circular Evaluation Problem

The current architecture uses an LLM to:
1. Simulate the patient (generate conversation)
2. Track student actions in real-time (analyse each student message)
3. Generate the final evaluation and feedback

This means **the same AI system is both the test and the examiner**. In educational assessment, this is called a validity problem.

**Concrete risk:** The LLM might systematically fail to detect certain types of student errors, or might over-credit certain communication styles. Because the same system generates the conversation and evaluates it, these biases would be invisible.

**Example:** If the LLM's patient persona accidentally volunteers medication information (breaking the template rules), and then the evaluation engine gives the student credit for "asking about medications," neither the student nor the system would know the assessment was invalid.

## 2. No Validation Against Human Experts

The documents describe "Golden Records" for regression testing of the system prompt, but there is no plan to validate the evaluation engine itself against human expert assessment.

**What academic institutions will ask:**
- "What is the inter-rater reliability between your AI evaluator and a human expert?"
- "Has the evaluation rubric been validated?"
- "What's the false positive rate (students who pass but shouldn't) and false negative rate (students who fail but shouldn't)?"

**What you need:** A formal validation study where:
1. Human expert pharmacist educators assess recorded sessions using the same rubric
2. The AI evaluation engine assesses the same sessions
3. You calculate Cohen's kappa (inter-rater agreement) between AI and human
4. You report sensitivity and specificity for pass/fail decisions

This study doesn't need to be enormous — 30-50 sessions rated by 2-3 experts and the AI would be sufficient for a preliminary validation. But it needs to exist before any university will take the assessment function seriously.

## 3. Checklist Evaluation Is Strong; Communication Assessment Is Weak

The evaluation design has two modes:

**Checklist-based (strong):** "Did the student ask about medications? Yes/No." This is objective, binary, and verifiable from the transcript. This will be reliable.

**LLM-assessed communication (weak):** "Rate the student's rapport on a 0-3 scale." This depends entirely on the LLM's judgment, which is:
- Not validated against human assessment
- Potentially biased by writing style (confident writers may score higher regardless of actual counselling quality)
- Not reproducible (the same conversation might get different scores on different runs)

**Recommendation:** For the MVP, lean heavily on checklist-based evaluation. Report communication scores as "indicative" or "for reflection" only, not as part of a pass/fail determination. This is honest and defensible. Save the LLM communication assessment for when you have validation data.

## 4. Real-Time Tracking Cost and Reliability

The `EvaluationEngine.track_student_action()` method sends every student message through an LLM to classify what the student asked/recommended/counselled. At scale:

- **Cost:** Every student message triggers a separate LLM API call for classification. A 10-minute session might have 15-20 student messages. That's 15-20 LLM calls per session just for tracking, in addition to the patient simulation calls.
- **Latency:** These tracking calls run in parallel with the patient response generation, but they still add server load and API costs.
- **Reliability:** LLM classification of free-text student messages is imperfect. A student who asks "so are you taking anything at the moment?" might or might not be classified as asking about medications, depending on the LLM's interpretation.

**Alternative approach for MVP:** Instead of real-time LLM classification of every message, consider doing a single post-session evaluation pass over the full transcript. This is:
- Cheaper (one LLM call instead of 15-20)
- More accurate (the LLM has full conversation context)
- Simpler to implement

You can add real-time tracking later if you need it for live safety catches.

## 5. The "Teaching Incorrect Information" Risk

This is the highest-stakes reliability concern. If the AI patient provides incorrect medical information during the roleplay, the student may learn the wrong thing. Specifically:

- The patient might state a drug dose incorrectly
- The patient might fail to mention a contraindication that the template specifies
- The patient might accept an incorrect recommendation without triggering the safety catch

The safety catch mechanism depends on the LLM reliably detecting when a student recommends something contraindicated. But LLMs are not 100% reliable at entity extraction from free text. A student who says "I'd suggest something like Nurofen" might not trigger a safety catch if the LLM doesn't connect "Nurofen" to "ibuprofen" to the contraindicated list.

**Mitigation:** For the MVP, consider a deterministic validation layer that runs alongside the LLM. When the student sends a message, do a keyword/fuzzy-match scan against the contraindicated product list before the LLM response is generated. If there's a match, force the safety catch response regardless of what the LLM would have said.
