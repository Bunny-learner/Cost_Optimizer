"""HTML report generator for cloud cost optimization reports."""

from html import escape
from pathlib import Path
from typing import Any

from cost_optimizer.schemas.report import CostOptimizationReport


def generate_html_report(
    report: CostOptimizationReport | dict[str, Any],
    output_path: Path,
) -> Path:
    """
    Generate a standalone, readable HTML cost optimization report.

    Includes project overview, budget vs expenditure, service-wise breakdown,
    optimization recommendations, potential savings, and post-optimization cost.
    """

    validated = (
        report
        if isinstance(report, CostOptimizationReport)
        else CostOptimizationReport.model_validate(report)
    )

    profile = validated.project_profile
    analysis = validated.cost_analysis
    summary = validated.savings_summary

    budget_status = "Over Budget" if analysis.is_over_budget else "Within Budget"
    status_class = "badge-danger" if analysis.is_over_budget else "badge-success"
    variance_sign = "+" if analysis.budget_variance_inr > 0 else ""

    tech_badges = "".join(
        f'<span class="tag">{escape(tech)}</span>'
        for tech in profile.tech_stack
    ) or '<span class="muted">None specified</span>'

    nfr_items = "".join(
        f"<li>{escape(req)}</li>"
        for req in profile.non_functional_requirements
    ) or '<li class="muted">None specified</li>'

    service_rows = ""
    for sc in analysis.service_costs:
        is_high = sc.service in analysis.high_cost_services
        high_tag = ' <span class="badge badge-warn">High Cost</span>' if is_high else ""
        service_rows += (
            "<tr>"
            f"<td>{escape(sc.service)}{high_tag}</td>"
            f"<td class='num'>INR {sc.total_cost_inr:,.2f}</td>"
            f"<td class='num'>{sc.percentage_of_total:.2f}%</td>"
            "</tr>"
        )

    rec_cards = ""
    for idx, rec in enumerate(validated.recommendations, start=1):
        steps_html = "".join(
            f"<li>{escape(step)}</li>" for step in rec.implementation_steps
        )
        providers = ", ".join(rec.applicable_providers) or "Cloud-agnostic"
        resource_html = (
            f"<span><strong>Resource:</strong> {escape(rec.resource_id)}</span>"
            if rec.resource_id
            else ""
        )
        rec_cards += f"""
        <div class="card rec-card">
            <div class="rec-header">
                <h3>{idx}. {escape(rec.title)}</h3>
                <span class="savings-pill">Save INR {rec.potential_savings_inr:,.2f} ({rec.estimated_savings_percentage:.1f}%)</span>
            </div>
            <div class="rec-meta">
                <span><strong>Service:</strong> {escape(rec.service)}</span>
                {resource_html}
                <span><strong>Type:</strong> {escape(rec.recommendation_type)}</span>
                <span><strong>Effort:</strong> {escape(rec.effort)}</span>
                <span><strong>Risk:</strong> {escape(rec.risk)}</span>
                <span><strong>Current Cost:</strong> INR {rec.current_cost_inr:,.2f}</span>
                <span><strong>Providers:</strong> {escape(providers)}</span>
            </div>
            <p>{escape(rec.description)}</p>
            <strong>Implementation Steps:</strong>
            <ol>{steps_html}</ol>
        </div>
        """

    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Cloud Cost Optimization Report - {escape(profile.project_name)}</title>
    <style>
        body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; padding: 2rem; background: #f5f7fb; color: #1f2937; line-height: 1.5; }}
        .container {{ max-width: 1000px; margin: 0 auto; }}
        h1, h2, h3 {{ color: #111827; margin-top: 0; }}
        .card {{ background: #ffffff; border-radius: 10px; padding: 1.5rem; margin-bottom: 1.5rem; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
        .grid {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(200px, 1fr)); gap: 1rem; margin-bottom: 1.5rem; }}
        .metric {{ background: #ffffff; border-radius: 10px; padding: 1.25rem; box-shadow: 0 1px 3px rgba(0,0,0,0.08); }}
        .metric-label {{ font-size: 0.85rem; color: #6b7280; text-transform: uppercase; letter-spacing: 0.04em; }}
        .metric-value {{ font-size: 1.5rem; font-weight: 700; margin-top: 0.35rem; }}
        .badge {{ display: inline-block; padding: 0.2rem 0.6rem; border-radius: 999px; font-size: 0.78rem; font-weight: 600; }}
        .badge-success {{ background: #dcfce7; color: #166534; }}
        .badge-danger {{ background: #fee2e2; color: #991b1b; }}
        .badge-warn {{ background: #fef3c7; color: #92400e; }}
        .tag {{ display: inline-block; background: #e0e7ff; color: #3730a3; padding: 0.2rem 0.6rem; border-radius: 6px; font-size: 0.85rem; margin: 0.15rem 0.25rem 0.15rem 0; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 0.75rem; }}
        th, td {{ padding: 0.75rem; border-bottom: 1px solid #e5e7eb; text-align: left; }}
        th {{ background: #f9fafb; font-weight: 600; }}
        .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
        .rec-header {{ display: flex; justify-content: space-between; align-items: center; gap: 1rem; flex-wrap: wrap; }}
        .savings-pill {{ background: #dcfce7; color: #166534; padding: 0.35rem 0.75rem; border-radius: 999px; font-weight: 600; font-size: 0.9rem; }}
        .rec-meta {{ display: flex; flex-wrap: wrap; gap: 1rem; font-size: 0.9rem; color: #4b5563; margin: 0.75rem 0; }}
        .muted {{ color: #6b7280; }}
    </style>
</head>
<body>
    <div class="container">
        <h1>Cloud Cost Optimization Report</h1>
        <div class="card">
            <h2>Project Overview: {escape(profile.project_name)}</h2>
            <p>{escape(profile.project_description)}</p>
            <p><strong>Technology Stack:</strong> {tech_badges}</p>
            <strong>Non-Functional Requirements:</strong>
            <ul>{nfr_items}</ul>
        </div>

        <div class="grid">
            <div class="metric">
                <div class="metric-label">Monthly Budget</div>
                <div class="metric-value">INR {analysis.monthly_budget_inr:,.2f}</div>
            </div>
            <div class="metric">
                <div class="metric-label">Current Expenditure</div>
                <div class="metric-value">INR {analysis.total_monthly_cost_inr:,.2f}</div>
                <div style="margin-top:0.4rem;"><span class="badge {status_class}">{budget_status} ({variance_sign}INR {analysis.budget_variance_inr:,.2f})</span></div>
            </div>
            <div class="metric">
                <div class="metric-label">Potential Savings</div>
                <div class="metric-value" style="color:#166534;">INR {summary.total_potential_savings_inr:,.2f}</div>
                <div class="muted">{summary.savings_percentage:.2f}% reduction</div>
            </div>
            <div class="metric">
                <div class="metric-label">Est. Cost After Optimization</div>
                <div class="metric-value">INR {summary.estimated_monthly_cost_after_savings_inr:,.2f}</div>
            </div>
        </div>

        <div class="card">
            <h2>Service-Wise Cost Breakdown</h2>
            <table>
                <thead>
                    <tr>
                        <th>Service</th>
                        <th class="num">Monthly Cost</th>
                        <th class="num">% of Total</th>
                    </tr>
                </thead>
                <tbody>
                    {service_rows}
                </tbody>
            </table>
        </div>

        <h2>Optimization Recommendations ({len(validated.recommendations)})</h2>
        {rec_cards}
    </div>
</body>
</html>
"""

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(html_content, encoding="utf-8")
    return output_path
