"""Unit tests for JSON/text storage and HTML report generation."""

from pathlib import Path

from cost_optimizer.config.settings import PROJECT_ROOT, Settings
from cost_optimizer.reporting.html import generate_html_report
from cost_optimizer.storage.files import (
    load_json,
    load_project_description,
    load_project_profile,
    load_report,
    save_project_description,
    save_project_profile,
    save_report,
)


def test_generated_artifact_defaults_use_outputs_directory(monkeypatch):
    for variable in ("OUTPUT_DIR", "BILLING_FILE", "REPORT_FILE"):
        monkeypatch.delenv(variable, raising=False)

    configured = Settings(_env_file=None)

    assert configured.output_dir == PROJECT_ROOT / "outputs"
    assert configured.billing_file == configured.output_dir / "mock_billing.json"
    assert configured.report_file == configured.output_dir / "cost_optimization_report.json"


def test_storage_save_and_load_roundtrip(tmp_path: Path):
    desc_path = tmp_path / "project_description.txt"
    save_project_description("Test cloud app", path=desc_path)
    assert load_project_description(path=desc_path) == "Test cloud app"

    profile_path = tmp_path / "project_profile.json"
    profile = {"project_name": "TestApp", "budget_inr_per_month": 50000}
    save_project_profile(profile, path=profile_path)
    assert load_project_profile(path=profile_path) == profile


def test_storage_handles_missing_and_malformed_json(tmp_path: Path):
    missing = tmp_path / "does_not_exist.json"
    assert load_json(missing) is None
    assert load_report(path=missing) is None

    malformed = tmp_path / "bad.json"
    malformed.write_text("{not valid json", encoding="utf-8")
    assert load_json(malformed) is None
    assert load_project_profile(path=malformed) is None


def test_html_report_generation(tmp_path: Path):
    report = {
        "project_profile": {
            "project_name": "QuickBite",
            "project_description": "Food delivery app",
            "budget_inr_per_month": 75000.0,
            "tech_stack": ["FastAPI", "PostgreSQL"],
            "non_functional_requirements": ["99.9% uptime"],
        },
        "cost_analysis": {
            "total_monthly_cost_inr": 85000.0,
            "monthly_budget_inr": 75000.0,
            "budget_variance_inr": 10000.0,
            "is_over_budget": True,
            "service_costs": [
                {"service": "Compute", "total_cost_inr": 50000.0, "percentage_of_total": 58.82},
                {"service": "Database", "total_cost_inr": 35000.0, "percentage_of_total": 41.18},
            ],
            "high_cost_services": ["Compute", "Database"],
        },
        "recommendations": [
            {
                "title": "Right-size compute",
                "service": "Compute",
                "recommendation_type": "rightsizing",
                "description": "Downsize instances",
                "implementation_steps": ["Check CPU", "Resize"],
                "estimated_savings_percentage": 20.0,
                "effort": "medium",
                "risk": "low",
                "applicable_providers": ["AWS"],
                "current_cost_inr": 50000.0,
                "potential_savings_inr": 10000.0,
            }
        ],
        "savings_summary": {
            "total_potential_savings_inr": 10000.0,
            "savings_percentage": 11.76,
            "estimated_monthly_cost_after_savings_inr": 75000.0,
        },
    }

    report_json_path = tmp_path / "report.json"
    save_report(report, path=report_json_path)
    assert load_report(path=report_json_path) == report

    html_path = tmp_path / "report.html"
    generate_html_report(report, html_path)
    html_text = html_path.read_text(encoding="utf-8")
    assert "QuickBite" in html_text
    assert "Right-size compute" in html_text
    assert "INR 10,000.00" in html_text
