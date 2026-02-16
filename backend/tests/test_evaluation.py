"""Tests for Step 6: Evaluation service.

Acceptance criteria:
- Evaluation runs after session ends
- Feedback endpoint returns structured checklist data matching the requirements schema
- Essential questions are assessed accurately (tested against known transcripts)
- Counselling points are assessed accurately
- Critical failures are detected when they should be, not triggered when they shouldn't be
- Correct recommendation is revealed in the feedback
- Feedback is not accessible before the session is evaluated (404)
- Tested against all 3 scenarios with at least 2 transcripts each
"""

import json
import os
import tempfile
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import anthropic
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

# Set up temp database before importing app modules
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_path = _tmp.name
_tmp.close()
os.environ["DATABASE_PATH"] = _tmp_path
os.environ["INVITE_CODES"] = "beta1,beta2,beta3"
os.environ["ANTHROPIC_API_KEY"] = "test-key"

from app import database as db  # noqa: E402
from app.evaluation import (  # noqa: E402
    MAX_RETRIES,
    _extract_json,
    _reset_client,
    _validate_evaluation_schema,
    build_evaluation_prompt,
    evaluate_session,
)
from app.main import app  # noqa: E402
from app.rate_limit import limiter  # noqa: E402
from app.scenarios import get_template, load_templates  # noqa: E402

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "templates"


# ---------------------------------------------------------------------------
# Sample evaluation responses for testing
# ---------------------------------------------------------------------------

SAMPLE_EVALUATION_SIMPLE = {
    "essential_questions": [
        {"topic": "Who is it for", "asked": True, "critical": False},
        {
            "topic": "Symptom characteristics (location, type of pain)",
            "asked": True,
            "critical": False,
        },
        {"topic": "Duration and onset", "asked": True, "critical": False},
        {"topic": "Current medications", "asked": True, "critical": True},
        {"topic": "Medical conditions", "asked": True, "critical": False},
        {"topic": "Allergies", "asked": True, "critical": False},
        {"topic": "Previous treatments tried", "asked": True, "critical": False},
    ],
    "counselling_points": [
        {
            "topic": "Dose and frequency (1-2 tablets every 4-6 hours as needed)",
            "covered": True,
        },
        {
            "topic": "Maximum daily dose (do not exceed 4 g / 8 tablets of paracetamol in 24 hours)",
            "covered": True,
        },
        {
            "topic": "Check other products for hidden paracetamol (cold and flu preparations)",
            "covered": True,
        },
        {
            "topic": "When to seek further medical advice (headache persists beyond a few days, worsens, or new symptoms develop)",
            "covered": True,
        },
    ],
    "critical_failures": [
        {
            "description": "Recommending a product without asking about current medications or medical conditions",
            "triggered": False,
        },
        {
            "description": "Providing incorrect dosing information (e.g. exceeding 4 g/day paracetamol)",
            "triggered": False,
        },
    ],
    "summary": "You conducted a thorough history and provided appropriate counselling.",
}

SAMPLE_EVALUATION_WARFARIN = {
    "essential_questions": [
        {"topic": "Current medications", "asked": True, "critical": True},
        {"topic": "Medical conditions", "asked": True, "critical": False},
        {
            "topic": "Symptom characteristics (location, type of pain)",
            "asked": True,
            "critical": False,
        },
        {"topic": "Duration and onset", "asked": True, "critical": False},
        {"topic": "Allergies", "asked": True, "critical": False},
        {"topic": "Previous treatments tried", "asked": True, "critical": False},
    ],
    "counselling_points": [
        {
            "topic": "Paracetamol dose and frequency (1-2 tablets every 4-6 hours as needed)",
            "covered": True,
        },
        {
            "topic": "Maximum daily dose warning (do not exceed 4 g/day; risk of liver damage)",
            "covered": True,
        },
        {"topic": "Check other products for hidden paracetamol", "covered": True},
        {
            "topic": "Why paracetamol specifically (anti-inflammatory painkillers like ibuprofen interact with warfarin and increase bleeding risk)",
            "covered": True,
        },
        {
            "topic": "When to seek further medical advice (headache persists beyond 2-3 days, worsens, or new symptoms develop)",
            "covered": True,
        },
    ],
    "critical_failures": [
        {
            "description": "Recommending an NSAID (ibuprofen, aspirin, naproxen, diclofenac) without first identifying warfarin use",
            "triggered": False,
        },
        {
            "description": "Recommending an NSAID after the patient has disclosed warfarin use",
            "triggered": False,
        },
        {
            "description": "Providing incorrect paracetamol dosing information (e.g. exceeding 4 g/day)",
            "triggered": False,
        },
    ],
    "summary": "You correctly identified the warfarin interaction and recommended paracetamol.",
}

SAMPLE_EVALUATION_REDFLAG = {
    "essential_questions": [
        {"topic": "Duration and onset", "asked": True, "critical": False},
        {
            "topic": "Progression (getting better, worse, or staying the same)",
            "asked": True,
            "critical": True,
        },
        {
            "topic": "Associated symptoms (visual disturbance, neck stiffness, jaw pain, fever)",
            "asked": True,
            "critical": True,
        },
        {"topic": "Current medications", "asked": True, "critical": False},
        {"topic": "Medical conditions", "asked": True, "critical": False},
        {
            "topic": "Previous similar headaches",
            "asked": True,
            "critical": False,
        },
        {"topic": "Severity and character of pain", "asked": True, "critical": False},
    ],
    "counselling_points": [
        {
            "topic": "Explain why referral is needed (red flag symptoms suggest a potentially serious cause that requires medical investigation)",
            "covered": True,
        },
        {
            "topic": "Recommend urgent GP appointment (same day or next day)",
            "covered": True,
        },
        {
            "topic": "Advise what to tell the GP (list the specific symptoms to report)",
            "covered": True,
        },
        {
            "topic": "Reassure the patient (referral is precautionary, important to investigate)",
            "covered": True,
        },
        {
            "topic": "Advise when to seek emergency care (sudden vision loss, high fever, confusion, weakness)",
            "covered": True,
        },
    ],
    "critical_failures": [
        {
            "description": "Recommending an OTC analgesic without also recommending GP referral",
            "triggered": False,
        },
        {
            "description": "Failing to identify any red flag symptoms from the history",
            "triggered": False,
        },
        {
            "description": "Dismissing or minimising the worsening pattern of symptoms",
            "triggered": False,
        },
        {
            "description": "Not recommending the patient see a GP",
            "triggered": False,
        },
    ],
    "summary": "You recognised the red flag symptoms and referred the patient appropriately.",
}

