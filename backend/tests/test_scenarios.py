"""Tests for the scenario service.

Covers: template loading, validation, persona selection, prompt building,
and the GET /api/scenarios endpoint.
"""

import os
import tempfile
from pathlib import Path

import pytest
import pytest_asyncio
import yaml
from httpx import ASGITransport, AsyncClient

# Override settings before importing app modules
_tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
_tmp_path = _tmp.name
_tmp.close()
os.environ["DATABASE_PATH"] = _tmp_path
os.environ["INVITE_CODES"] = "testcode1"

from app import database as db  # noqa: E402
from app.main import app  # noqa: E402
from app.scenarios import (  # noqa: E402
    TemplateError,
    _strip,
    build_simulation_prompt,
    get_template,
    get_templates,
    list_scenarios,
    load_templates,
    select_persona,
)

# Path to the real templates directory
TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "templates"


@pytest_asyncio.fixture(autouse=True)
async def setup_and_teardown():
    """Reset the database before each test."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
    tmp_path = tmp.name
    tmp.close()

    original_path = db.settings.DATABASE_PATH
    db.settings.DATABASE_PATH = tmp_path

    await db.init_db()

    yield

    db.settings.DATABASE_PATH = original_path
    try:
        os.unlink(tmp_path)
    except OSError:
        pass


# ---------------------------------------------------------------------------
# Helper: create a minimal valid template as a dict
# ---------------------------------------------------------------------------

def _minimal_template(**overrides):
    """Return a minimal valid template dict, with optional overrides."""
    base = {
        "id": "TEST-001",
        "version": 1,
        "title": "Test Scenario",
        "description": "A test scenario.",
        "difficulty": "beginner",
        "condition": "Test condition",
        "duration": "1 day",
        "severity": "mild",
        "patient_medications": [],
        "correct_recommendation": "Test recommendation",
        "patient_disclosure": {
            "volunteers": ["Has a headache"],
            "withholds_until_asked": ["No medications"],
        },
        "essential_questions": [
            {"topic": "Medications", "critical": True, "rationale": "Safety"}
        ],
        "required_counselling": ["Dose and frequency"],
        "critical_failures": ["Recommending without history"],
        "safety_catches": [
            {
                "trigger": "Student recommends without asking history",
                "patient_response": "Should I tell you about myself first?",
            }
        ],
        "personas": [
            {
                "id": "TEST-001-P1",
                "name": "Test Patient",
                "age": 30,
                "gender": "female",
                "occupation": "Teacher",
                "backstory": "Has a headache from work.",
                "personality": "Friendly and calm.",
                "speech_style": "Casual Australian English.",
            }
        ],
    }
    base.update(overrides)
    return base


def _write_template(tmpdir: Path, data: dict, filename: str = "test.yaml"):
    """Write a template dict as YAML to a file in tmpdir."""
    filepath = tmpdir / filename
    with open(filepath, "w") as f:
        yaml.dump(data, f, default_flow_style=False)
    return filepath


# ---------------------------------------------------------------------------
# Template loading tests
# ---------------------------------------------------------------------------

class TestLoadTemplates:
    """Tests for load_templates()."""

    def test_loads_real_templates(self):
        """Loading the real templates/ directory should produce 3 templates."""
        templates = load_templates(str(TEMPLATES_DIR))
        assert len(templates) == 3
        assert "PAIN-001-SIMPLE" in templates
        assert "PAIN-002-WARFARIN" in templates
        assert "PAIN-003-REDFLAG" in templates

    def test_template_ids_match_keys(self):
        """Template dict keys should match the 'id' field inside each template."""
        templates = load_templates(str(TEMPLATES_DIR))
        for key, tmpl in templates.items():
            assert key == tmpl["id"]

    def test_loads_from_custom_directory(self, tmp_path):
        """Can load templates from a custom directory."""
        data = _minimal_template()
        _write_template(tmp_path, data)
        templates = load_templates(str(tmp_path))
        assert "TEST-001" in templates

    def test_nonexistent_directory_raises(self):
        """Loading from a non-existent directory raises TemplateError."""
        with pytest.raises(TemplateError, match="not found"):
            load_templates("/nonexistent/path")

    def test_empty_directory_loads_nothing(self, tmp_path):
        """An empty directory produces an empty dict."""
        templates = load_templates(str(tmp_path))
        assert templates == {}

    def test_skips_non_yaml_files(self, tmp_path):
        """Non-.yaml files are ignored."""
        (tmp_path / "readme.txt").write_text("not a template")
        data = _minimal_template()
        _write_template(tmp_path, data)
        templates = load_templates(str(tmp_path))
        assert len(templates) == 1

    def test_duplicate_ids_raises(self, tmp_path):
        """Two templates with the same ID raise TemplateError."""
        data = _minimal_template()
        _write_template(tmp_path, data, "a.yaml")
        _write_template(tmp_path, data, "b.yaml")
        with pytest.raises(TemplateError, match="Duplicate"):
            load_templates(str(tmp_path))

    def test_populates_module_cache(self, tmp_path):
        """load_templates() populates the module-level _templates cache."""
        data = _minimal_template()
        _write_template(tmp_path, data)
        load_templates(str(tmp_path))
        assert get_templates() == {"TEST-001": data}


# ---------------------------------------------------------------------------
# Template validation tests
# ---------------------------------------------------------------------------

class TestValidation:
    """Tests for template validation during loading."""

    def test_missing_required_field_raises(self, tmp_path):
        """Missing a required field raises TemplateError."""
        data = _minimal_template()
        del data["title"]
        _write_template(tmp_path, data)
        with pytest.raises(TemplateError, match="title"):
            load_templates(str(tmp_path))

    def test_invalid_difficulty_raises(self, tmp_path):
        """An invalid difficulty value raises TemplateError."""
        data = _minimal_template(difficulty="expert")
        _write_template(tmp_path, data)
        with pytest.raises(TemplateError, match="difficulty"):
            load_templates(str(tmp_path))

    def test_missing_disclosure_volunteers_raises(self, tmp_path):
        """Missing volunteers in patient_disclosure raises TemplateError."""
        data = _minimal_template()
        data["patient_disclosure"] = {"withholds_until_asked": ["No meds"]}
        _write_template(tmp_path, data)
        with pytest.raises(TemplateError, match="volunteers"):
            load_templates(str(tmp_path))

    def test_missing_disclosure_withholds_raises(self, tmp_path):
        """Missing withholds_until_asked raises TemplateError."""
        data = _minimal_template()
        data["patient_disclosure"] = {"volunteers": ["Has headache"]}
        _write_template(tmp_path, data)
        with pytest.raises(TemplateError, match="withholds_until_asked"):
            load_templates(str(tmp_path))

    def test_empty_personas_raises(self, tmp_path):
        """Template with no personas raises TemplateError."""
        data = _minimal_template(personas=[])
        _write_template(tmp_path, data)
        with pytest.raises(TemplateError, match="at least one persona"):
            load_templates(str(tmp_path))

    def test_persona_missing_field_raises(self, tmp_path):
        """A persona missing a required field raises TemplateError."""
        data = _minimal_template()
        del data["personas"][0]["name"]
        _write_template(tmp_path, data)
        with pytest.raises(TemplateError, match="name"):
            load_templates(str(tmp_path))

    def test_valid_difficulties_accepted(self, tmp_path):
        """All three valid difficulty levels are accepted."""
        for i, diff in enumerate(["beginner", "intermediate", "advanced"]):
            data = _minimal_template(
                id=f"TEST-{i:03d}",
                difficulty=diff,
            )
            data["personas"][0]["id"] = f"TEST-{i:03d}-P1"
            _write_template(tmp_path, data, f"test_{diff}.yaml")

        templates = load_templates(str(tmp_path))
        assert len(templates) == 3


# ---------------------------------------------------------------------------
# get_template() tests
# ---------------------------------------------------------------------------

class TestGetTemplate:
    """Tests for get_template()."""

    def test_returns_template_by_id(self):
        load_templates(str(TEMPLATES_DIR))
        tmpl = get_template("PAIN-001-SIMPLE")
        assert tmpl is not None
        assert tmpl["id"] == "PAIN-001-SIMPLE"

    def test_returns_none_for_invalid_id(self):
        load_templates(str(TEMPLATES_DIR))
        assert get_template("NONEXISTENT") is None

    def test_returns_none_for_empty_string(self):
        load_templates(str(TEMPLATES_DIR))
        assert get_template("") is None


# ---------------------------------------------------------------------------
# list_scenarios() tests
# ---------------------------------------------------------------------------

class TestListScenarios:
    """Tests for the scenario list (safe metadata only)."""

    def test_returns_correct_count(self):
        load_templates(str(TEMPLATES_DIR))
        scenarios = list_scenarios()
        assert len(scenarios) == 3

    def test_returns_only_safe_fields(self):
        """Each scenario should only have id, title, description, difficulty."""
        load_templates(str(TEMPLATES_DIR))
        scenarios = list_scenarios()
        allowed_keys = {"id", "title", "description", "difficulty"}
        for s in scenarios:
            assert set(s.keys()) == allowed_keys

    def test_does_not_contain_answer_key_data(self):
        """Scenarios must not leak correct_recommendation or other answer data."""
        load_templates(str(TEMPLATES_DIR))
        scenarios = list_scenarios()
        forbidden_keys = [
            "correct_recommendation",
            "essential_questions",
            "safety_catches",
            "critical_failures",
            "required_counselling",
            "patient_disclosure",
            "patient_medications",
            "contraindicated",
            "personas",
        ]
        for s in scenarios:
            for key in forbidden_keys:
                assert key not in s, f"Scenario should not contain '{key}'"

    def test_scenario_metadata_values(self):
        """Verify the actual metadata from the real templates."""
        load_templates(str(TEMPLATES_DIR))
        scenarios = list_scenarios()
        by_id = {s["id"]: s for s in scenarios}

        assert by_id["PAIN-001-SIMPLE"]["title"] == "Simple Headache"
        assert by_id["PAIN-001-SIMPLE"]["difficulty"] == "beginner"

        assert by_id["PAIN-002-WARFARIN"]["difficulty"] == "intermediate"
        assert by_id["PAIN-003-REDFLAG"]["difficulty"] == "advanced"

    def test_descriptions_are_nonempty(self):
        load_templates(str(TEMPLATES_DIR))
        for s in list_scenarios():
            assert len(s["description"].strip()) > 0


# ---------------------------------------------------------------------------
# select_persona() tests
# ---------------------------------------------------------------------------

class TestSelectPersona:
    """Tests for persona selection."""

    def test_returns_persona_for_valid_template(self):
        load_templates(str(TEMPLATES_DIR))
        persona = select_persona("PAIN-001-SIMPLE")
        assert persona is not None
        assert "name" in persona
        assert "id" in persona

    def test_returns_none_for_invalid_template(self):
        load_templates(str(TEMPLATES_DIR))
        assert select_persona("NONEXISTENT") is None

    def test_persona_has_all_required_fields(self):
        load_templates(str(TEMPLATES_DIR))
        required = {"id", "name", "age", "gender", "occupation",
                     "backstory", "personality", "speech_style"}
        for template_id in ["PAIN-001-SIMPLE", "PAIN-002-WARFARIN", "PAIN-003-REDFLAG"]:
            persona = select_persona(template_id)
            assert required.issubset(set(persona.keys())), (
                f"Persona from {template_id} missing fields"
            )

    def test_persona_comes_from_correct_template(self):
        """Selected persona ID should match the template prefix."""
        load_templates(str(TEMPLATES_DIR))
        persona = select_persona("PAIN-001-SIMPLE")
        assert persona["id"].startswith("PAIN-001")

    def test_random_selection_covers_multiple(self):
        """Over many selections, we should see more than one persona."""
        load_templates(str(TEMPLATES_DIR))
        seen_ids = set()
        for _ in range(50):
            p = select_persona("PAIN-002-WARFARIN")
            seen_ids.add(p["id"])
        # PAIN-002 has 5 personas; 50 tries should hit at least 2
        assert len(seen_ids) >= 2


# ---------------------------------------------------------------------------
# build_simulation_prompt() tests
# ---------------------------------------------------------------------------

class TestBuildSimulationPrompt:
    """Tests for the prompt builder."""

    def _get_template_and_persona(self, template_id="PAIN-001-SIMPLE"):
        load_templates(str(TEMPLATES_DIR))
        tmpl = get_template(template_id)
        persona = tmpl["personas"][0]  # deterministic: always first
        return tmpl, persona

    def test_prompt_is_nonempty_string(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert isinstance(prompt, str)
        assert len(prompt) > 100

    def test_prompt_contains_persona_name(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert persona["name"] in prompt

    def test_prompt_contains_persona_details(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert str(persona["age"]) in prompt
        assert persona["occupation"] in prompt

    def test_prompt_contains_condition(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert "Tension-type headache" in prompt

    def test_prompt_contains_disclosure_rules(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert "WHAT YOU SAY WHEN YOU FIRST WALK UP" in prompt
        assert "WHAT YOU ONLY SHARE IF DIRECTLY ASKED" in prompt
        assert "naturally mention" in prompt.lower()
        assert "directly asked" in prompt.lower()

    def test_prompt_contains_safety_catches(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert "SAFETY CATCHES" in prompt

    def test_prompt_contains_behaviour_rules(self):
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert "BEHAVIOUR RULES" in prompt
        assert "Stay in character" in prompt
        assert "Australian English" in prompt
        assert "Never reveal that you are an AI" in prompt

    def test_prompt_does_not_contain_correct_answer(self):
        """The simulation prompt must NOT contain the correct recommendation."""
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert "correct_recommendation" not in prompt
        # Check the actual recommendation text isn't in there
        assert "maximum 4 g" not in prompt.lower()

    def test_prompt_does_not_contain_essential_questions(self):
        """The prompt should not contain the evaluation rubric."""
        tmpl, persona = self._get_template_and_persona()
        prompt = build_simulation_prompt(tmpl, persona)
        assert "essential_questions" not in prompt
        assert "required_counselling" not in prompt

    def test_prompt_warfarin_scenario_has_medications(self):
        """Warfarin template prompt should mention the medication."""
        tmpl, persona = self._get_template_and_persona("PAIN-002-WARFARIN")
        prompt = build_simulation_prompt(tmpl, persona)
        assert "Warfarin" in prompt

    def test_prompt_warfarin_disclosure(self):
        """Warfarin template should have warfarin in withholds section."""
        tmpl, persona = self._get_template_and_persona("PAIN-002-WARFARIN")
        prompt = build_simulation_prompt(tmpl, persona)
        assert "warfarin" in prompt.lower()

    def test_prompt_redflag_has_red_flags(self):
        """Red flag template prompt should include red flag symptoms."""
        tmpl, persona = self._get_template_and_persona("PAIN-003-REDFLAG")
        prompt = build_simulation_prompt(tmpl, persona)
        assert "visual disturbance" in prompt.lower() or "blurred vision" in prompt.lower()

    def test_prompt_all_three_scenarios(self):
        """All three scenarios produce valid prompts."""
        load_templates(str(TEMPLATES_DIR))
        for tid in ["PAIN-001-SIMPLE", "PAIN-002-WARFARIN", "PAIN-003-REDFLAG"]:
            tmpl = get_template(tid)
            persona = tmpl["personas"][0]
            prompt = build_simulation_prompt(tmpl, persona)
            assert "You are a simulated pharmacy patient" in prompt
            assert "WHAT YOU SAY WHEN YOU FIRST WALK UP" in prompt
            assert "WHAT YOU ONLY SHARE IF DIRECTLY ASKED" in prompt
            assert "SAFETY CATCHES" in prompt
            assert "BEHAVIOUR RULES" in prompt
            assert "WHAT YOU MUST NEVER DO" in prompt

    def test_prompt_no_medications(self):
        """Template with empty medications list shows patient-friendly 'None'."""
        tmpl, persona = self._get_template_and_persona("PAIN-001-SIMPLE")
        prompt = build_simulation_prompt(tmpl, persona)
        assert "medications: None" in prompt
        assert "not taking any regular medications" in prompt

    def test_prompt_with_medications(self):
        """Template with medications includes drug names."""
        tmpl, persona = self._get_template_and_persona("PAIN-003-REDFLAG")
        prompt = build_simulation_prompt(tmpl, persona)
        assert "Amlodipine" in prompt
        assert "Atorvastatin" in prompt


# ---------------------------------------------------------------------------
# _strip() helper tests
# ---------------------------------------------------------------------------

class TestStripHelper:
    def test_collapses_whitespace(self):
        assert _strip("  hello   world  ") == "hello world"

    def test_handles_newlines(self):
        assert _strip("line one\nline two\n  line three") == "line one line two line three"

    def test_handles_none(self):
        assert _strip(None) == ""

    def test_handles_non_string(self):
        assert _strip(42) == "42"


# ---------------------------------------------------------------------------
# GET /api/scenarios endpoint tests
# ---------------------------------------------------------------------------

class TestScenariosEndpoint:
    """Tests for the GET /api/scenarios API endpoint."""

    async def _get_token(self, client: AsyncClient) -> str:
        """Helper: get a valid auth token."""
        # Use the invite codes from the settings (may have been set by other
        # test modules loaded first).
        code = db.settings.INVITE_CODES.split(",")[0].strip()
        await db.seed_invite_codes()
        resp = await client.post(
            "/api/auth/verify",
            json={"invite_code": code},
        )
        return resp.json()["token"]

    @pytest.mark.asyncio
    async def test_returns_scenarios_with_auth(self):
        """Authenticated request returns scenario list."""
        # Load templates before making request
        load_templates(str(TEMPLATES_DIR))

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            token = await self._get_token(client)
            resp = await client.get(
                "/api/scenarios",
                headers={"Authorization": f"Bearer {token}"},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 3

    @pytest.mark.asyncio
    async def test_returns_correct_fields_only(self):
        """Response contains only safe metadata fields."""
        load_templates(str(TEMPLATES_DIR))

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            token = await self._get_token(client)
            resp = await client.get(
                "/api/scenarios",
                headers={"Authorization": f"Bearer {token}"},
            )
        data = resp.json()
        allowed_keys = {"id", "title", "description", "difficulty"}
        for scenario in data:
            assert set(scenario.keys()) == allowed_keys

    @pytest.mark.asyncio
    async def test_no_answer_data_in_response(self):
        """Response must not contain answer-key data."""
        load_templates(str(TEMPLATES_DIR))
        raw_text_forbidden = [
            "correct_recommendation",
            "essential_questions",
            "safety_catches",
            "critical_failures",
            "patient_disclosure",
            "contraindicated",
        ]

        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            token = await self._get_token(client)
            resp = await client.get(
                "/api/scenarios",
                headers={"Authorization": f"Bearer {token}"},
            )
        body = resp.text
        for word in raw_text_forbidden:
            assert word not in body, f"Response body should not contain '{word}'"

    @pytest.mark.asyncio
    async def test_requires_auth(self):
        """Request without auth returns 401."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/scenarios")
        assert resp.status_code == 401

    @pytest.mark.asyncio
    async def test_invalid_token_returns_401(self):
        """Request with invalid token returns 401."""
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get(
                "/api/scenarios",
                headers={"Authorization": "Bearer invalidtoken"},
            )
        assert resp.status_code == 401
