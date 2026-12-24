"""Unit tests for Pydantic schemas."""

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from cost_optimizer.schemas.analysis import CostAnalysis
from cost_optimizer.schemas.billing import BillingData
from cost_optimizer.schemas.profile import ProjectProfile
from cost_optimizer.schemas.recommendation import Recommendation, RecommendationDraft
from cost_optimizer.schemas.report import CostOptimizationReport, SavingsSummary

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def test_project_profile_valid_and_optional_fields():
    profile_data = json.loads(
        (FIXTURES_DIR / "profile_response.json").read_text(encoding="utf-8")
    )
    profile = ProjectProfile.model_validate(profile_data)
    assert profile.project_name == "QuickBite"
    assert profile.budget_inr_per_month == 75000.0
    assert "FastAPI" in profile.tech_stack

    minimal = ProjectProfile(project_name="Demo", project_description="Simple app")
    assert minimal.budget_inr_per_month is None
    assert minimal.tech_stack == []


def test_project_profile_rejects_negative_budget():
    with pytest.raises(ValidationError):
        ProjectProfile(
            project_name="Bad",
            project_description="Negative budget",
            budget_inr_per_month=-100.0,
        )


def test_billing_data_valid_record_count():
    billing_data = json.loads(
        (FIXTURES_DIR / "billing_response.json").read_text(encoding="utf-8")
    )
    validated = BillingData.model_validate(billing_data)
    assert 12 <= len(validated.records) <= 20


def test_billing_data_rejects_fewer_than_12_records():
    billing_data = json.loads(
        (FIXTURES_DIR / "billing_response.json").read_text(encoding="utf-8")
    )
    billing_data["records"] = billing_data["records"][:11]
    with pytest.raises(ValidationError):
        BillingData.model_validate(billing_data)


def test_billing_data_rejects_more_than_20_records():
    billing_data = json.loads(
        (FIXTURES_DIR / "billing_response.json").read_text(encoding="utf-8")
    )
    extra = billing_data["records"][0]
    billing_data["records"] = billing_data["records"] + [extra] * 9
    assert len(billing_data["records"]) == 21
    with pytest.raises(ValidationError):
        BillingData.model_validate(billing_data)


def test_recommendation_draft_and_enriched_schema():
    rec_data = json.loads(
        (FIXTURES_DIR / "recommendation_response.json").read_text(encoding="utf-8")
    )
    draft = RecommendationDraft.model_validate(rec_data["recommendations"][0])
    assert draft.estimated_savings_percentage == 20.0

    with pytest.raises(ValidationError):
        RecommendationDraft.model_validate({
            **rec_data["recommendations"][0],
            "estimated_savings_percentage": 150.0,
        })

    enriched = Recommendation(
        **draft.model_dump(),
        current_cost_inr=35500.0,
        potential_savings_inr=7100.0,
    )
    assert enriched.potential_savings_inr == 7100.0


def test_cost_analysis_and_report_schemas():
    profile = ProjectProfile.model_validate(
        json.loads((FIXTURES_DIR / "profile_response.json").read_text(encoding="utf-8"))
    )
    analysis = CostAnalysis(
        total_monthly_cost_inr=88000.0,
        monthly_budget_inr=75000.0,
        budget_variance_inr=13000.0,
        is_over_budget=True,
        service_costs=[],
        high_cost_services=["Compute"],
    )
    summary = SavingsSummary(
        total_potential_savings_inr=15000.0,
        savings_percentage=17.05,
        estimated_monthly_cost_after_savings_inr=73000.0,
    )
    report = CostOptimizationReport(
        project_profile=profile,
        cost_analysis=analysis,
        recommendations=[],
        savings_summary=summary,
    )
    assert report.cost_analysis.is_over_budget is True
