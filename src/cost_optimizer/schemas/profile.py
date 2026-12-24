
from pydantic import BaseModel, Field


class ProjectProfile(BaseModel):
    """Project information extracted from the user's description."""

    project_name: str = Field(
        description="Name of the project"
    )

    project_description: str = Field(
        description="Description of the project"
    )

    budget_inr_per_month: float | None = Field(
        default=None,
        ge=0,
        description="Monthly cloud budget in INR"
    )

    tech_stack: list[str] = Field(
        default_factory=list,
        description="Technologies used by the project"
    )

    non_functional_requirements: list[str] = Field(
        default_factory=list,
        description="Performance, availability, security and scalability requirements"
    )
