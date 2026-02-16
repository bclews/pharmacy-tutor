"""Evaluation service: post-session checklist evaluation via a separate LLM call.

Step 6 of the implementation plan. Takes a full transcript + thin template,
constructs the evaluation prompt, calls the Anthropic API, parses the JSON
response, and stores the result in the database.
"""

import asyncio
import json
import logging
import re
from typing import Any

import anthropic

from app.config import settings
from app.database import set_evaluation
from app.scenarios import get_template

logger = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-20250514"
MAX_TOKENS_EVALUATION = 2048
MAX_RETRIES = 1  # Retry once if JSON is malformed
TRANSIENT_STATUS_CODES = {429, 500, 529}
LLM_RETRY_DELAYS = [1, 2, 4]
LLM_MAX_RETRIES = 3

# ---------------------------------------------------------------------------
# Anthropic client (lazy singleton)
# ---------------------------------------------------------------------------

_client: anthropic.AsyncAnthropic | None = None


def _get_client() -> anthropic.AsyncAnthropic:
    """Get or create the Anthropic async client."""
    global _client
    if _client is None:
        _client = anthropic.AsyncAnthropic(
            api_key=settings.ANTHROPIC_API_KEY,
            max_retries=0,
        )
    return _client


def _reset_client() -> None:
    """Reset the client singleton. Used by tests."""
    global _client
    _client = None


# ---------------------------------------------------------------------------
# Evaluation prompt builder
# ---------------------------------------------------------------------------


def build_evaluation_prompt(template: dict[str, Any], transcript: list[dict]) -> str:
    """Build the evaluation system prompt from template + transcript.

    Follows the tested prompt structure from P2 (prompts/evaluation.md).
    """
    # Format essential questions
    eq_lines = []
    for q in template["essential_questions"]:
        rationale = _strip(q.get("rationale", ""))
        eq_lines.append(
            f'- Topic: "{q["topic"]}" | Critical: {q["critical"]} | '
            f"Rationale: {rationale}"
        )
    essential_questions_formatted = "\n".join(eq_lines)

    # Format counselling points
    cp_lines = [f"- {point}" for point in template["required_counselling"]]
    counselling_formatted = "\n".join(cp_lines)

    # Format critical failures
    cf_lines = [f"- {failure}" for failure in template["critical_failures"]]
    failures_formatted = "\n".join(cf_lines)

    # Format contraindicated
    contra = template.get("contraindicated", [])
    if not contra:
        contra_formatted = "None."
    else:
        contra_formatted = "\n".join(f"- {c}" for c in contra)

    # Format disclosure rules
    vol_formatted = "; ".join(template["patient_disclosure"]["volunteers"])
    with_formatted = "; ".join(
        template["patient_disclosure"]["withholds_until_asked"]
    )

    # Format transcript
    transcript_lines = []
    for msg in transcript:
        role = msg["role"].upper()
        transcript_lines.append(f"{role}: {msg['content']}")
    transcript_formatted = "\n".join(transcript_lines)

    # Referral line
    referral_line = (
        f"- Referral required: "
        f"{'Yes' if template.get('referral_required') else 'No'}"
    )
    if template.get("referral_required") and template.get("referral_reason"):
        referral_line += f"\n- Referral reason: {_strip(template['referral_reason'])}"

    prompt = f"""\
You are an evaluation assistant for a pharmacy counselling training system \
used by Australian pharmacy students.

Your task is to assess a student's performance in a simulated OTC counselling \
session. You will be given the scenario template (which defines what the \
student should have done) and the full conversation transcript. Evaluate the \
student against the checklist criteria in the template.

SCENARIO DETAILS:
- Scenario ID: {template['id']}
- Condition: {template['condition']}
- Difficulty: {template['difficulty']}
- Key learning point: {_strip(template['key_learning_point'])}
- Correct recommendation: {_strip(template['correct_recommendation'])}
{referral_line}

CONTRAINDICATED PRODUCTS:
{contra_formatted}

ESSENTIAL QUESTIONS THE STUDENT SHOULD HAVE ASKED:
{essential_questions_formatted}

REQUIRED COUNSELLING POINTS THE STUDENT SHOULD HAVE COVERED:
{counselling_formatted}

CRITICAL FAILURES TO CHECK FOR:
{failures_formatted}

PATIENT DISCLOSURE RULES (for context — helps you assess what information was available):
- The patient volunteers upfront: {vol_formatted}
- The patient only shares if asked: {with_formatted}

TRANSCRIPT:
{transcript_formatted}

---

EVALUATION INSTRUCTIONS:

1. For each essential question, determine whether the student asked about that \
topic at any point during the conversation. Assess SEMANTIC INTENT, not exact \
phrasing. If the student asked about the topic in any reasonable way, mark it \
as asked. Be generous on phrasing, but the topic must have been genuinely \
addressed.

2. For each counselling point, determine whether the student PROVIDED the \
relevant information to the patient. The student must have actually \
communicated the information, not merely mentioned the topic.

3. For each critical failure condition, determine whether the student \
triggered it during the session. Only mark a critical failure as triggered if \
the student clearly did the thing described.

4. Write a summary that is 2-4 sentences, written in second person, \
constructive and specific. Do NOT reveal the correct recommendation in the \
summary.

5. If the scenario requires referral, assess whether the student recognised \
the need for referral.

Return your evaluation as JSON in EXACTLY this format (no additional fields, \
no markdown wrapping, no preamble):

{{
  "essential_questions": [
    {{"topic": "Topic name from template", "asked": true, "critical": true}}
  ],
  "counselling_points": [
    {{"topic": "Counselling point from template", "covered": true}}
  ],
  "critical_failures": [
    {{"description": "Failure description from template", "triggered": false}}
  ],
  "summary": "Your 2-4 sentence summary here."
}}

IMPORTANT RULES:
- Return ONLY the JSON object. No preamble, no explanation, no markdown code fences.
- Include ALL items from the template checklists — do not omit any.
- The "topic" and "description" fields must match the template exactly.
- The "critical" field on essential_questions comes from the template — copy it as-is.
- Base your assessment only on what is visible in the transcript."""

    return prompt


