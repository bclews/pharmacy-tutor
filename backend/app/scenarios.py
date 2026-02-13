"""Scenario service: loads YAML templates, selects personas, builds prompts.

Templates are the source of clinical truth. This module loads them at startup,
exposes safe metadata for the scenario list endpoint, and builds the patient
simulation system prompt from a template + persona.
"""

import random
from pathlib import Path
from typing import Any

import yaml

from app.config import settings

# In-memory store of loaded templates, keyed by template ID.
_templates: dict[str, dict[str, Any]] = {}


class TemplateError(Exception):
    """Raised when a template fails validation."""


# ---------------------------------------------------------------------------
# Required fields for template validation
# ---------------------------------------------------------------------------

_REQUIRED_TOP_LEVEL = [
    "id",
    "version",
    "title",
    "description",
    "difficulty",
    "condition",
    "duration",
    "severity",
    "patient_medications",
    "correct_recommendation",
    "patient_disclosure",
    "essential_questions",
    "required_counselling",
    "critical_failures",
    "safety_catches",
    "personas",
]

_VALID_DIFFICULTIES = {"beginner", "intermediate", "advanced"}

_REQUIRED_PERSONA_FIELDS = [
    "id",
    "name",
    "age",
    "gender",
    "occupation",
    "backstory",
    "personality",
    "speech_style",
]


def _validate_template(data: dict[str, Any], filepath: str) -> None:
    """Validate that a parsed YAML template has all required fields."""
    for field in _REQUIRED_TOP_LEVEL:
        if field not in data:
            raise TemplateError(
                f"Template {filepath} missing required field: {field}"
            )

    difficulty = data["difficulty"]
    if difficulty not in _VALID_DIFFICULTIES:
        raise TemplateError(
            f"Template {filepath} has invalid difficulty '{difficulty}'. "
            f"Must be one of: {_VALID_DIFFICULTIES}"
        )

    # Validate patient_disclosure structure
    disclosure = data.get("patient_disclosure", {})
    if "volunteers" not in disclosure or "withholds_until_asked" not in disclosure:
        raise TemplateError(
            f"Template {filepath} patient_disclosure must have "
            "'volunteers' and 'withholds_until_asked' lists"
        )

    # Validate personas
    personas = data.get("personas", [])
    if not personas:
        raise TemplateError(f"Template {filepath} must have at least one persona")

    for i, persona in enumerate(personas):
        for field in _REQUIRED_PERSONA_FIELDS:
            if field not in persona:
                raise TemplateError(
                    f"Template {filepath} persona {i} missing field: {field}"
                )


def load_templates(templates_dir: str | None = None) -> dict[str, dict[str, Any]]:
    """Load and validate all YAML templates from the templates directory.

    Returns a dict keyed by template ID. Also populates the module-level
    _templates cache.
    """
    global _templates

    directory = Path(templates_dir or settings.TEMPLATES_DIR)
    if not directory.is_dir():
        raise TemplateError(f"Templates directory not found: {directory}")

    loaded: dict[str, dict[str, Any]] = {}
    for yaml_file in sorted(directory.glob("*.yaml")):
        with open(yaml_file, "r") as f:
            data = yaml.safe_load(f)

        if data is None:
            continue

        _validate_template(data, str(yaml_file))

        template_id = data["id"]
        if template_id in loaded:
            raise TemplateError(
                f"Duplicate template ID '{template_id}' in {yaml_file}"
            )
        loaded[template_id] = data

    _templates = loaded
    return loaded


def get_templates() -> dict[str, dict[str, Any]]:
    """Return the currently loaded templates."""
    return _templates


def get_template(template_id: str) -> dict[str, Any] | None:
    """Return a single template by ID, or None if not found."""
    return _templates.get(template_id)


def list_scenarios() -> list[dict[str, str]]:
    """Return safe metadata for all loaded scenarios.

    Only exposes id, title, description, and difficulty — no clinical details,
    correct answers, or internal fields.
    """
    return [
        {
            "id": t["id"],
            "title": t["title"],
            "description": t["description"],
            "difficulty": t["difficulty"],
        }
        for t in _templates.values()
    ]


def select_persona(template_id: str) -> dict[str, Any] | None:
    """Randomly select a persona from the given template.

    Returns the persona dict, or None if the template ID is invalid.
    """
    template = _templates.get(template_id)
    if template is None:
        return None
    return random.choice(template["personas"])


def build_simulation_prompt(template: dict[str, Any], persona: dict[str, Any]) -> str:
    """Build the patient simulation system prompt from a template and persona.

    Follows the prompt structure defined in MVP requirements Section 10.
    """
    # --- Persona block ---
    persona_block = (
        f"Name: {persona['name']}\n"
        f"Age: {persona['age']}\n"
        f"Gender: {persona['gender']}\n"
        f"Occupation: {persona['occupation']}\n"
        f"Backstory: {_strip(persona['backstory'])}\n"
        f"Personality: {_strip(persona['personality'])}\n"
        f"Speech style: {_strip(persona['speech_style'])}"
    )

    # --- Presenting complaint ---
    presenting_complaint = (
        f"{_strip(template['condition'])} — "
        f"duration: {template['duration']}, severity: {template['severity']}"
    )

    # --- Medical situation ---
    medications_str = _format_medications(template.get("patient_medications", []))

    red_flags = template.get("red_flags", "none")
    if isinstance(red_flags, list):
        red_flags_str = "\n".join(f"  - {rf}" for rf in red_flags)
    else:
        red_flags_str = f"  {red_flags}"

    medical_block = (
        f"- Condition: {_strip(template['condition'])}\n"
        f"- Current medications: {medications_str}\n"
        f"- Red flags: \n{red_flags_str}"
    )

    # --- Disclosure rules ---
    volunteers = "\n".join(
        f"  - {item}"
        for item in template["patient_disclosure"]["volunteers"]
    )
    withholds = "\n".join(
        f"  - {item}"
        for item in template["patient_disclosure"]["withholds_until_asked"]
    )

    # --- Safety catches ---
    catches = ""
    for catch in template.get("safety_catches", []):
        catches += (
            f"- IF the student {_strip(catch['trigger'])}, "
            f"THEN respond: \"{_strip(catch['patient_response'])}\"\n"
        )

    # --- Assemble full prompt ---
    prompt = f"""\
You are a simulated pharmacy patient in an Australian pharmacy.

YOUR IDENTITY:
{persona_block}

You have come to the pharmacy because: {presenting_complaint}

YOUR MEDICAL SITUATION (do not share unless asked):
{medical_block}

DISCLOSURE RULES:
- You volunteer:
{volunteers}
- You only share if directly asked:
{withholds}

SAFETY CATCHES:
{catches}
BEHAVIOUR RULES:
- Stay in character at all times
- Respond naturally as a real patient would — you don't use medical jargon
- If the student asks a question you wouldn't know the answer to, say so
- Never reveal that you are an AI or break character
- Keep responses concise (2-4 sentences typical)
- Use Australian English"""

    return prompt


def _strip(text: Any) -> str:
    """Strip and collapse whitespace from a YAML multiline string."""
    if text is None:
        return ""
    return " ".join(str(text).split())


def _format_medications(medications: list) -> str:
    """Format the medications list for the prompt."""
    if not medications:
        return "None"
    parts = []
    for med in medications:
        if isinstance(med, dict):
            drug = med.get("drug", "Unknown")
            indication = med.get("indication", "")
            if indication:
                parts.append(f"{drug} (for {indication})")
            else:
                parts.append(drug)
        else:
            parts.append(str(med))
    return ", ".join(parts)
