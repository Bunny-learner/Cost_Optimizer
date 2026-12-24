"""Interactive CLI menu and workflow handlers for Cloud Cost Optimizer."""

from pathlib import Path
from typing import Any

from langgraph.checkpoint.memory import MemorySaver
from langgraph.types import Command
from pydantic import ValidationError

from cost_optimizer.config.settings import settings
from cost_optimizer.graph.builder import build_analysis_graph, build_profile_graph
from cost_optimizer.llm.client import LLMError
from cost_optimizer.reporting.html import generate_html_report
from cost_optimizer.schemas.profile import ProjectProfile
from cost_optimizer.schemas.report import CostOptimizationReport
from cost_optimizer.storage.files import (
    list_example_projects,
    load_project_profile,
    load_report,
    save_billing_data,
    save_json,
    save_project_description,
    save_project_profile,
    save_report,
)

PROFILE_THREAD_ID = "cost-optimizer-cli-profile"
ANALYSIS_THREAD_ID = "cost-optimizer-cli-analysis"


def display_menu():
    """Display the main application menu."""

    print("\n" + "=" * 55)
    print("          AI-POWERED CLOUD COST OPTIMIZER")
    print("=" * 55)

    print("\n1. Enter a new project description")
    print("2. Run Complete Cost Analysis")
    print("3. View Recommendations")
    print("4. Export Report")
    print("5. Exit")

    print("=" * 55)


def get_user_choice() -> str:
    """Read the user's menu selection."""

    return input("Enter your choice (1-5): ").strip()


def _prompt_project_description() -> str | None:
    """Let the user choose an example project or enter a custom description."""

    examples = list_example_projects()
    if examples:
        print("\nChoose an input method:")
        print("0. Enter a custom project description")
        for idx, path in enumerate(examples, start=1):
            label = path.stem.replace("_", " ").title()
            print(f"{idx}. Use example: {label} ({path.name})")

        selection = input(f"Select option (0-{len(examples)}): ").strip()
        if selection.isdigit():
            choice_num = int(selection)
            if 1 <= choice_num <= len(examples):
                chosen = examples[choice_num - 1]
                text = chosen.read_text(encoding="utf-8").strip()
                print(f"\nLoaded example '{chosen.name}':\n{text}")
                return text
            if choice_num != 0:
                print("Invalid selection.")
                return None
        elif selection:
            print("Invalid selection.")
            return None

    print("\nEnter your project description (press Enter twice to finish):")
    lines: list[str] = []
    while True:
        line = input()
        if not line.strip():
            if lines:
                break
            print("Description cannot be empty. Please enter your project details:")
            continue
        lines.append(line)
    return "\n".join(lines).strip()


def _display_profile(profile: dict[str, Any]) -> None:
    """Print extracted project profile in a readable format."""

    print("\n--- Extracted Project Profile ---")
    print(f"Project Name : {profile.get('project_name', 'N/A')}")
    print(f"Description  : {profile.get('project_description', 'N/A')}")
    budget = profile.get("budget_inr_per_month")
    budget_str = f"INR {budget:,.2f}/month" if budget is not None else "Not specified"
    print(f"Budget       : {budget_str}")
    tech = ", ".join(profile.get("tech_stack") or []) or "Not specified"
    print(f"Tech Stack   : {tech}")
    nfrs = ", ".join(profile.get("non_functional_requirements") or []) or "None"
    print(f"Requirements : {nfrs}")


def _display_analysis_summary(report: dict[str, Any]) -> None:
    """Print cost analysis and savings summary."""

    analysis = report["cost_analysis"]
    summary = report["savings_summary"]

    print("\n--- Cost Analysis Summary ---")
    print(f"Monthly Budget       : INR {analysis['monthly_budget_inr']:,.2f}")
    print(f"Actual Monthly Cost  : INR {analysis['total_monthly_cost_inr']:,.2f}")
    variance = analysis["budget_variance_inr"]
    status = "OVER BUDGET" if analysis["is_over_budget"] else "WITHIN BUDGET"
    print(f"Budget Variance      : INR {variance:+,.2f} ({status})")

    if analysis.get("high_cost_services"):
        print(f"High-Cost Services   : {', '.join(analysis['high_cost_services'])}")

    print("\nService Breakdown:")
    for sc in analysis["service_costs"]:
        print(
            f"  - {sc['service']:<22} INR {sc['total_cost_inr']:>10,.2f} "
            f"({sc['percentage_of_total']:>5.2f}%)"
        )

    print("\n--- Savings Summary ---")
    print(f"Total Potential Savings : INR {summary['total_potential_savings_inr']:,.2f}")
    print(f"Savings Percentage      : {summary['savings_percentage']:.2f}%")
    print(
        "Est. Cost After Savings : "
        f"INR {summary['estimated_monthly_cost_after_savings_inr']:,.2f}"
    )


def handle_new_project_description() -> None:
    """Option 1: Capture project description, extract profile, and handle follow-ups."""

    description = _prompt_project_description()
    if not description:
        return

    save_project_description(description)
    print(f"\nSaved project description to {settings.project_description_file}")

    graph = build_profile_graph(MemorySaver())
    config = {"configurable": {"thread_id": PROFILE_THREAD_ID}}

    try:
        result = graph.invoke(
            {
                "project_description": description,
                "conversation_context": "",
                "follow_up_count": 0,
            },
            config=config,
        )

        while "__interrupt__" in result and result["__interrupt__"]:
            interrupt_payload = result["__interrupt__"][0].value
            question = interrupt_payload.get(
                "question",
                "Please provide the missing project details:",
            )
            print(f"\nFollow-up Question: {question}")
            answer = input("Your answer: ").strip()
            while not answer:
                print("Please enter a non-empty answer.")
                answer = input("Your answer: ").strip()

            result = graph.invoke(Command(resume=answer), config=config)

    except (LLMError, ValueError, RuntimeError) as exc:
        print(f"\nError during profile extraction: {exc}")
        return

    status = result.get("status")
    profile = result.get("project_profile")

    if status != "profile_complete" or not profile:
        error_msg = result.get("validation_error") or (
            "Could not collect all mandatory information (budget and tech stack)."
        )
        print(f"\nProfile extraction incomplete: {error_msg}")
        return

    save_project_profile(profile)
    _display_profile(profile)
    print(f"\nSaved project profile to {settings.project_profile_file}")


