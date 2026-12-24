# AI-Powered Cloud Cost Optimizer

A console-based AI-powered cloud cost analysis and optimization application built with Python 3.11+, Pydantic v2, LangGraph, and the Hugging Face Inference API.

## Project Overview

Cloud Cost Optimizer accepts a natural-language description of a software project, extracts a structured project profile, asks targeted follow-up questions for missing mandatory details (monthly budget in INR and technology stack), generates realistic synthetic cloud billing records, performs deterministic cost and savings calculations in Python, and produces actionable optimization recommendations and reports.

## Architecture

```text
START
  -> Extract Project Profile (LLM + Pydantic validation)
  -> Check Profile Completeness
       |-- Missing budget or tech stack -> Ask Follow-up Question (LangGraph interrupt) -> Resume Extraction
       +-- Complete
            -> Generate Synthetic Billing (LLM + 12-20 records validated by Pydantic)
            -> Analyze Costs (Deterministic Python calculations)
            -> Generate Recommendations (LLM + 6-10 drafts validated by Pydantic)
            -> Calculate Savings (Deterministic Python calculations)
            -> Generate Report (Validated CostOptimizationReport)
            -> END
```

### Key Design Principles

- **Python performs all financial calculations**: Totals, service shares, budget variance, per-recommendation savings, and savings summaries are computed deterministically in Python (`services/cost_calculator.py`, `services/savings.py`, `services/recommendation_processor.py`).
- **LLM handles natural-language tasks**: Profile extraction, follow-up question formulation, synthetic billing generation, and optimization recommendation drafting (`llm/client.py`, `prompts/*.txt`).
- **Pydantic validates every LLM output**: All structured LLM responses are validated against `schemas/*.py` with automatic error-feedback retries.
- **Cloud-provider agnostic**: Recommendations and billing records apply across cloud providers without requiring real cloud credentials.

## Technologies Used

- Python 3.11+
- Pydantic v2 & `pydantic-settings`
- LangGraph (stateful workflow, conditional edges, interrupts, and `MemorySaver` checkpointing)
- Hugging Face `huggingface_hub` (`InferenceClient`)
- `pytest` & `pytest-mock`

## Installation Instructions

From the `Cost_Optimizer` directory in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Or install from `requirements.txt`:

```powershell
pip install -r requirements.txt
pip install -e .
```

## Environment Configuration

Copy `.env.example` to `.env` and add your Hugging Face token:

```powershell
Copy-Item .env.example .env
```

Edit `.env`:

```env
HF_TOKEN=hf_your_token_here
MODEL_ID=Qwen/Qwen2.5-7B-Instruct
```

Never commit `.env` to Git (it is excluded in `.gitignore`).

## How to Run the Application

```powershell
python -m cost_optimizer
```

Or using the installed console script:

```powershell
cost-optimizer
```

## Menu Functionality

1. **Enter a new project description**: Enter a custom description or pick an example from `examples/`, save `project_description.txt`, extract `ProjectProfile`, answer any follow-up questions for missing budget/tech stack, and save `project_profile.json`.
2. **Run Complete Cost Analysis**: Generate 12–20 synthetic billing records (`outputs/mock_billing.json`), calculate deterministic cost metrics, generate 6–10 optimization recommendations, compute monetary savings, and save `outputs/cost_optimization_report.json` (reusing valid existing artifacts when the profile has not changed).
3. **View Recommendations**: Display saved recommendations with service, type, effort, risk, current cost, estimated savings percentage, monetary savings in INR, and implementation steps.
4. **Export Report**: Export the final report to `outputs/cost_optimization_report.json` and/or `outputs/cost_optimization_report.html`.
5. **Exit**: Exit the application cleanly.

## Example Workflow

1. Choose **Option 1** and select `food_delivery_app.txt` (or enter your own description).
2. If budget or technology stack is missing, answer the follow-up prompt.
3. Choose **Option 2** to generate synthetic billing, analyze costs, generate recommendations, and compute savings. The billing data and JSON report are saved to `outputs/`.
4. Choose **Option 3** to inspect recommendations in the console.
5. Choose **Option 4** to export JSON and HTML reports to `outputs/`.

## Output Artifacts

- `project_description.txt` — Raw project description
- `project_profile.json` — Validated `ProjectProfile` JSON
- `outputs/mock_billing.json` — Validated synthetic `BillingData` JSON (12–20 records)
- `outputs/cost_optimization_report.json` — Complete `CostOptimizationReport` JSON, written automatically after analysis
- `outputs/cost_optimization_report.html` — Standalone HTML dashboard report

## Sample Artifacts

The `examples/` folder contains the outputs of one complete run, for the QuickBite food delivery platform:

- `examples/project_description.txt`: input description
- `examples/project_profile.json`: extracted project profile
- `examples/mock_billing.json`: generated synthetic billing (13 records)
- `examples/cost_optimization_report.json`: final cost analysis and recommendations

The other `.txt` files in `examples/` (`food_delivery_app.txt`, `ecommerce_platform.txt`, `iot_platform.txt`, `saas_platform.txt`) are ready-made inputs you can pick from menu option 1.

## Tools Used

- **Claude Code (Anthropic)**: AI coding assistant, used to review the project against the assignment requirements and help with documentation and fixes.
- **LLM used by the application at runtime** (profile extraction, billing generation, recommendations): Hugging Face Inference API with `Qwen/Qwen2.5-7B-Instruct` by default, or any OpenAI-compatible endpoint set through `LLM_BASE_URL`. The sample artifacts were generated with Google Gemini (`gemini-3.5-flash-lite`) through its OpenAI-compatible endpoint.
- **LangGraph, Pydantic v2, pytest**: workflow orchestration, schema validation and testing.

I reviewed and understand all of the submitted code.

## Testing Instructions

Run all unit and integration tests (all LLM calls are mocked; no API token required):

```powershell
pytest
```

## GitHub Setup Instructions

```powershell
git init
git add .
git commit -m "Complete AI-powered Cloud Cost Optimizer"
git branch -M main
git remote add origin <your-repository-url>
git push -u origin main
```
