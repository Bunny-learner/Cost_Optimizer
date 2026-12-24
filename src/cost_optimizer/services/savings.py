"""Deterministic monetary savings calculation service."""

from typing import Sequence

from cost_optimizer.schemas.recommendation import Recommendation
from cost_optimizer.schemas.report import SavingsSummary


def calculate_service_savings(
    current_service_cost_inr: float,
    estimated_savings_percentage: float,
) -> float:
    """
    Calculate potential monetary savings for a service.

    Formula:
        potential_savings = current_service_cost * estimated_savings_percentage / 100

    Savings are non-negative and never exceed current_service_cost_inr.
    """

    if current_service_cost_inr <= 0 or estimated_savings_percentage <= 0:
        return 0.0

    clamped_pct = min(float(estimated_savings_percentage), 100.0)
    raw_savings = current_service_cost_inr * clamped_pct / 100.0
    capped_savings = min(raw_savings, current_service_cost_inr)
    return round(capped_savings, 2)


def calculate_savings_summary(
    recommendations: Sequence[Recommendation | dict],
    total_monthly_cost_inr: float,
) -> SavingsSummary:
    """
    Aggregate total potential savings across recommendations.

    Ensures total_potential_savings_inr never exceeds total_monthly_cost_inr.
    """

    if total_monthly_cost_inr < 0:
        raise ValueError("total_monthly_cost_inr cannot be negative.")

    validated_recs = [
        rec if isinstance(rec, Recommendation) else Recommendation.model_validate(rec)
        for rec in recommendations
    ]

    raw_total_savings = sum(rec.potential_savings_inr for rec in validated_recs)
    capped_total_savings = round(min(raw_total_savings, total_monthly_cost_inr), 2)

    if total_monthly_cost_inr > 0:
        savings_pct = round(
            min((capped_total_savings / total_monthly_cost_inr) * 100.0, 100.0),
            2,
        )
    else:
        savings_pct = 0.0

    estimated_after = round(
        max(0.0, total_monthly_cost_inr - capped_total_savings),
        2,
    )

    return SavingsSummary(
        total_potential_savings_inr=capped_total_savings,
        savings_percentage=savings_pct,
        estimated_monthly_cost_after_savings_inr=estimated_after,
    )