def handle_run_cost_analysis() -> None:
    """Option 2: Run billing, cost analysis, recommendations, and savings."""

    profile_data = load_project_profile()
    if not profile_data:
        print(
            "\nNo valid project profile found. "
            "Please select Option 1 first to enter a project description."
        )
        return

    try:
        profile = ProjectProfile.model_validate(profile_data)
    except ValidationError as exc:
        print(f"\nSaved project profile is invalid: {exc}")
        print("Please select Option 1 to regenerate the project profile.")
        return

    if profile.budget_inr_per_month is None or profile.budget_inr_per_month <= 0 or not profile.tech_stack:
        print(
            "\nProject profile is missing mandatory budget or tech stack. "
            "Please run Option 1 again."
        )
        return

    existing_report = load_report()
    if existing_report:
        try:
            validated_report = CostOptimizationReport.model_validate(existing_report)
            if validated_report.project_profile.model_dump() == profile.model_dump():
                print("\nExisting valid cost analysis found for this project. Reusing saved artifacts.")
                _display_analysis_summary(existing_report)
                return
        except ValidationError:
            pass

    print("\nRunning cost analysis workflow (generating billing, analyzing costs, generating recommendations)...")
    graph = build_analysis_graph(MemorySaver())
    config = {"configurable": {"thread_id": ANALYSIS_THREAD_ID}}

    try:
        result = graph.invoke(
            {"project_profile": profile.model_dump()},
            config=config,
        )
    except (LLMError, ValueError, RuntimeError) as exc:
        print(f"\nCost analysis failed: {exc}")
        return

    billing_data = result.get("billing_data")
    report = result.get("report")

    if not billing_data or not report:
        print("\nCost analysis did not produce complete artifacts.")
        return

    save_billing_data(billing_data)
    save_report(report)

    _display_analysis_summary(report)
    print(f"\nSaved billing data to {settings.billing_file}")
    print(f"Saved optimization report to {settings.report_file}")


def handle_view_recommendations() -> None:
    """Option 3: Display saved optimization recommendations."""

    report_data = load_report()
    if not report_data:
        print(
            "\nNo saved cost optimization report found. "
            "Please run Option 2 (Run Complete Cost Analysis) first."
        )
        return

    try:
        report = CostOptimizationReport.model_validate(report_data)
    except ValidationError as exc:
        print(f"\nSaved report is malformed: {exc}")
        return

    print(f"\n=== Optimization Recommendations for {report.project_profile.project_name} ===")
    for idx, rec in enumerate(report.recommendations, start=1):
        print(f"\n{idx}. {rec.title}")
        print(f"   Service           : {rec.service}")
        if rec.resource_id:
            print(f"   Resource          : {rec.resource_id}")
        print(f"   Type              : {rec.recommendation_type}")
        print(f"   Effort / Risk     : {rec.effort.upper()} effort | {rec.risk.upper()} risk")
        print(f"   Current Cost      : INR {rec.current_cost_inr:,.2f}/month")
        print(
            f"   Estimated Savings : INR {rec.potential_savings_inr:,.2f}/month "
            f"({rec.estimated_savings_percentage:.1f}%)"
        )
        if rec.applicable_providers:
            print(f"   Providers         : {', '.join(rec.applicable_providers)}")
        print(f"   Description       : {rec.description}")
        print("   Steps:")
        for step_num, step in enumerate(rec.implementation_steps, start=1):
            print(f"     {step_num}. {step}")

    summary = report.savings_summary
    print("\n" + "-" * 55)
    print(
        f"Total Potential Savings: INR {summary.total_potential_savings_inr:,.2f} "
        f"({summary.savings_percentage:.2f}%)"
    )
    print(
        f"Estimated Monthly Cost After Optimization: "
        f"INR {summary.estimated_monthly_cost_after_savings_inr:,.2f}"
    )


def handle_export_report() -> None:
    """Option 4: Export final report as JSON and/or HTML."""

    report_data = load_report()
    if not report_data:
        print(
            "\nNo saved cost optimization report found. "
            "Please run Option 2 (Run Complete Cost Analysis) first."
        )
        return

    try:
        CostOptimizationReport.model_validate(report_data)
    except ValidationError as exc:
        print(f"\nSaved report is malformed: {exc}")
        return

    print("\nExport format:")
    print("1. JSON")
    print("2. HTML")
    print("3. Both JSON and HTML")
    fmt_choice = input("Choose format (1-3, default 3): ").strip() or "3"

    if fmt_choice not in {"1", "2", "3"}:
        print("Invalid export format selection.")
        return

    output_dir: Path = settings.output_dir
    output_dir.mkdir(parents=True, exist_ok=True)

    if fmt_choice in {"1", "3"}:
        json_path = output_dir / "cost_optimization_report.json"
        save_json(json_path, report_data)
        print(f"Exported JSON report to {json_path}")

    if fmt_choice in {"2", "3"}:
        html_path = output_dir / "cost_optimization_report.html"
        generate_html_report(report_data, html_path)
        print(f"Exported HTML report to {html_path}")
