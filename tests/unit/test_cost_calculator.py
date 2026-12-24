"""Unit tests for deterministic cloud cost calculations."""

import json
from pathlib import Path

import pytest

from cost_optimizer.services.cost_calculator import calculate_cost_analysis

FIXTURES_DIR = Path(__file__).resolve().parents[1] / "fixtures"


def _load_billing_fixture() -> dict:
    return json.loads(
        (FIXTURES_DIR / "billing_response.json").read_text(encoding="utf-8")
    )


def test_cost_analysis_over_budget():
    billing = _load_billing_fixture()
    # Fixture total: 22000+10000+3500 (Compute=35500) + 18000+7000 (Database=25000)
    # + 8500 (Cache) + 5500 (Storage) + 6500 (Networking) + 4000 (Monitoring) = 85000.0
    result = calculate_cost_analysis(billing, monthly_budget_inr=75000.0)

    assert result["total_monthly_cost_inr"] == 85000.0
    assert result["monthly_budget_inr"] == 75000.0
    assert result["budget_variance_inr"] == 10000.0
    assert result["is_over_budget"] is True
    assert "Compute" in result["high_cost_services"]
    assert "Database" in result["high_cost_services"]

    total_pct = sum(item["percentage_of_total"] for item in result["service_costs"])
    assert total_pct == pytest.approx(100.0, abs=0.05)


def test_cost_analysis_under_budget():
    billing = _load_billing_fixture()
    result = calculate_cost_analysis(billing, monthly_budget_inr=100000.0)

    assert result["total_monthly_cost_inr"] == 85000.0
    assert result["budget_variance_inr"] == -15000.0
    assert result["is_over_budget"] is False


def test_cost_analysis_rejects_non_positive_budget():
    billing = _load_billing_fixture()
    with pytest.raises(ValueError):
        calculate_cost_analysis(billing, monthly_budget_inr=0)