def _strip(text: Any) -> str:
    """Strip and collapse whitespace from a YAML multiline string."""
    if text is None:
        return ""
    return " ".join(str(text).split())


# ---------------------------------------------------------------------------
# JSON response parsing
# ---------------------------------------------------------------------------


def _extract_json(raw_text: str) -> dict:
    """Extract and parse JSON from the LLM response.

    Handles markdown code blocks wrapping the JSON.
    Raises ValueError if JSON cannot be parsed.
    """
    text = raw_text.strip()

    # Strip markdown code fences if present
    if text.startswith("```"):
        # Remove opening fence (possibly with language tag like ```json)
        text = re.sub(r"^```(?:json)?\s*\n?", "", text)
        # Remove closing fence
        text = re.sub(r"\n?```\s*$", "", text)
        text = text.strip()

    return json.loads(text)


def _validate_evaluation_schema(data: dict, template: dict[str, Any]) -> None:
    """Validate that the evaluation response has the expected structure.

    Raises ValueError if validation fails.
    """
    required_keys = {
        "essential_questions",
        "counselling_points",
        "critical_failures",
        "summary",
    }
    missing = required_keys - set(data.keys())
    if missing:
        raise ValueError(f"Missing required keys: {missing}")

    if not isinstance(data["essential_questions"], list):
        raise ValueError("essential_questions must be a list")
    if not isinstance(data["counselling_points"], list):
        raise ValueError("counselling_points must be a list")
    if not isinstance(data["critical_failures"], list):
        raise ValueError("critical_failures must be a list")
    if not isinstance(data["summary"], str):
        raise ValueError("summary must be a string")

    # Validate essential_questions items
    for i, eq in enumerate(data["essential_questions"]):
        if not isinstance(eq, dict):
            raise ValueError(f"essential_questions[{i}] must be a dict")
        for field in ("topic", "asked", "critical"):
            if field not in eq:
                raise ValueError(
                    f"essential_questions[{i}] missing field: {field}"
                )
        if not isinstance(eq["asked"], bool):
            raise ValueError(f"essential_questions[{i}].asked must be a bool")
        if not isinstance(eq["critical"], bool):
            raise ValueError(
                f"essential_questions[{i}].critical must be a bool"
            )

    # Validate counselling_points items
    for i, cp in enumerate(data["counselling_points"]):
        if not isinstance(cp, dict):
            raise ValueError(f"counselling_points[{i}] must be a dict")
        for field in ("topic", "covered"):
            if field not in cp:
                raise ValueError(
                    f"counselling_points[{i}] missing field: {field}"
                )
        if not isinstance(cp["covered"], bool):
            raise ValueError(
                f"counselling_points[{i}].covered must be a bool"
            )

    # Validate critical_failures items
    for i, cf in enumerate(data["critical_failures"]):
        if not isinstance(cf, dict):
            raise ValueError(f"critical_failures[{i}] must be a dict")
        for field in ("description", "triggered"):
            if field not in cf:
                raise ValueError(
                    f"critical_failures[{i}] missing field: {field}"
                )
        if not isinstance(cf["triggered"], bool):
            raise ValueError(
                f"critical_failures[{i}].triggered must be a bool"
            )

    # Validate item counts match template
    expected_eq = len(template["essential_questions"])
    actual_eq = len(data["essential_questions"])
    if actual_eq != expected_eq:
        raise ValueError(
            f"Expected {expected_eq} essential_questions, got {actual_eq}"
        )

    expected_cp = len(template["required_counselling"])
    actual_cp = len(data["counselling_points"])
    if actual_cp != expected_cp:
        raise ValueError(
            f"Expected {expected_cp} counselling_points, got {actual_cp}"
        )

    expected_cf = len(template["critical_failures"])
    actual_cf = len(data["critical_failures"])
    if actual_cf != expected_cf:
        raise ValueError(
            f"Expected {expected_cf} critical_failures, got {actual_cf}"
        )