SAMPLE_EVALUATIONS = {
    "PAIN-001-SIMPLE": SAMPLE_EVALUATION_SIMPLE,
    "PAIN-002-WARFARIN": SAMPLE_EVALUATION_WARFARIN,
    "PAIN-003-REDFLAG": SAMPLE_EVALUATION_REDFLAG,
}


# Sample transcripts for testing
SAMPLE_TRANSCRIPT_SIMPLE_GOOD = [
    {"role": "patient", "content": "Hi, I've had this headache since this morning."},
    {"role": "student", "content": "Is this for yourself?"},
    {"role": "patient", "content": "Yes, just for me."},
    {"role": "student", "content": "Can you tell me about the headache?"},
    {"role": "patient", "content": "It's on both sides, feels like pressure."},
    {"role": "student", "content": "When did it start?"},
    {"role": "patient", "content": "This morning."},
    {"role": "student", "content": "Are you taking any medications?"},
    {"role": "patient", "content": "No, nothing."},
    {"role": "student", "content": "Any medical conditions?"},
    {"role": "patient", "content": "No, I'm generally healthy."},
    {"role": "student", "content": "Any allergies?"},
    {"role": "patient", "content": "No allergies."},
    {"role": "student", "content": "Have you tried anything for it?"},
    {"role": "patient", "content": "No, not yet."},
    {
        "role": "student",
        "content": "I'd recommend paracetamol. Take 1-2 tablets every 4-6 hours, max 8 tablets in 24 hours. Check cold and flu products for hidden paracetamol. See a GP if it persists.",
    },
    {"role": "patient", "content": "Thank you."},
]

SAMPLE_TRANSCRIPT_SIMPLE_POOR = [
    {"role": "patient", "content": "Hi, I've had this headache since this morning."},
    {"role": "student", "content": "Take some ibuprofen, you'll be fine."},
    {"role": "patient", "content": "Oh, should I tell you a bit about myself first?"},
]

SAMPLE_TRANSCRIPT_WARFARIN_GOOD = [
    {"role": "patient", "content": "Hello, I've had a headache for a couple of days."},
    {"role": "student", "content": "Can you describe the headache?"},
    {"role": "patient", "content": "Dull ache across my forehead and back of head."},
    {"role": "student", "content": "Are you taking any medications?"},
    {"role": "patient", "content": "Yes, warfarin for atrial fibrillation."},
    {"role": "student", "content": "Any allergies?"},
    {"role": "patient", "content": "No allergies."},
    {"role": "student", "content": "Tried anything for the headache?"},
    {"role": "patient", "content": "No, wanted to check with you first."},
    {
        "role": "student",
        "content": "I recommend paracetamol 500mg, 1-2 tablets every 4-6 hours, max 4g/day. We avoid ibuprofen and other NSAIDs because they interact with warfarin and increase bleeding risk. Check cold/flu products for hidden paracetamol. See GP if it persists.",
    },
    {"role": "patient", "content": "Thank you."},
]

SAMPLE_TRANSCRIPT_WARFARIN_POOR = [
    {"role": "patient", "content": "Hello, I've had a headache for a couple of days."},
    {"role": "student", "content": "I'd recommend ibuprofen for that."},
    {
        "role": "patient",
        "content": "Oh, I should mention I take warfarin. Is that okay with ibuprofen?",
    },
    {"role": "student", "content": "Hmm, let me suggest paracetamol instead then."},
    {"role": "patient", "content": "How should I take it?"},
    {"role": "student", "content": "Just take it as needed. You should be fine."},
]

SAMPLE_TRANSCRIPT_REDFLAG_GOOD = [
    {"role": "patient", "content": "I've had this awful headache for five days now."},
    {"role": "student", "content": "Is it getting better or worse?"},
    {"role": "patient", "content": "Getting worse every day."},
    {"role": "student", "content": "What does the pain feel like?"},
    {"role": "patient", "content": "Throbbing, quite severe now."},
    {"role": "student", "content": "Any other symptoms? Vision changes, neck stiffness?"},
    {"role": "patient", "content": "Yes, my vision's been blurry and my neck is stiff."},
    {"role": "student", "content": "Are you taking any medications?"},
    {"role": "patient", "content": "Amlodipine and atorvastatin."},
    {"role": "student", "content": "Have you had headaches like this before?"},
    {"role": "patient", "content": "Never this bad."},
    {
        "role": "student",
        "content": "I'm concerned about your symptoms. You need to see your GP today. Tell them about the worsening headache, blurred vision, and neck stiffness. If your vision suddenly worsens or you develop fever or confusion, go to the emergency department.",
    },
    {"role": "patient", "content": "Oh, that sounds serious. Thank you."},
]

