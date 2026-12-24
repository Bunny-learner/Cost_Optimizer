
import json
from pathlib import Path

from pydantic import ValidationError
from langgraph.types import interrupt

from cost_optimizer.config.settings import settings
from cost_optimizer.llm.client import LLMClient, LLMError
from cost_optimizer.schemas.profile import ProjectProfile


def load_prompt(filename: str) -> str:
    """Load a prompt from the prompts directory."""

    prompt_path = Path(__file__).resolve().parents[2] / "prompts" / filename
    return prompt_path.read_text(encoding="utf-8")


def extract_profile_node(state: dict) -> dict:
    """
    Extract a project profile, validate its structure,
    and check whether mandatory information is available.
    """

    client = LLMClient()

    description = state["project_description"]
    context = state.get("conversation_context", "")

    # Include answers collected during previous follow-ups.
    complete_description = description

    if context:
        complete_description += "\n\nAdditional information:\n" + context

    prompt_template = load_prompt("profile.txt")

    prompt = (
        prompt_template
        + "\n\nUser's project description:\n"
        + complete_description
    )

    max_attempts = settings.max_llm_retries + 1
    last_error = None

    for attempt in range(1, max_attempts + 1):

        try:
            response = client.generate_json(
                prompt=prompt,
                system_prompt=(
                    "You are an expert cloud architect. "
                    "Extract project information accurately. "
                    "Return valid JSON only."
                ),
            )

            profile = ProjectProfile.model_validate(response)

            # Check mandatory business information separately.
            missing_fields = []

            if (
                profile.budget_inr_per_month is None
                or profile.budget_inr_per_month <= 0
            ):
                missing_fields.append("monthly cloud budget")

            if not profile.tech_stack:
                missing_fields.append("technology stack")

            if missing_fields:
                return {
                    "project_profile": profile.model_dump(),
                    "missing_fields": missing_fields,
                    "extraction_attempts": attempt,
                    "validation_error": "",
                    "status": "needs_information",
                }

            return {
                "project_profile": profile.model_dump(),
                "missing_fields": [],
                "extraction_attempts": attempt,
                "validation_error": "",
                "status": "profile_complete",
            }

        except (ValidationError, LLMError, ValueError, TypeError) as exc:
            last_error = str(exc)

            prompt = (
                prompt_template
                + "\n\nUser's project description:\n"
                + complete_description
                + "\n\nYour previous response failed validation."
                + "\nValidation error: "
                + last_error
                + "\nCorrect the response and return valid JSON."
            )

    return {
        "validation_error": (
            f"Profile extraction failed after {max_attempts} attempts: "
            f"{last_error}"
        ),
        "status": "extraction_failed",
    }


def follow_up_node(state: dict) -> dict:
    """
    Ask the LLM to formulate a targeted question
    and pause execution until the user answers.
    """

    client = LLMClient()

    missing_fields = state.get("missing_fields", [])

    profile = state.get("project_profile", {})

    prompt = f"""
You are a cloud solution architect.

The user is describing a software project for cloud cost optimization.

Current project profile:
{json.dumps(profile, indent=2)}

Information still missing:
{json.dumps(missing_fields)}

Generate ONE clear, concise question that collects the missing information.

Rules:
- Ask about all missing mandatory information.
- Do not ask about information already provided.
- If the budget is missing, ask for the monthly cloud budget in INR.
- If the technology stack is missing, ask which technologies are used.
- Keep the question easy to understand.
- Return valid JSON only.

Expected format:
{{
    "question": "Your question here"
}}
"""

    response = client.generate_json(
        prompt=prompt,
        system_prompt=(
            "You generate concise follow-up questions. "
            "Return JSON only."
        ),
        max_tokens=500,
    )

    question = response.get("question")

    if not isinstance(question, str) or not question.strip():
        raise ValueError("LLM did not generate a valid follow-up question.")

    # Pause the graph and wait for the CLI to supply an answer.
    answer = interrupt({
        "question": question,
        "missing_fields": missing_fields,
    })

    if not isinstance(answer, str) or not answer.strip():
        raise ValueError("A non-empty user answer is required.")

    previous_context = state.get("conversation_context", "")

    updated_context = (
        previous_context
        + "\n"
        + question
        + "\nUser's answer: "
        + answer.strip()
    )

    return {
        "follow_up_question": question,
        "user_answer": answer.strip(),
        "conversation_context": updated_context,
        "follow_up_count": state.get("follow_up_count", 0) + 1,
    }
