
from pydantic import BaseModel, Field

from cost_optimizer.schemas.profile import ProjectProfile
from cost_optimizer.schemas.analysis import CostAnalysis
from cost_optimizer.schemas.recommendation import Recommendation


class SavingsSummary(BaseModel):
    """Overall estimated savings."""

    total_potential_savings_inr: float = Field(ge=0)

    savings_percentage: float = Field(
        ge=0,
        le=100
    )

    estimated_monthly_cost_after_savings_inr: float = Field(
        ge=0
    )


class CostOptimizationReport(BaseModel):
    """Complete cloud cost optimization report."""

    project_profile: ProjectProfile

    cost_analysis: CostAnalysis

    recommendations: list[Recommendation]

    savings_summary: SavingsSummary
