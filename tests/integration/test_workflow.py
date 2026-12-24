"""Integration tests for the complete LangGraph Cost Optimizer workflow."""

import json
from pathlib import Path

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command

from cost_optimizer.graph.builder import build_workflow_graph
from cost_optimizer.schemas.report import CostOptimizationReport

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _load_fixture(name: str) -> dict:
    return json.loads((FIXTURES_DIR / name).read_text(encoding="utf-8"))


def test_full_workflow_with_follow_up_interrupt(mocker):
    """Test end-to-end graph execution including missing info interrupt & resume."""

    incomplete_profile = {
        "project_name": "QuickBite",
        "project_description": "On-demand food delivery platform.",
        "budget_inr_per_month": None,
        "tech_stack": [],
        "non_functional_requirements": ["99.9% uptime"],
    }
    follow_up_payload = {
        "question": "What is your monthly cloud budget in INR and what technology stack are you using?"
    }
    complete_profile = _load_fixture("profile_response.json")
    billing_response = _load_fixture("billing_response.json")
    recommendation_response = _load_fixture("recommendation_response.json")

    mock_client = mocker.MagicMock()
    mock_client.generate_json.side_effect = [
        incomplete_profile,
        follow_up_payload,
        follow_up_payload,
        complete_profile,
        billing_response,
        recommendation_response,
    ]

    mocker.patch("cost_optimizer.graph.nodes.profile.LLMClient", return_value=mock_client)
    mocker.patch("cost_optimizer.graph.nodes.billing.LLMClient", return_value=mock_client)
    mocker.patch("cost_optimizer.graph.nodes.recommend.LLMClient", return_value=mock_client)

    graph = build_workflow_graph(MemorySaver())
    config = {"configurable": {"thread_id": "test-workflow-interrupt"}}

    initial_result = graph.invoke(
        {
            "project_description": "We are building QuickBite, a food delivery app.",
            "conversation_context": "",
            "follow_up_count": 0,
        },
        config=config,
    )

    assert "__interrupt__" in initial_result
    interrupt_value = initial_result["__interrupt__"][0].value
    assert "monthly cloud budget" in interrupt_value["missing_fields"]
    assert "technology stack" in interrupt_value["missing_fields"]

    final_result = graph.invoke(
        Command(resume="Our budget is 75000 INR/month and we use FastAPI, PostgreSQL, Redis, React Native."),
        config=config,
    )

    assert final_result["status"] == "report_generated"
    report = CostOptimizationReport.model_validate(final_result["report"])
    assert report.project_profile.project_name == "QuickBite"
    assert report.cost_analysis.total_monthly_cost_inr == 85000.0
    assert report.cost_analysis.budget_variance_inr == 10000.0
    assert report.cost_analysis.is_over_budget is True
    assert len(report.recommendations) == 6
    assert report.savings_summary.total_potential_savings_inr > 0
    assert report.savings_summary.estimated_monthly_cost_after_savings_inr < 85000.0


def test_recommendation_validation_retry(mocker):
    """Test that invalid LLM recommendation output triggers retry with validation error."""

    complete_profile = _load_fixture("profile_response.json")
    billing_response = _load_fixture("billing_response.json")
    recommendation_response = _load_fixture("recommendation_response.json")

    invalid_recommendations = {
        "recommendations": [
            {"title": "Too few and invalid"}
        ]
    }

    mock_client = mocker.MagicMock()
    mock_client.generate_json.side_effect = [
        complete_profile,
        billing_response,
        invalid_recommendations,
        recommendation_response,
    ]

    mocker.patch("cost_optimizer.graph.nodes.profile.LLMClient", return_value=mock_client)
    mocker.patch("cost_optimizer.graph.nodes.billing.LLMClient", return_value=mock_client)
    mocker.patch("cost_optimizer.graph.nodes.recommend.LLMClient", return_value=mock_client)

    graph = build_workflow_graph(MemorySaver())
    config = {"configurable": {"thread_id": "test-workflow-retry"}}

    final_result = graph.invoke(
        {
            "project_description": "QuickBite with 75000 INR budget using FastAPI, PostgreSQL, Redis, React Native.",
            "conversation_context": "",
            "follow_up_count": 0,
        },
        config=config,
    )

    assert final_result["status"] == "report_generated"
    assert mock_client.generate_json.call_count == 4


def test_recommendations_without_alternatives_trigger_retry(mocker):
    """A response with no open_source/free_tier/alternative_provider item is retried."""

    complete_profile = _load_fixture("profile_response.json")
    billing_response = _load_fixture("billing_response.json")
    recommendation_response = _load_fixture("recommendation_response.json")

    single_cloud_only = json.loads(json.dumps(recommendation_response))
    for rec in single_cloud_only["recommendations"]:
        rec["recommendation_type"] = "rightsizing"

    mock_client = mocker.MagicMock()
    mock_client.generate_json.side_effect = [
        complete_profile,
        billing_response,
        single_cloud_only,
        recommendation_response,
    ]

    mocker.patch("cost_optimizer.graph.nodes.profile.LLMClient", return_value=mock_client)
    mocker.patch("cost_optimizer.graph.nodes.billing.LLMClient", return_value=mock_client)
    mocker.patch("cost_optimizer.graph.nodes.recommend.LLMClient", return_value=mock_client)

    graph = build_workflow_graph(MemorySaver())
    config = {"configurable": {"thread_id": "test-workflow-multicloud"}}

    final_result = graph.invoke(
        {
            "project_description": "QuickBite with 75000 INR budget using FastAPI, PostgreSQL, Redis, React Native.",
            "conversation_context": "",
            "follow_up_count": 0,
        },
        config=config,
    )

    assert final_result["status"] == "report_generated"
    assert mock_client.generate_json.call_count == 4
    retry_prompt = mock_client.generate_json.call_args_list[3].kwargs["prompt"]
    assert "multi-cloud" in retry_prompt
