"""Deterministic cloud cost calculation service."""

from collections import defaultdict
from typing import Any

from cost_optimizer.schemas.analysis import CostAnalysis, ServiceCost
from cost_optimizer.schemas.billing import BillingData

HIGH_COST_THRESHOLD_PERCENT = 25.0


def calculate_cost_analysis(
    billing_data: BillingData | dict[str, Any],
    monthly_budget_inr: float,
) -> dict[str, Any]:
    """
    Calculate deterministic monthly cloud cost metrics from validated billing data.

    Uses the convention:
        budget_variance_inr = total_monthly_cost_inr - monthly_budget_inr
    Positive means over budget; negative means under budget.
    """

    if monthly_budget_inr <= 0:
        raise ValueError("monthly_budget_inr must be greater than 0.")

    validated_billing = (
        billing_data
        if isinstance(billing_data, BillingData)
        else BillingData.model_validate(billing_data)
    )

    service_totals: dict[str, float] = defaultdict(float)
    for record in validated_billing.records:
        service_name = record.service.strip()
        service_totals[service_name] += record.cost_inr

    total_monthly_cost = round(sum(service_totals.values()), 2)

    service_costs: list[ServiceCost] = []
    for service_name, raw_cost in sorted(
        service_totals.items(),
        key=lambda item: (-item[1], item[0]),
    ):
        service_total = round(raw_cost, 2)
        if total_monthly_cost > 0:
            pct = round((service_total / total_monthly_cost) * 100.0, 2)
            pct = min(pct, 100.0)
        else:
            pct = 0.0

        service_costs.append(
            ServiceCost(
                service=service_name,
                total_cost_inr=service_total,
                percentage_of_total=pct,
            )
        )

    high_cost_services = [
        sc.service
        for sc in service_costs
        if sc.percentage_of_total >= HIGH_COST_THRESHOLD_PERCENT
    ]
    if not high_cost_services and service_costs and total_monthly_cost > 0:
        high_cost_services = [service_costs[0].service]

    budget_variance = round(total_monthly_cost - monthly_budget_inr, 2)
    is_over_budget = total_monthly_cost > monthly_budget_inr

    analysis = CostAnalysis(
        total_monthly_cost_inr=total_monthly_cost,
        monthly_budget_inr=round(monthly_budget_inr, 2),
        budget_variance_inr=budget_variance,
        is_over_budget=is_over_budget,
        service_costs=service_costs,
        high_cost_services=high_cost_services,
    )
    return analysis.model_dump()
