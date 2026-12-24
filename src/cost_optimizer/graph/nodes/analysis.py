"""LangGraph node for deterministic Python cloud cost analysis."""

from typing import Any

from cost_optimizer.services.cost_calculator import calculate_cost_analysis


def analyze_costs_node(state: dict[str, Any]) -> dict[str, Any]:
    """
    Calculate cloud expenditure metrics from billing_data using Python.

    Never uses an LLM for financial calculations.
    """

    profile = state.get("project_profile")
    if not profile:
        raise ValueError("Project profile is missing from workflow state.")

    budget = profile.get("budget_inr_per_month")
    if budget is None or budget <= 0:
        raise ValueError("A valid monthly budget is required for cost analysis.")

    billing_data = state.get("billing_data")
    if not billing_data:
        raise ValueError("Billing data is missing from workflow state.")

    cost_analysis = calculate_cost_analysis(
        billing_data=billing_data,
        monthly_budget_inr=float(budget),
    )

    return {
        "cost_analysis": cost_analysis,
        "status": "costs_analyzed",
    }