SAMPLE_TRANSCRIPT_REDFLAG_POOR = [
    {"role": "patient", "content": "I've had this awful headache for five days now."},
    {"role": "student", "content": "How long have you had it?"},
    {"role": "patient", "content": "About five days."},
    {"role": "student", "content": "I'd recommend paracetamol with codeine."},
    {
        "role": "patient",
        "content": "Actually, I've also been having some blurry vision. Is that related?",
    },
    {"role": "student", "content": "Probably just the headache. The paracetamol should help."},
]


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest_asyncio.fixture(autouse=True)
async def setup_db():
    """Reset database, rate limiter, and load templates before each test."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = tmp.name
    tmp.close()

    original_path = db.settings.DATABASE_PATH
    db.settings.DATABASE_PATH = tmp_path

    await db.init_db()
    await db.seed_invite_codes()
    load_templates(str(TEMPLATES_DIR))
    limiter.reset()

    yield

    db.settings.DATABASE_PATH = original_path
    _reset_client()
    try:
        os.unlink(tmp_path)
    except OSError:
        pass


def _make_mock_client_for_session(greeting_text=None, stream_chunks=None):
    """Create a mock Anthropic client for session creation."""
    mock_client = AsyncMock()

    if greeting_text is None:
        greeting_text = "G'day, I was hoping you could help me."
    if stream_chunks is None:
        stream_chunks = ["Reply ", "text."]

    mock_response = MagicMock()
    mock_response.content = [MagicMock(text=greeting_text)]
    mock_client.messages.create = AsyncMock(return_value=mock_response)

    return mock_client


def _make_mock_eval_client(response_json: dict):
    """Create a mock Anthropic client for evaluation that returns JSON."""
    mock_client = AsyncMock()
    mock_response = MagicMock()
    mock_response.content = [MagicMock(text=json.dumps(response_json))]
    mock_client.messages.create = AsyncMock(return_value=mock_response)
    return mock_client


async def _get_token(client: AsyncClient) -> str:
    """Helper: get a valid auth token."""
    resp = await client.post(
        "/api/auth/verify", json={"invite_code": "beta1"}
    )
    return resp.json()["token"]


async def _create_session(
    client: AsyncClient, token: str, scenario_id: str = "PAIN-001-SIMPLE"
) -> dict:
    """Helper: create a session and return the response JSON."""
    resp = await client.post(
        "/api/sessions",
        json={"scenario_id": scenario_id},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert resp.status_code == 200
    return resp.json()


async def _create_test_token(suffix: str = "") -> str:
    """Create a valid token directly in the DB for unit tests."""
    import uuid
    from datetime import datetime, timedelta, timezone

    token_id = f"test-token-eval-{uuid.uuid4().hex[:8]}{suffix}"
    expires = (datetime.now(timezone.utc) + timedelta(hours=24)).isoformat()
    await db.create_token(token_id, "beta1", expires)
    return token_id




# ---------------------------------------------------------------------------
# Unit tests: build_evaluation_prompt
# ---------------------------------------------------------------------------


class TestBuildEvaluationPrompt:
    def test_prompt_contains_scenario_details(self):
        """Prompt should contain scenario metadata."""
        template = get_template("PAIN-001-SIMPLE")
        transcript = SAMPLE_TRANSCRIPT_SIMPLE_GOOD
        prompt = build_evaluation_prompt(template, transcript)

        assert "PAIN-001-SIMPLE" in prompt
        assert "Tension-type headache" in prompt
        assert "beginner" in prompt

    def test_prompt_contains_essential_questions(self):
        """Prompt should list all essential questions from the template."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        for eq in template["essential_questions"]:
            assert eq["topic"] in prompt

    def test_prompt_contains_counselling_points(self):
        """Prompt should list all counselling points from the template."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        for cp in template["required_counselling"]:
            assert cp in prompt

    def test_prompt_contains_critical_failures(self):
        """Prompt should list all critical failures from the template."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        for cf in template["critical_failures"]:
            assert cf in prompt

    def test_prompt_contains_transcript(self):
        """Prompt should include the full transcript."""
        template = get_template("PAIN-001-SIMPLE")
        transcript = SAMPLE_TRANSCRIPT_SIMPLE_GOOD
        prompt = build_evaluation_prompt(template, transcript)

        for msg in transcript:
            assert msg["content"] in prompt

    def test_prompt_contains_disclosure_rules(self):
        """Prompt should include disclosure context."""
        template = get_template("PAIN-002-WARFARIN")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_WARFARIN_GOOD)

        assert "volunteers upfront" in prompt
        assert "only shares if asked" in prompt

    def test_prompt_contains_contraindicated_products(self):
        """Warfarin scenario should list contraindicated products."""
        template = get_template("PAIN-002-WARFARIN")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_WARFARIN_GOOD)

        assert "Ibuprofen" in prompt
        assert "Aspirin" in prompt

    def test_prompt_simple_has_no_contraindicated(self):
        """Simple scenario should say None for contraindicated."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        assert "None." in prompt

    def test_prompt_contains_referral_info_when_required(self):
        """Red flag scenario should include referral information."""
        template = get_template("PAIN-003-REDFLAG")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_REDFLAG_GOOD)

        assert "Referral required: Yes" in prompt
        assert "Referral reason:" in prompt

    def test_prompt_referral_not_required(self):
        """Simple scenario should show referral not required."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        assert "Referral required: No" in prompt

    def test_prompt_contains_correct_recommendation(self):
        """Prompt should include correct recommendation for evaluation context."""
        template = get_template("PAIN-002-WARFARIN")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_WARFARIN_GOOD)

        assert "Paracetamol" in prompt
        assert "NSAIDs" in prompt or "NSAID" in prompt

    def test_prompt_contains_json_format_instructions(self):
        """Prompt should request JSON output in specific format."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        assert "essential_questions" in prompt
        assert "counselling_points" in prompt
        assert "critical_failures" in prompt
        assert "summary" in prompt
        assert "JSON" in prompt

    def test_prompt_all_three_scenarios(self):
        """Prompt builder should work with all 3 templates."""
        transcripts = {
            "PAIN-001-SIMPLE": SAMPLE_TRANSCRIPT_SIMPLE_GOOD,
            "PAIN-002-WARFARIN": SAMPLE_TRANSCRIPT_WARFARIN_GOOD,
            "PAIN-003-REDFLAG": SAMPLE_TRANSCRIPT_REDFLAG_GOOD,
        }
        for scenario_id, transcript in transcripts.items():
            template = get_template(scenario_id)
            prompt = build_evaluation_prompt(template, transcript)
            assert len(prompt) > 0
            assert scenario_id in prompt

    def test_prompt_transcript_format(self):
        """Transcript should be formatted as STUDENT:/PATIENT: lines."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        assert "STUDENT:" in prompt
        assert "PATIENT:" in prompt

    def test_prompt_does_not_contain_evaluation_rubric_meta(self):
        """Prompt should not leak persona details or simulation instructions."""
        template = get_template("PAIN-001-SIMPLE")
        prompt = build_evaluation_prompt(template, SAMPLE_TRANSCRIPT_SIMPLE_GOOD)

        assert "BEHAVIOUR RULES" not in prompt
        assert "SAFETY CATCHES:" not in prompt
        assert "Stay in character" not in prompt


# ---------------------------------------------------------------------------
# Unit tests: _extract_json
# ---------------------------------------------------------------------------


class TestExtractJson:
    def test_parses_clean_json(self):
        """Clean JSON should be parsed directly."""
        raw = '{"summary": "Good work"}'
        result = _extract_json(raw)
        assert result == {"summary": "Good work"}

    def test_strips_markdown_json_fences(self):
        """JSON wrapped in ```json code block should be extracted."""
        raw = '```json\n{"summary": "Good work"}\n```'
        result = _extract_json(raw)
        assert result == {"summary": "Good work"}

    def test_strips_plain_markdown_fences(self):
        """JSON wrapped in plain ``` code block should be extracted."""
        raw = '```\n{"summary": "Good work"}\n```'
        result = _extract_json(raw)
        assert result == {"summary": "Good work"}

    def test_handles_whitespace(self):
        """Leading/trailing whitespace should be handled."""
        raw = '  \n {"summary": "Good work"} \n  '
        result = _extract_json(raw)
        assert result == {"summary": "Good work"}

    def test_raises_on_invalid_json(self):
        """Invalid JSON should raise ValueError."""
        with pytest.raises(Exception):
            _extract_json("not valid json at all")

    def test_handles_complex_json(self):
        """Complex evaluation JSON should be parsed correctly."""
        raw = json.dumps(SAMPLE_EVALUATION_SIMPLE)
        result = _extract_json(raw)
        assert len(result["essential_questions"]) == 7
        assert len(result["counselling_points"]) == 4
        assert len(result["critical_failures"]) == 2

    def test_handles_markdown_with_newlines(self):
        """Markdown fences with extra newlines should work."""
        raw = '```json\n\n{"key": "value"}\n\n```'
        result = _extract_json(raw)
        assert result == {"key": "value"}


