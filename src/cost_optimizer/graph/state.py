
from typing import TypedDict, Any


class CostOptimizerState(TypedDict, total=False):
    # User input
    project_description: str
    conversation_context: str

    # Profile extraction
    project_profile: dict[str, Any]
    missing_fields: list[str]
    follow_up_question: str
    user_answer: str

    # Retry and error handling
    extraction_attempts: int
    follow_up_count: int
    validation_error: str

    # Billing
    billing_data: dict[str, Any]
    
    billing_attempts: int

    # Cost analysis
    cost_analysis: dict[str, Any]

    # Recommendations & savings
    recommendation_drafts: list[dict[str, Any]]
    recommendations: list[dict[str, Any]]
    savings_summary: dict[str, Any]

    # Final report
    report: dict[str, Any]

    # Workflow status
    status: str
