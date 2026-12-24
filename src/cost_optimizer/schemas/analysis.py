
from pydantic import BaseModel, Field


class ServiceCost(BaseModel):
    """Cost breakdown for an individual cloud service."""

    service: str

    total_cost_inr: float = Field(ge=0)

    percentage_of_total: float = Field(
        ge=0,
        le=100
    )


class CostAnalysis(BaseModel):
    """Overall monthly cloud cost analysis."""

    total_monthly_cost_inr: float = Field(ge=0)

    monthly_budget_inr: float = Field(gt=0)

    budget_variance_inr: float

    is_over_budget: bool

    service_costs: list[ServiceCost]

    high_cost_services: list[str]
