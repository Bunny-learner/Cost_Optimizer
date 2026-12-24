"""LangGraph nodes for recommendation generation, savings calculation, and report assembly."""

import json
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from cost_optimizer.config.settings import settings
from cost_optimizer.llm.client import LLMClient, LLMError
from cost_optimizer.schemas.recommendation import (
    ALTERNATIVE_RECOMMENDATION_TYPES,
    RecommendationDraft,
)
from cost_optimizer.schemas.report import CostOptimizationReport
from cost_optimizer.services.recommendation_processor import process_recommendations

MIN_RECOMMENDATIONS = 6
MAX_RECOMMENDATIONS = 10


def load_recommend_prompt() -> str:
    """Load the recommendation generation prompt template."""

    prompt_path = (
        Path(__file__).resolve().parents[2]
        / "prompts"
        / "recommend.txt"
    )
    return prompt_path.read_text(encoding="utf-8")


def _format_recommend_prompt(
    template: str,
    profile: dict[str, Any],
    billing_data: dict[str, Any],
    cost_analysis: dict[str, Any],
) -> str:
    """Substitute placeholders in recommend.txt without touching JSON example braces."""

    return (
        template
        .replace("{project_profile}", json.dumps(profile, indent=2))
        .replace("{billing_data}", json.dumps(billing_data, indent=2))
        .replace("{cost_analysis}", json.dumps(cost_analysis, indent=2))
    )


def generate_recommendations_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Generate 6-10 validated optimization recommendation drafts using the LLM.

    Monetary savings are never calculated by the LLM.
    """

    profile = state.get("project_profile")
    billing_data = state.get("billing_data")
    cost_analysis = state.get("cost_analysis")

    if not profile:
        raise ValueError("Project profile is missing from workflow state.")
    if not billing_data:
        raise ValueError("Billing data is missing from workflow state.")
    if not cost_analysis:
        raise ValueError("Cost analysis is missing from workflow state.")

    client = LLMClient()
    prompt_template = load_recommend_prompt()
    base_prompt = _format_recommend_prompt(
        prompt_template,
        profile,
        billing_data,
        cost_analysis,
    )
    prompt = base_prompt

    max_attempts = settings.max_llm_retries + 1
    last_error = None

    for attempt in range(1, max_attempts + 1):
        try:
            response = client.generate_json(
                prompt=prompt,
                system_prompt=(
                    "You are an experienced cloud cost optimization consultant. "
                    "Return valid JSON only. Do not calculate monetary savings."
                ),
                temperature=0.3,
                max_tokens=4000,
            )

            if isinstance(response, dict):
                raw_recs = response.get("recommendations")
            elif isinstance(response, list):
                raw_recs = response
            else:
                raise ValueError(
                    "Expected a JSON object containing a 'recommendations' list."
                )

            if not isinstance(raw_recs, list):
                raise ValueError("'recommendations' must be a JSON array.")

            if not (MIN_RECOMMENDATIONS <= len(raw_recs) <= MAX_RECOMMENDATIONS):
                raise ValueError(
                    f"Expected between {MIN_RECOMMENDATIONS} and "
                    f"{MAX_RECOMMENDATIONS} recommendations, got {len(raw_recs)}."
                )

            drafts = [
                RecommendationDraft.model_validate(item).model_dump()
                for item in raw_recs
            ]

            if not any(
                d["recommendation_type"] in ALTERNATIVE_RECOMMENDATION_TYPES
                for d in drafts
            ):
                raise ValueError(
                    "Recommendations must be multi-cloud: include at least one "
                    "recommendation with recommendation_type 'open_source', "
                    "'free_tier' or 'alternative_provider'."
                )

            return {
                "recommendation_drafts": drafts,
                "validation_error": "",
                "status": "recommendations_generated",
            }

        except (ValidationError, LLMError, ValueError, TypeError) as exc:
            last_error = str(exc)
            prompt = (
                base_prompt
                + "\n\nYour previous response failed validation."
                + "\nValidation error: "
                + last_error
                + "\nCorrect the response and return valid JSON with 6 to 10 recommendations."
            )

    raise RuntimeError(
        f"Recommendation generation failed after {max_attempts} attempts: "
        f"{last_error}"
    )


def calculate_savings_node(state: dict[str, Any]) -> dict[str, Any]:
    """Calculate monetary savings in Python for all recommendation drafts."""

    drafts = state.get("recommendation_drafts")
    cost_analysis = state.get("cost_analysis")

    if drafts is None:
        raise ValueError("Recommendation drafts are missing from workflow state.")
    if not cost_analysis:
        raise ValueError("Cost analysis is missing from workflow state.")

    recommendations, savings_summary = process_recommendations(
        drafts=drafts,
        cost_analysis=cost_analysis,
        billing_data=state.get("billing_data"),
    )

    return {
        "recommendations": recommendations,
        "savings_summary": savings_summary,
        "status": "savings_calculated",
    }


def generate_report_node(state: dict[str, Any]) -> dict[str, Any]:
    """Assemble and validate the final CostOptimizationReport."""

    profile = state.get("project_profile")
    cost_analysis = state.get("cost_analysis")
    recommendations = state.get("recommendations")
    savings_summary = state.get("savings_summary")

    if not profile:
        raise ValueError("Project profile is missing from workflow state.")
    if not cost_analysis:
        raise ValueError("Cost analysis is missing from workflow state.")
    if recommendations is None:
        raise ValueError("Recommendations are missing from workflow state.")
    if not savings_summary:
        raise ValueError("Savings summary is missing from workflow state.")

    report = CostOptimizationReport.model_validate({
        "project_profile": profile,
        "cost_analysis": cost_analysis,
        "recommendations": recommendations,
        "savings_summary": savings_summary,
    })

    return {
        "report": report.model_dump(),
        "status": "report_generated",
    }
