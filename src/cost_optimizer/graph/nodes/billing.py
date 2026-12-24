
import json
from pathlib import Path

from pydantic import ValidationError

from cost_optimizer.config.settings import settings
from cost_optimizer.llm.client import LLMClient, LLMError
from cost_optimizer.schemas.billing import BillingData


def load_billing_prompt() -> str:
    """Load the billing generation prompt."""

    prompt_path = (
        Path(__file__).resolve().parents[2]
        / "prompts"
        / "billing.txt"
    )

    return prompt_path.read_text(encoding="utf-8")


def generate_billing_node(state: dict) -> dict:
    """Generate and validate synthetic cloud billing data."""

    profile = state.get("project_profile")

    if not profile:
        raise ValueError("Project profile is missing.")

    budget = profile.get("budget_inr_per_month")

    if budget is None or budget <= 0:
        raise ValueError("A valid monthly budget is required.")

    client = LLMClient()

    prompt_template = load_billing_prompt()

    prompt = (
        prompt_template
        .replace("{project_profile}", json.dumps(profile, indent=2))
        .replace("{monthly_budget}", str(budget))
    )

    max_attempts = settings.max_llm_retries + 1
    last_error = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = client.generate_json(
                prompt=prompt,
                system_prompt=(
                    "You are an expert cloud billing data generator. "
                    "Generate realistic synthetic billing records. "
                    "Return valid JSON only."
                ),
                temperature=0.4,
                max_tokens=4000,
            )

            billing_data = BillingData.model_validate(response)

            # Return validated data to the graph.
            return {
                "billing_data": billing_data.model_dump(),
                "billing_attempts": attempt,
                "validation_error": "",
                "status": "billing_generated",
            }

        except (ValidationError, LLMError, ValueError, TypeError) as exc:
            last_error = str(exc)

            prompt = (
                prompt_template
                .replace("{project_profile}", json.dumps(profile, indent=2))
                .replace("{monthly_budget}", str(budget))            
                + "\n\nYour previous response was invalid."
                + "\nValidation error: "
                + last_error
                + "\nCorrect the response and return valid JSON."
            )

    raise RuntimeError(
        f"Billing generation failed after {max_attempts} attempts: "
        f"{last_error}"
    )
