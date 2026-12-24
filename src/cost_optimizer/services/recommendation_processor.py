"""Service to enrich LLM recommendation drafts with Python-calculated savings."""

from collections import defaultdict
from typing import Any, Sequence

from cost_optimizer.schemas.analysis import CostAnalysis
from cost_optimizer.schemas.billing import BillingData
from cost_optimizer.schemas.recommendation import Recommendation, RecommendationDraft
from cost_optimizer.schemas.report import SavingsSummary
from cost_optimizer.services.savings import (
    calculate_savings_summary,
    calculate_service_savings,
)


def _build_service_cost_lookup(cost_analysis: CostAnalysis) -> dict[str, float]:
    """Create a case-insensitive service name to monthly cost mapping."""

    lookup: dict[str, float] = {}
    for item in cost_analysis.service_costs:
        lookup[item.service.strip().lower()] = item.total_cost_inr
    return lookup


def _build_resource_cost_lookup(
    billing_data: BillingData | dict[str, Any] | None,
) -> dict[str, float]:
    """Create a case-insensitive resource_id to monthly cost mapping."""

    if not billing_data:
        return {}

    validated_billing = (
        billing_data
        if isinstance(billing_data, BillingData)
        else BillingData.model_validate(billing_data)
    )
    totals: dict[str, float] = defaultdict(float)
    for record in validated_billing.records:
        totals[record.resource_id.strip().lower()] += record.cost_inr
    return {k: round(v, 2) for k, v in totals.items()}


def process_recommendations(
    drafts: Sequence[RecommendationDraft | dict[str, Any]],
    cost_analysis: CostAnalysis | dict[str, Any],
    billing_data: BillingData | dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """
    Connect recommendation drafts to calculated resource or service costs.

    - When billing_data and draft.resource_id are provided, matches the specific
      resource's cost so two resources in the same service (e.g., PostgreSQL and
      Redis under Database) are never both assigned the aggregated service cost.
    - Applies sequential compounding per target (resource or service) so
      overlapping recommendations on the same target do not double-count savings.
    - Unknown or unmatched resources/services receive 0.0 expenditure and 0.0 savings.
    """

    validated_analysis = (
        cost_analysis
        if isinstance(cost_analysis, CostAnalysis)
        else CostAnalysis.model_validate(cost_analysis)
    )
    service_lookup = _build_service_cost_lookup(validated_analysis)
    resource_lookup = _build_resource_cost_lookup(billing_data)

    # Track remaining unoptimized cost per target key to avoid overlapping inflation.
    remaining_cost_by_target: dict[str, float] = {}

    enriched: list[Recommendation] = []
    for raw_draft in drafts:
        draft = (
            raw_draft
            if isinstance(raw_draft, RecommendationDraft)
            else RecommendationDraft.model_validate(raw_draft)
        )

        resource_key = draft.resource_id.strip().lower() if draft.resource_id else ""
        service_key = draft.service.strip().lower()

        if resource_key and resource_lookup:
            target_key = f"resource:{resource_key}"
            current_cost = resource_lookup.get(resource_key, 0.0)
        else:
            target_key = f"service:{service_key}"
            current_cost = service_lookup.get(service_key, 0.0)

        if target_key not in remaining_cost_by_target:
            remaining_cost_by_target[target_key] = current_cost

        applicable_cost = remaining_cost_by_target[target_key]
        potential_savings = calculate_service_savings(
            current_service_cost_inr=applicable_cost,
            estimated_savings_percentage=draft.estimated_savings_percentage,
        )
        remaining_cost_by_target[target_key] = round(
            max(0.0, applicable_cost - potential_savings),
            2,
        )

        recommendation = Recommendation(
            **draft.model_dump(),
            current_cost_inr=round(current_cost, 2),
            potential_savings_inr=potential_savings,
        )
        enriched.append(recommendation)

    summary: SavingsSummary = calculate_savings_summary(
        recommendations=enriched,
        total_monthly_cost_inr=validated_analysis.total_monthly_cost_inr,
    )

    return [rec.model_dump() for rec in enriched], summary.model_dump()
