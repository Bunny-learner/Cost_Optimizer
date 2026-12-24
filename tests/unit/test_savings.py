"""Unit tests for savings calculations and recommendation processing."""

import json
from pathlib import Path

from cost_optimizer.services.cost_calculator import calculate_cost_analysis
from cost_optimizer.services.recommendation_processor import process_recommendations
from cost_optimizer.services.savings import (
    calculate_savings_summary,
    calculate_service_savings,
)

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def test_calculate_service_savings_formula_and_limits():
    assert calculate_service_savings(10000.0, 25.0) == 2500.0
    assert calculate_service_savings(10000.0, 100.0) == 10000.0
    # Capped at 100% / current service cost
    assert calculate_service_savings(10000.0, 150.0) == 10000.0
    assert calculate_service_savings(0.0, 25.0) == 0.0
    assert calculate_service_savings(10000.0, 0.0) == 0.0


def test_process_recommendations_and_unmatched_service():
    billing = json.loads(
        (FIXTURES_DIR / "billing_response.json").read_text(encoding="utf-8")
    )
    recs_raw = json.loads(
        (FIXTURES_DIR / "recommendation_response.json").read_text(encoding="utf-8")
    )["recommendations"]

    # Add an unmatched service recommendation to ensure it safely gets 0.0
    recs_raw.append({
        "title": "Optimize unknown service",
        "service": "NonExistentService",
        "recommendation_type": "other",
        "description": "Should not invent cost.",
        "implementation_steps": ["Check service"],
        "estimated_savings_percentage": 50.0,
        "effort": "low",
        "risk": "low",
        "applicable_providers": ["AWS"],
    })

    cost_analysis = calculate_cost_analysis(billing, monthly_budget_inr=75000.0)
    enriched, summary = process_recommendations(recs_raw, cost_analysis)

    assert len(enriched) == len(recs_raw)
    unknown = enriched[-1]
    assert unknown["current_cost_inr"] == 0.0
    assert unknown["potential_savings_inr"] == 0.0

    # Compute = 35500 -> 20% = 7100, 10% = 3550
    assert enriched[0]["current_cost_inr"] == 35500.0
    assert enriched[0]["potential_savings_inr"] == 7100.0
    assert summary["total_potential_savings_inr"] <= cost_analysis["total_monthly_cost_inr"]
    assert summary["estimated_monthly_cost_after_savings_inr"] == round(
        cost_analysis["total_monthly_cost_inr"] - summary["total_potential_savings_inr"],
        2,
    )


def test_savings_summary_caps_total_at_monthly_expenditure():
    rec = {
        "title": "Big saving",
        "service": "Compute",
        "recommendation_type": "rightsizing",
        "description": "Save 90%",
        "implementation_steps": ["Resize"],
        "estimated_savings_percentage": 90.0,
        "effort": "low",
        "risk": "low",
        "applicable_providers": [],
        "current_cost_inr": 9000.0,
        "potential_savings_inr": 8100.0,
    }
    summary = calculate_savings_summary([rec, rec], total_monthly_cost_inr=10000.0)
    assert summary.total_potential_savings_inr == 10000.0
    assert summary.savings_percentage == 100.0
    assert summary.estimated_monthly_cost_after_savings_inr == 0.0


def test_resource_level_matching_and_overlapping_compounding():
    billing = json.loads(
        (FIXTURES_DIR / "billing_response.json").read_text(encoding="utf-8")
    )
    cost_analysis = calculate_cost_analysis(billing, monthly_budget_inr=75000.0)

    # In fixture: Database = 25000 (pg-primary-01 = 18000, pg-replica-01 = 7000)
    drafts = [
        {
            "title": "Right-size primary PostgreSQL",
            "service": "Database",
            "resource_id": "pg-primary-01",
            "recommendation_type": "rightsizing",
            "description": "Downsize primary DB.",
            "implementation_steps": ["Resize"],
            "estimated_savings_percentage": 20.0,
            "effort": "medium",
            "risk": "low",
            "applicable_providers": ["AWS"],
        },
        {
            "title": "Reserved capacity for primary PostgreSQL",
            "service": "Database",
            "resource_id": "pg-primary-01",
            "recommendation_type": "reserved_capacity",
            "description": "1-year reserved DB.",
            "implementation_steps": ["Reserve"],
            "estimated_savings_percentage": 25.0,
            "effort": "low",
            "risk": "low",
            "applicable_providers": ["AWS"],
        },
        {
            "title": "Downsize read replica",
            "service": "Database",
            "resource_id": "pg-replica-01",
            "recommendation_type": "rightsizing",
            "description": "Downsize replica.",
            "implementation_steps": ["Resize"],
            "estimated_savings_percentage": 10.0,
            "effort": "low",
            "risk": "low",
            "applicable_providers": ["AWS"],
        },
        {
            "title": "Invented resource",
            "service": "Database",
            "resource_id": "nonexistent-db-99",
            "recommendation_type": "other",
            "description": "Should not match.",
            "implementation_steps": ["None"],
            "estimated_savings_percentage": 50.0,
            "effort": "low",
            "risk": "low",
            "applicable_providers": ["AWS"],
        },
    ]

    enriched, summary = process_recommendations(drafts, cost_analysis, billing_data=billing)

    # pg-primary-01 uses 18000 (not 25000 Database total)
    assert enriched[0]["current_cost_inr"] == 18000.0
    assert enriched[0]["potential_savings_inr"] == 3600.0

    # Second rec on pg-primary-01 compounds on remaining 14400 -> 14400 * 25% = 3600
    assert enriched[1]["current_cost_inr"] == 18000.0
    assert enriched[1]["potential_savings_inr"] == 3600.0

    # pg-replica-01 uses 7000 (not 25000 Database total)
    assert enriched[2]["current_cost_inr"] == 7000.0
    assert enriched[2]["potential_savings_inr"] == 700.0

    # Unknown resource_id gets 0.0
    assert enriched[3]["current_cost_inr"] == 0.0
    assert enriched[3]["potential_savings_inr"] == 0.0

    assert summary["total_potential_savings_inr"] == 7900.0