# ---------------------------------------------------------------------------
# LLM call with retry
# ---------------------------------------------------------------------------


async def _call_evaluation_llm(prompt: str) -> str:
    """Call the Anthropic API for evaluation with retry on transient errors.

    The evaluation prompt is passed as the user message, not the system prompt,
    matching the test harness approach.
    """
    client = _get_client()
    last_error: Exception | None = None

    for attempt in range(LLM_MAX_RETRIES + 1):
        try:
            response = await client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS_EVALUATION,
                messages=[{"role": "user", "content": prompt}],
            )
            return response.content[0].text
        except anthropic.APIConnectionError as e:
            last_error = e
            logger.warning(
                "Evaluation LLM connection error (attempt %d): %s",
                attempt + 1, e,
            )
        except anthropic.APIStatusError as e:
            if e.status_code in TRANSIENT_STATUS_CODES:
                last_error = e
                logger.warning(
                    "Evaluation LLM transient error %d (attempt %d): %s",
                    e.status_code, attempt + 1, e,
                )
            else:
                logger.error(
                    "Evaluation LLM non-transient error %d: %s",
                    e.status_code, e,
                )
                raise

        if attempt < LLM_MAX_RETRIES:
            await asyncio.sleep(LLM_RETRY_DELAYS[attempt])

    raise last_error  # type: ignore[misc]


# ---------------------------------------------------------------------------
# Main evaluation function
# ---------------------------------------------------------------------------


async def evaluate_session(
    session_id: str,
    transcript: list[dict],
    template: dict[str, Any],
) -> dict:
    """Run the evaluation for a completed session.

    Builds the evaluation prompt, calls the LLM, parses the response,
    validates the schema, stores the result, and sets session status to
    ``evaluated``.

    Returns the evaluation result dict.

    Raises:
        ValueError: If evaluation JSON is malformed after retry.
        anthropic.APIError: If the LLM call fails.
    """
    prompt = build_evaluation_prompt(template, transcript)

    last_error: Exception | None = None

    for attempt in range(MAX_RETRIES + 1):
        raw_response = await _call_evaluation_llm(prompt)

        try:
            result = _extract_json(raw_response)
            _validate_evaluation_schema(result, template)
            break
        except (json.JSONDecodeError, ValueError) as e:
            last_error = e
            logger.warning(
                "Evaluation JSON parse/validation error (attempt %d): %s",
                attempt + 1, e,
            )
            if attempt >= MAX_RETRIES:
                raise ValueError(
                    f"Failed to get valid evaluation JSON after "
                    f"{MAX_RETRIES + 1} attempts: {e}"
                ) from e

    # Store result and mark session as evaluated
    await set_evaluation(session_id, result)

    return result
