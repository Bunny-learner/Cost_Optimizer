"""Interactive CLI package."""

from cost_optimizer.cli.menu import (
    display_menu,
    get_user_choice,
    handle_export_report,
    handle_new_project_description,
    handle_run_cost_analysis,
    handle_view_recommendations,
)

__all__ = [
    "display_menu",
    "get_user_choice",
    "handle_new_project_description",
    "handle_run_cost_analysis",
    "handle_view_recommendations",
    "handle_export_report",
]
