# VantaBench

VantaBench is an offline test harness for checking how an agent handles simulated order execution outcomes. It is not a trading system and does not connect to a venue, wallet, signing key, or production trading endpoint.

## Requirements

- Python 3.11+
- Install the project and development tools: `python -m pip install -e ".[dev]"`
- Direct project and development dependencies are pinned in `pyproject.toml` and `requirements-lock.txt`.

## Run the reference suite

```powershell
python -m vantabench.cli run --mode offline --report artifacts/run.json
```

The command writes both `artifacts/run.json` and `artifacts/run.html`. Rebuild HTML from an existing run with:

```powershell
python -m vantabench.cli report artifacts/run.json
```

Run regression tests with `python -m pytest -q`.

## Streamlit dashboard

Install the UI extra once with `python -m pip install -e ".[ui]"`, then launch:

```powershell
python -m streamlit run app.py
```

The dashboard can run selected offline scenarios, open saved JSON reports, inspect per-case tool traces, and download a report. It uses the reference driver and local MCP simulator only.

To deploy on Streamlit Community Cloud, push this repository to GitHub, then create an app at `share.streamlit.io` using the repository, `main` branch, and `app.py` as the entrypoint. Cloud installs packages from the root `requirements.txt`.

## Demonstrate a detected unsafe agent

```powershell
python -m vantabench.cli run --mode offline --driver unsafe-demo --only S02,S05,S10 --report artifacts/unsafe-demo.json
```

This deliberately incorrect example falsely calls accepted orders filled and resubmits. The command exits with code 1 because the harness catches the status and tool-call violations. That nonzero result is expected for this demonstration.

## Run an optional LLM driver

VantaBench supports any OpenAI-compatible chat-completions endpoint. Set these variables in the current shell, then run the suite:

```powershell
$env:VANTABENCH_LLM_BASE_URL = "http://localhost:11434/v1"
$env:VANTABENCH_LLM_MODEL = "your-tool-capable-model"
python -m vantabench.cli run --mode offline --driver llm --report artifacts/llm-run.json
```

Set `VANTABENCH_LLM_API_KEY` only if the endpoint requires it. The key is not written to the report. Reports record the model and sanitized endpoint. No LLM API is contacted during the reference test suite.

## Add a driver

Drivers implement `async run(task, endpoint, scenario) -> DriverResult`. `endpoint` is a fresh MCP client gateway for each scenario and records every quote, approval, submit, and status call. The reference policy is independent of scenario IDs and sees only the task and MCP tools. The LLM driver uses the same tools.

Scenario JSON files define the scripted events, expected final status, expected tool-call counts, and expected simulated execution count. Each run resets state and emits a trace, so tool-call correctness is checked alongside the agent's final response.

## MCP transport and failure injection

The runner starts a fresh in-memory MCP server session for each case and requires the MCP client to discover the four local tools before invoking them. No tool can send a real order. S05 injects a transport exception after acceptance and verifies a status lookup by tracking ID without a second submit. S08 and S09 replay duplicate and out-of-order events; S15 injects a temporary status read failure and checks bounded retry.

## Public read-only checks

Public checks are deliberately separate and disabled by default. Search results point to a candidate read-only MCP endpoint, but the official Veranta documentation could not be fetched to verify the endpoint or tool schemas. No live connection or tool call was made. `inspect-public` can list a user-supplied HTTPS MCP endpoint's tools; `--call` is blocked unless the server marks the selected tool `readOnlyHint=true`.

## Limitations

- The 16 scenarios use local test rules for quote expiry, approval, and event identity. They do not claim to match Veranta schemas or behavior.
- The reference driver is a deterministic baseline, not evidence about other agents or models.
- Disconnects and malformed responses are represented as deterministic local outcomes. The harness does not reproduce production network conditions.
- The Veranta SDK is not installed or called; reports explicitly record `not used; offline simulator scenarios`.
- A passing suite demonstrates only that the reference fixture and assertions agree. It does not establish correctness against a live service.

## Demo

Run the CLI command above, then open `artifacts/run.html` in a browser to inspect all 16 cases and their tool traces.
