"""Application entry point for Cloud Cost Optimizer."""

from cost_optimizer.cli.menu import (
    display_menu,
    get_user_choice,
    handle_export_report,
    handle_new_project_description,
    handle_run_cost_analysis,
    handle_view_recommendations,
)


def main() -> None:
    """Run the interactive Cloud Cost Optimizer CLI loop."""

    while True:
        display_menu()
        choice = get_user_choice()

        if choice == "1":
            handle_new_project_description()

        elif choice == "2":
            handle_run_cost_analysis()

        elif choice == "3":
            handle_view_recommendations()

        elif choice == "4":
            handle_export_report()

        elif choice == "5":
            print("\nThank you for using Cloud Cost Optimizer!")
            break

        else:
            print("\nInvalid choice. Please enter a number between 1 and 5.")


if __name__ == "__main__":
    main()