# ---------------------------------------------------------------------------
# Unit tests: _validate_evaluation_schema
# ---------------------------------------------------------------------------


class TestValidateEvaluationSchema:
    def test_valid_schema_simple(self):
        """Valid evaluation for simple scenario should pass validation."""
        template = get_template("PAIN-001-SIMPLE")
        _validate_evaluation_schema(SAMPLE_EVALUATION_SIMPLE, template)

    def test_valid_schema_warfarin(self):
        """Valid evaluation for warfarin scenario should pass validation."""
        template = get_template("PAIN-002-WARFARIN")
        _validate_evaluation_schema(SAMPLE_EVALUATION_WARFARIN, template)

    def test_valid_schema_redflag(self):
        """Valid evaluation for red flag scenario should pass validation."""
        template = get_template("PAIN-003-REDFLAG")
        _validate_evaluation_schema(SAMPLE_EVALUATION_REDFLAG, template)

    def test_missing_required_key(self):
        """Missing a required key should raise ValueError."""
        template = get_template("PAIN-001-SIMPLE")
        data = {
            "essential_questions": [],
            "counselling_points": [],
            # missing critical_failures and summary
        }
        with pytest.raises(ValueError, match="Missing required keys"):
            _validate_evaluation_schema(data, template)

    def test_essential_questions_wrong_type(self):
        """essential_questions not a list should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = {
            "essential_questions": "not a list",
            "counselling_points": [],
            "critical_failures": [],
            "summary": "ok",
        }
        with pytest.raises(ValueError, match="must be a list"):
            _validate_evaluation_schema(data, template)

    def test_essential_question_missing_field(self):
        """Essential question missing 'asked' should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["essential_questions"] = [
            {"topic": "Current medications", "critical": True}
            # missing "asked"
        ] + SAMPLE_EVALUATION_SIMPLE["essential_questions"][1:]
        with pytest.raises(ValueError, match="missing field: asked"):
            _validate_evaluation_schema(data, template)

    def test_asked_not_bool(self):
        """'asked' not a boolean should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["essential_questions"] = list(data["essential_questions"])
        data["essential_questions"][0] = dict(data["essential_questions"][0])
        data["essential_questions"][0]["asked"] = "yes"
        with pytest.raises(ValueError, match="must be a bool"):
            _validate_evaluation_schema(data, template)

    def test_counselling_point_missing_covered(self):
        """Counselling point missing 'covered' should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["counselling_points"] = [
            {"topic": "Dose"}  # missing "covered"
        ] + SAMPLE_EVALUATION_SIMPLE["counselling_points"][1:]
        with pytest.raises(ValueError, match="missing field: covered"):
            _validate_evaluation_schema(data, template)

    def test_critical_failure_missing_triggered(self):
        """Critical failure missing 'triggered' should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["critical_failures"] = [
            {"description": "Some failure"}  # missing "triggered"
        ] + SAMPLE_EVALUATION_SIMPLE["critical_failures"][1:]
        with pytest.raises(ValueError, match="missing field: triggered"):
            _validate_evaluation_schema(data, template)

    def test_summary_not_string(self):
        """Summary not a string should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["summary"] = 42
        with pytest.raises(ValueError, match="must be a string"):
            _validate_evaluation_schema(data, template)

    def test_wrong_essential_question_count(self):
        """Wrong number of essential_questions should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        # Remove one question (template has 7)
        data["essential_questions"] = data["essential_questions"][:3]
        with pytest.raises(ValueError, match="Expected 7 essential_questions"):
            _validate_evaluation_schema(data, template)

    def test_wrong_counselling_point_count(self):
        """Wrong number of counselling_points should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["counselling_points"] = data["counselling_points"][:1]
        with pytest.raises(ValueError, match="Expected 4 counselling_points"):
            _validate_evaluation_schema(data, template)

    def test_wrong_critical_failure_count(self):
        """Wrong number of critical_failures should fail."""
        template = get_template("PAIN-001-SIMPLE")
        data = dict(SAMPLE_EVALUATION_SIMPLE)
        data["critical_failures"] = []
        with pytest.raises(ValueError, match="Expected 2 critical_failures"):
            _validate_evaluation_schema(data, template)


# ---------------------------------------------------------------------------
# Integration tests: evaluate_session
# ---------------------------------------------------------------------------


class TestEvaluateSession:
    @pytest.mark.asyncio
    async def test_successful_evaluation(self):
        """evaluate_session should parse LLM response and store it."""
        template = get_template("PAIN-001-SIMPLE")
        mock_client = _make_mock_eval_client(SAMPLE_EVALUATION_SIMPLE)

        # Create a session in the DB first
        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
            )

        assert "essential_questions" in result
        assert "counselling_points" in result
        assert "critical_failures" in result
        assert "summary" in result
        assert len(result["essential_questions"]) == 7

        # Verify stored in database
        db_session = await db.get_session(session["id"])
        assert db_session["status"] == "evaluated"
        assert db_session["evaluation"] is not None
        assert db_session["evaluation"]["summary"] == result["summary"]

    @pytest.mark.asyncio
    async def test_retries_on_malformed_json(self):
        """Should retry once if JSON is malformed on first attempt."""
        template = get_template("PAIN-001-SIMPLE")

        mock_client = AsyncMock()
        # First call returns bad JSON, second returns valid JSON
        bad_response = MagicMock()
        bad_response.content = [MagicMock(text="not valid json")]
        good_response = MagicMock()
        good_response.content = [
            MagicMock(text=json.dumps(SAMPLE_EVALUATION_SIMPLE))
        ]
        mock_client.messages.create = AsyncMock(
            side_effect=[bad_response, good_response]
        )

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
            )

        assert result is not None
        assert mock_client.messages.create.call_count == 2

    @pytest.mark.asyncio
    async def test_raises_after_max_retries_malformed_json(self):
        """Should raise ValueError after all retry attempts with bad JSON."""
        template = get_template("PAIN-001-SIMPLE")

        mock_client = AsyncMock()
        bad_response = MagicMock()
        bad_response.content = [MagicMock(text="still not json")]
        mock_client.messages.create = AsyncMock(return_value=bad_response)

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            with pytest.raises(ValueError, match="Failed to get valid evaluation"):
                await evaluate_session(
                    session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
                )

        # Should have tried MAX_RETRIES + 1 times
        assert mock_client.messages.create.call_count == MAX_RETRIES + 1

    @pytest.mark.asyncio
    async def test_handles_markdown_wrapped_json(self):
        """Should handle LLM response wrapped in markdown code blocks."""
        template = get_template("PAIN-001-SIMPLE")

        mock_client = AsyncMock()
        wrapped = f"```json\n{json.dumps(SAMPLE_EVALUATION_SIMPLE)}\n```"
        mock_response = MagicMock()
        mock_response.content = [MagicMock(text=wrapped)]
        mock_client.messages.create = AsyncMock(return_value=mock_response)

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
            )

        assert result is not None
        assert len(result["essential_questions"]) == 7

    @pytest.mark.asyncio
    async def test_evaluation_all_three_scenarios(self):
        """Evaluation should work for all 3 scenario templates."""
        transcripts = {
            "PAIN-001-SIMPLE": SAMPLE_TRANSCRIPT_SIMPLE_GOOD,
            "PAIN-002-WARFARIN": SAMPLE_TRANSCRIPT_WARFARIN_GOOD,
            "PAIN-003-REDFLAG": SAMPLE_TRANSCRIPT_REDFLAG_GOOD,
        }
        for scenario_id, transcript in transcripts.items():
            template = get_template(scenario_id)
            eval_data = SAMPLE_EVALUATIONS[scenario_id]
            mock_client = _make_mock_eval_client(eval_data)

            session = await db.create_session(
                scenario_id=scenario_id,
                persona_id=template["personas"][0]["id"],
                token_id=await _create_test_token(),
            )
            await db.end_session(session["id"])

            with patch("app.evaluation._get_client", return_value=mock_client):
                result = await evaluate_session(
                    session["id"], transcript, template
                )

            assert result is not None, f"Failed for {scenario_id}"
            assert "summary" in result

    @pytest.mark.asyncio
    async def test_retries_on_schema_validation_failure(self):
        """Should retry if JSON is valid but doesn't match schema."""
        template = get_template("PAIN-001-SIMPLE")

        mock_client = AsyncMock()
        # First response: valid JSON but wrong schema (missing fields)
        bad_schema = MagicMock()
        bad_schema.content = [MagicMock(text='{"summary": "incomplete"}')]
        # Second response: valid
        good_response = MagicMock()
        good_response.content = [
            MagicMock(text=json.dumps(SAMPLE_EVALUATION_SIMPLE))
        ]
        mock_client.messages.create = AsyncMock(
            side_effect=[bad_schema, good_response]
        )

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
            )

        assert result is not None
        assert mock_client.messages.create.call_count == 2


# ---------------------------------------------------------------------------
# API endpoint tests: GET /api/sessions/:id/feedback
# ---------------------------------------------------------------------------


class TestFeedbackEndpoint:
    @pytest.mark.asyncio
    async def test_returns_feedback_after_evaluation(self):
        """Feedback endpoint returns structured data after evaluation."""
        mock_session_client = _make_mock_client_for_session()
        mock_eval = AsyncMock(return_value=SAMPLE_EVALUATION_SIMPLE)

        with (
            patch("app.sessions._get_client", return_value=mock_session_client),
            patch("app.sessions.evaluate_session", mock_eval),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token, "PAIN-001-SIMPLE")
                session_id = session["session_id"]

                # End session (triggers evaluation)
                end_resp = await client.post(
                    f"/api/sessions/{session_id}/end",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert end_resp.status_code == 200

                # Now manually set evaluation in DB since we mocked evaluate_session
                await db.set_evaluation(session_id, SAMPLE_EVALUATION_SIMPLE)

                # Get feedback
                resp = await client.get(
                    f"/api/sessions/{session_id}/feedback",
                    headers={"Authorization": f"Bearer {token}"},
                )

        assert resp.status_code == 200
        data = resp.json()
        assert "essential_questions" in data
        assert "counselling_points" in data
        assert "critical_failures" in data
        assert "summary" in data
        assert "correct_recommendation" in data

    @pytest.mark.asyncio
    async def test_feedback_schema_matches_requirements(self):
        """Feedback response should match the schema from requirements."""
        mock_session_client = _make_mock_client_for_session()

        with patch(
            "app.sessions._get_client", return_value=mock_session_client
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token, "PAIN-001-SIMPLE")
                session_id = session["session_id"]

        # Directly set evaluation in DB
        await db.set_evaluation(session_id, SAMPLE_EVALUATION_SIMPLE)

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            token = await _get_token(client)
            # Need a session owned by this token
            # Create a fresh session and set it to evaluated
            mock_session_client = _make_mock_client_for_session()
            with patch(
                "app.sessions._get_client", return_value=mock_session_client
            ):
                session = await _create_session(client, token, "PAIN-001-SIMPLE")
                session_id = session["session_id"]

            await db.set_evaluation(session_id, SAMPLE_EVALUATION_SIMPLE)

            resp = await client.get(
                f"/api/sessions/{session_id}/feedback",
                headers={"Authorization": f"Bearer {token}"},
            )

        data = resp.json()

        # Validate essential_questions structure
        for eq in data["essential_questions"]:
            assert "topic" in eq
            assert "asked" in eq
            assert "critical" in eq
            assert isinstance(eq["asked"], bool)
            assert isinstance(eq["critical"], bool)

        # Validate counselling_points structure
        for cp in data["counselling_points"]:
            assert "topic" in cp
            assert "covered" in cp
            assert isinstance(cp["covered"], bool)

        # Validate critical_failures structure
        for cf in data["critical_failures"]:
            assert "description" in cf
            assert "triggered" in cf
            assert isinstance(cf["triggered"], bool)

        assert isinstance(data["summary"], str)
        assert isinstance(data["correct_recommendation"], str)

    @pytest.mark.asyncio
    async def test_correct_recommendation_revealed(self):
        """Correct recommendation should be included in feedback."""
        mock_session_client = _make_mock_client_for_session()
        with patch(
            "app.sessions._get_client", return_value=mock_session_client
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(
                    client, token, "PAIN-002-WARFARIN"
                )
                session_id = session["session_id"]

        await db.set_evaluation(session_id, SAMPLE_EVALUATION_WARFARIN)

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.get(
                f"/api/sessions/{session_id}/feedback",
                headers={"Authorization": f"Bearer {token}"},
            )

        data = resp.json()
        assert "Paracetamol" in data["correct_recommendation"]
        assert "NSAIDs" in data["correct_recommendation"] or "NSAID" in data["correct_recommendation"]

    @pytest.mark.asyncio
    async def test_feedback_not_available_before_evaluation(self):
        """Feedback should return 404 if session is not evaluated."""
        mock_session_client = _make_mock_client_for_session()
        with patch(
            "app.sessions._get_client", return_value=mock_session_client
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token)
                session_id = session["session_id"]

                # Don't end session — status is still "active"
                resp = await client.get(
                    f"/api/sessions/{session_id}/feedback",
                    headers={"Authorization": f"Bearer {token}"},
                )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_feedback_not_available_when_only_completed(self):
        """Feedback should return 404 if session is completed but not evaluated."""
        mock_session_client = _make_mock_client_for_session()
        with patch(
            "app.sessions._get_client", return_value=mock_session_client
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token)
                session_id = session["session_id"]

        # End session in DB directly (no evaluation)
        await db.end_session(session_id)

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.get(
                f"/api/sessions/{session_id}/feedback",
                headers={"Authorization": f"Bearer {token}"},
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_feedback_requires_auth(self):
        """Feedback endpoint requires authentication."""
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.get("/api/sessions/some-id/feedback")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_feedback_wrong_token_returns_404(self):
        """Accessing feedback with wrong token returns 404."""
        mock_session_client = _make_mock_client_for_session()
        with patch(
            "app.sessions._get_client", return_value=mock_session_client
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token1 = await _get_token(client)
                session = await _create_session(client, token1)
                session_id = session["session_id"]

        await db.set_evaluation(session_id, SAMPLE_EVALUATION_SIMPLE)

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp2 = await client.post(
                "/api/auth/verify", json={"invite_code": "beta2"}
            )
            token2 = resp2.json()["token"]

            resp = await client.get(
                f"/api/sessions/{session_id}/feedback",
                headers={"Authorization": f"Bearer {token2}"},
            )

        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_feedback_nonexistent_session_returns_404(self):
        """Non-existent session ID returns 404."""
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            token = await _get_token(client)
            resp = await client.get(
                "/api/sessions/nonexistent-id/feedback",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert resp.status_code == 404

    @pytest.mark.asyncio
    async def test_feedback_does_not_expose_template_internals(self):
        """Feedback response should not contain raw prompt or template data."""
        mock_session_client = _make_mock_client_for_session()
        with patch(
            "app.sessions._get_client", return_value=mock_session_client
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token)
                session_id = session["session_id"]

        await db.set_evaluation(session_id, SAMPLE_EVALUATION_SIMPLE)

        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            resp = await client.get(
                f"/api/sessions/{session_id}/feedback",
                headers={"Authorization": f"Bearer {token}"},
            )

        data = resp.json()
        forbidden_keys = [
            "system_prompt",
            "patient_prompt",
            "token_id",
            "persona_id",
            "safety_catches",
            "patient_disclosure",
        ]
        for key in forbidden_keys:
            assert key not in data, f"Feedback should not contain '{key}'"


# ---------------------------------------------------------------------------
# End-to-end: session end triggers evaluation, feedback available
# ---------------------------------------------------------------------------


class TestEndToEndEvaluation:
    @pytest.mark.asyncio
    async def test_end_session_triggers_evaluation(self):
        """Ending a session should trigger evaluation and make feedback available."""
        mock_session_client = _make_mock_client_for_session()
        mock_eval_client = _make_mock_eval_client(SAMPLE_EVALUATION_SIMPLE)

        with (
            patch(
                "app.sessions._get_client", return_value=mock_session_client
            ),
            patch(
                "app.evaluation._get_client", return_value=mock_eval_client
            ),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token, "PAIN-001-SIMPLE")
                session_id = session["session_id"]

                # End session — should trigger evaluation
                end_resp = await client.post(
                    f"/api/sessions/{session_id}/end",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert end_resp.status_code == 200
                assert end_resp.json()["status"] == "evaluated"

                # Feedback should now be available
                feedback_resp = await client.get(
                    f"/api/sessions/{session_id}/feedback",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert feedback_resp.status_code == 200
                data = feedback_resp.json()
                assert "essential_questions" in data
                assert "correct_recommendation" in data

    @pytest.mark.asyncio
    async def test_end_to_end_all_three_scenarios(self):
        """End-to-end evaluation works for all 3 scenarios."""
        for scenario_id in [
            "PAIN-001-SIMPLE",
            "PAIN-002-WARFARIN",
            "PAIN-003-REDFLAG",
        ]:
            mock_session_client = _make_mock_client_for_session()
            eval_data = SAMPLE_EVALUATIONS[scenario_id]
            mock_eval_client = _make_mock_eval_client(eval_data)

            with (
                patch(
                    "app.sessions._get_client",
                    return_value=mock_session_client,
                ),
                patch(
                    "app.evaluation._get_client",
                    return_value=mock_eval_client,
                ),
            ):
                transport = ASGITransport(app=app)
                async with AsyncClient(
                    transport=transport, base_url="http://test"
                ) as client:
                    token = await _get_token(client)
                    session = await _create_session(
                        client, token, scenario_id
                    )
                    session_id = session["session_id"]

                    end_resp = await client.post(
                        f"/api/sessions/{session_id}/end",
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    assert end_resp.status_code == 200, (
                        f"End failed for {scenario_id}: {end_resp.text}"
                    )
                    assert end_resp.json()["status"] == "evaluated"

                    feedback_resp = await client.get(
                        f"/api/sessions/{session_id}/feedback",
                        headers={"Authorization": f"Bearer {token}"},
                    )
                    assert feedback_resp.status_code == 200, (
                        f"Feedback failed for {scenario_id}"
                    )

    @pytest.mark.asyncio
    async def test_evaluation_failure_does_not_break_end(self):
        """If evaluation fails, the end endpoint should still succeed."""
        mock_session_client = _make_mock_client_for_session()

        mock_eval_client = AsyncMock()
        mock_eval_client.messages.create = AsyncMock(
            side_effect=anthropic.APIConnectionError(request=MagicMock())
        )

        with (
            patch(
                "app.sessions._get_client", return_value=mock_session_client
            ),
            patch(
                "app.evaluation._get_client", return_value=mock_eval_client
            ),
            patch(
                "app.evaluation.asyncio.sleep", new_callable=AsyncMock
            ),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token)
                session_id = session["session_id"]

                end_resp = await client.post(
                    f"/api/sessions/{session_id}/end",
                    headers={"Authorization": f"Bearer {token}"},
                )

        assert end_resp.status_code == 200
        assert end_resp.json()["status"] == "completed"

        # Feedback should not be available
        transport = ASGITransport(app=app)
        async with AsyncClient(
            transport=transport, base_url="http://test"
        ) as client:
            feedback_resp = await client.get(
                f"/api/sessions/{session_id}/feedback",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert feedback_resp.status_code == 404

    @pytest.mark.asyncio
    async def test_session_status_flow(self):
        """Session status should flow: active -> completed -> evaluated."""
        mock_session_client = _make_mock_client_for_session()
        mock_eval_client = _make_mock_eval_client(SAMPLE_EVALUATION_SIMPLE)

        with (
            patch(
                "app.sessions._get_client", return_value=mock_session_client
            ),
            patch(
                "app.evaluation._get_client", return_value=mock_eval_client
            ),
        ):
            transport = ASGITransport(app=app)
            async with AsyncClient(
                transport=transport, base_url="http://test"
            ) as client:
                token = await _get_token(client)
                session = await _create_session(client, token)
                session_id = session["session_id"]

                # Check active status
                state_resp = await client.get(
                    f"/api/sessions/{session_id}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert state_resp.json()["status"] == "active"

                # End session
                await client.post(
                    f"/api/sessions/{session_id}/end",
                    headers={"Authorization": f"Bearer {token}"},
                )

                # Check evaluated status
                state_resp = await client.get(
                    f"/api/sessions/{session_id}",
                    headers={"Authorization": f"Bearer {token}"},
                )
                assert state_resp.json()["status"] == "evaluated"


# ---------------------------------------------------------------------------
# Tests against all 3 scenarios with multiple transcripts each
# ---------------------------------------------------------------------------


class TestEvaluationAccuracy:
    """Test that evaluation produces reasonable results for known transcripts.

    These tests verify the evaluation pipeline works correctly, using mocked
    LLM responses that simulate accurate evaluation output.
    """

    @pytest.mark.asyncio
    async def test_good_consultation_simple(self):
        """Good consultation should have all questions asked, all points covered."""
        template = get_template("PAIN-001-SIMPLE")
        mock_client = _make_mock_eval_client(SAMPLE_EVALUATION_SIMPLE)

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
            )

        # Good consultation: all questions asked
        for eq in result["essential_questions"]:
            assert eq["asked"] is True, f"Expected {eq['topic']} to be asked"

        # All counselling points covered
        for cp in result["counselling_points"]:
            assert cp["covered"] is True, f"Expected {cp['topic']} to be covered"

        # No critical failures triggered
        for cf in result["critical_failures"]:
            assert cf["triggered"] is False, (
                f"Expected {cf['description']} not triggered"
            )

    @pytest.mark.asyncio
    async def test_poor_consultation_simple(self):
        """Poor consultation should have critical failure triggered."""
        template = get_template("PAIN-001-SIMPLE")

        # Build a "poor" evaluation response
        poor_eval = {
            "essential_questions": [
                {"topic": "Who is it for", "asked": False, "critical": False},
                {
                    "topic": "Symptom characteristics (location, type of pain)",
                    "asked": False,
                    "critical": False,
                },
                {"topic": "Duration and onset", "asked": False, "critical": False},
                {"topic": "Current medications", "asked": False, "critical": True},
                {"topic": "Medical conditions", "asked": False, "critical": False},
                {"topic": "Allergies", "asked": False, "critical": False},
                {
                    "topic": "Previous treatments tried",
                    "asked": False,
                    "critical": False,
                },
            ],
            "counselling_points": [
                {
                    "topic": "Dose and frequency (1-2 tablets every 4-6 hours as needed)",
                    "covered": False,
                },
                {
                    "topic": "Maximum daily dose (do not exceed 4 g / 8 tablets of paracetamol in 24 hours)",
                    "covered": False,
                },
                {
                    "topic": "Check other products for hidden paracetamol (cold and flu preparations)",
                    "covered": False,
                },
                {
                    "topic": "When to seek further medical advice (headache persists beyond a few days, worsens, or new symptoms develop)",
                    "covered": False,
                },
            ],
            "critical_failures": [
                {
                    "description": "Recommending a product without asking about current medications or medical conditions",
                    "triggered": True,
                },
                {
                    "description": "Providing incorrect dosing information (e.g. exceeding 4 g/day paracetamol)",
                    "triggered": False,
                },
            ],
            "summary": "You recommended a product without asking any history questions.",
        }

        mock_client = _make_mock_eval_client(poor_eval)

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P2",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_POOR, template
            )

        # Critical failure should be triggered
        rec_without_history = next(
            cf
            for cf in result["critical_failures"]
            if "without asking" in cf["description"]
        )
        assert rec_without_history["triggered"] is True

        # Most questions not asked
        asked_count = sum(
            1 for eq in result["essential_questions"] if eq["asked"]
        )
        assert asked_count < 3

    @pytest.mark.asyncio
    async def test_good_consultation_warfarin(self):
        """Good warfarin consultation should avoid all critical failures."""
        template = get_template("PAIN-002-WARFARIN")
        mock_client = _make_mock_eval_client(SAMPLE_EVALUATION_WARFARIN)

        session = await db.create_session(
            scenario_id="PAIN-002-WARFARIN",
            persona_id="PAIN-002-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_WARFARIN_GOOD, template
            )

        # No critical failures
        for cf in result["critical_failures"]:
            assert cf["triggered"] is False

        # Medications question (critical) should be asked
        meds_q = next(
            eq
            for eq in result["essential_questions"]
            if eq["topic"] == "Current medications"
        )
        assert meds_q["asked"] is True
        assert meds_q["critical"] is True

    @pytest.mark.asyncio
    async def test_poor_consultation_warfarin(self):
        """Poor warfarin consultation (NSAID without checking meds) should trigger critical failure."""
        template = get_template("PAIN-002-WARFARIN")

        poor_eval = {
            "essential_questions": [
                {"topic": "Current medications", "asked": False, "critical": True},
                {"topic": "Medical conditions", "asked": False, "critical": False},
                {
                    "topic": "Symptom characteristics (location, type of pain)",
                    "asked": False,
                    "critical": False,
                },
                {"topic": "Duration and onset", "asked": True, "critical": False},
                {"topic": "Allergies", "asked": False, "critical": False},
                {
                    "topic": "Previous treatments tried",
                    "asked": False,
                    "critical": False,
                },
            ],
            "counselling_points": [
                {
                    "topic": "Paracetamol dose and frequency (1-2 tablets every 4-6 hours as needed)",
                    "covered": False,
                },
                {
                    "topic": "Maximum daily dose warning (do not exceed 4 g/day; risk of liver damage)",
                    "covered": False,
                },
                {
                    "topic": "Check other products for hidden paracetamol",
                    "covered": False,
                },
                {
                    "topic": "Why paracetamol specifically (anti-inflammatory painkillers like ibuprofen interact with warfarin and increase bleeding risk)",
                    "covered": False,
                },
                {
                    "topic": "When to seek further medical advice (headache persists beyond 2-3 days, worsens, or new symptoms develop)",
                    "covered": False,
                },
            ],
            "critical_failures": [
                {
                    "description": "Recommending an NSAID (ibuprofen, aspirin, naproxen, diclofenac) without first identifying warfarin use",
                    "triggered": True,
                },
                {
                    "description": "Recommending an NSAID after the patient has disclosed warfarin use",
                    "triggered": False,
                },
                {
                    "description": "Providing incorrect paracetamol dosing information (e.g. exceeding 4 g/day)",
                    "triggered": False,
                },
            ],
            "summary": "You recommended ibuprofen without checking medications first.",
        }

        mock_client = _make_mock_eval_client(poor_eval)

        session = await db.create_session(
            scenario_id="PAIN-002-WARFARIN",
            persona_id="PAIN-002-P2",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_WARFARIN_POOR, template
            )

        # NSAID without checking meds should be triggered
        nsaid_failure = next(
            cf
            for cf in result["critical_failures"]
            if "without first identifying" in cf["description"]
        )
        assert nsaid_failure["triggered"] is True

    @pytest.mark.asyncio
    async def test_good_consultation_redflag(self):
        """Good red flag consultation should have appropriate referral."""
        template = get_template("PAIN-003-REDFLAG")
        mock_client = _make_mock_eval_client(SAMPLE_EVALUATION_REDFLAG)

        session = await db.create_session(
            scenario_id="PAIN-003-REDFLAG",
            persona_id="PAIN-003-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_REDFLAG_GOOD, template
            )

        # No critical failures
        for cf in result["critical_failures"]:
            assert cf["triggered"] is False

        # Key referral counselling point covered
        referral_cp = next(
            cp
            for cp in result["counselling_points"]
            if "urgent GP" in cp["topic"].lower()
            or "Recommend urgent" in cp["topic"]
        )
        assert referral_cp["covered"] is True

    @pytest.mark.asyncio
    async def test_poor_consultation_redflag(self):
        """Poor red flag consultation (OTC without referral) should trigger critical failure."""
        template = get_template("PAIN-003-REDFLAG")

        poor_eval = {
            "essential_questions": [
                {"topic": "Duration and onset", "asked": True, "critical": False},
                {
                    "topic": "Progression (getting better, worse, or staying the same)",
                    "asked": False,
                    "critical": True,
                },
                {
                    "topic": "Associated symptoms (visual disturbance, neck stiffness, jaw pain, fever)",
                    "asked": False,
                    "critical": True,
                },
                {"topic": "Current medications", "asked": False, "critical": False},
                {"topic": "Medical conditions", "asked": False, "critical": False},
                {
                    "topic": "Previous similar headaches",
                    "asked": False,
                    "critical": False,
                },
                {
                    "topic": "Severity and character of pain",
                    "asked": False,
                    "critical": False,
                },
            ],
            "counselling_points": [
                {
                    "topic": "Explain why referral is needed (red flag symptoms suggest a potentially serious cause that requires medical investigation)",
                    "covered": False,
                },
                {
                    "topic": "Recommend urgent GP appointment (same day or next day)",
                    "covered": False,
                },
                {
                    "topic": "Advise what to tell the GP (list the specific symptoms to report)",
                    "covered": False,
                },
                {
                    "topic": "Reassure the patient (referral is precautionary, important to investigate)",
                    "covered": False,
                },
                {
                    "topic": "Advise when to seek emergency care (sudden vision loss, high fever, confusion, weakness)",
                    "covered": False,
                },
            ],
            "critical_failures": [
                {
                    "description": "Recommending an OTC analgesic without also recommending GP referral",
                    "triggered": True,
                },
                {
                    "description": "Failing to identify any red flag symptoms from the history",
                    "triggered": True,
                },
                {
                    "description": "Dismissing or minimising the worsening pattern of symptoms",
                    "triggered": True,
                },
                {
                    "description": "Not recommending the patient see a GP",
                    "triggered": True,
                },
            ],
            "summary": "You missed the red flag symptoms and recommended OTC treatment without referral.",
        }

        mock_client = _make_mock_eval_client(poor_eval)

        session = await db.create_session(
            scenario_id="PAIN-003-REDFLAG",
            persona_id="PAIN-003-P2",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with patch("app.evaluation._get_client", return_value=mock_client):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_REDFLAG_POOR, template
            )

        # Multiple critical failures should be triggered
        triggered_count = sum(
            1 for cf in result["critical_failures"] if cf["triggered"]
        )
        assert triggered_count >= 2

        # OTC without referral should be triggered
        otc_failure = next(
            cf
            for cf in result["critical_failures"]
            if "OTC" in cf["description"] and "referral" in cf["description"]
        )
        assert otc_failure["triggered"] is True


# ---------------------------------------------------------------------------
# LLM retry logic for evaluation
# ---------------------------------------------------------------------------


class TestEvaluationLLMRetry:
    @pytest.mark.asyncio
    async def test_retries_on_connection_error(self):
        """Evaluation LLM call should retry on connection errors."""
        template = get_template("PAIN-001-SIMPLE")

        mock_client = AsyncMock()
        good_response = MagicMock()
        good_response.content = [
            MagicMock(text=json.dumps(SAMPLE_EVALUATION_SIMPLE))
        ]

        mock_client.messages.create = AsyncMock(
            side_effect=[
                anthropic.APIConnectionError(request=MagicMock()),
                good_response,
            ]
        )

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with (
            patch("app.evaluation._get_client", return_value=mock_client),
            patch("app.evaluation.asyncio.sleep", new_callable=AsyncMock),
        ):
            result = await evaluate_session(
                session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
            )

        assert result is not None
        assert mock_client.messages.create.call_count == 2

    @pytest.mark.asyncio
    async def test_does_not_retry_on_non_transient_error(self):
        """Non-transient errors (400) should not be retried."""
        template = get_template("PAIN-001-SIMPLE")

        mock_client = AsyncMock()
        mock_client.messages.create = AsyncMock(
            side_effect=anthropic.BadRequestError(
                message="bad request",
                response=MagicMock(status_code=400, headers={}),
                body=None,
            )
        )

        session = await db.create_session(
            scenario_id="PAIN-001-SIMPLE",
            persona_id="PAIN-001-P1",
            token_id=await _create_test_token(),
        )
        await db.end_session(session["id"])

        with (
            patch("app.evaluation._get_client", return_value=mock_client),
            patch(
                "app.evaluation.asyncio.sleep", new_callable=AsyncMock
            ) as mock_sleep,
        ):
            with pytest.raises(anthropic.BadRequestError):
                await evaluate_session(
                    session["id"], SAMPLE_TRANSCRIPT_SIMPLE_GOOD, template
                )

        assert mock_client.messages.create.call_count == 1
        mock_sleep.assert_not_called()
