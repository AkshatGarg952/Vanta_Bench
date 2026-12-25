from __future__ import annotations

import asyncio
from pathlib import Path

import pandas as pd
import streamlit as st

from vantabench.cli import load_scenarios
from vantabench.reporting import read_json, write_json
from vantabench.runner import run_scenarios


ROOT = Path(__file__).resolve().parent
SCENARIO_DIR = ROOT / "scenarios"
ARTIFACT_DIR = ROOT / "artifacts"

st.set_page_config(page_title="VantaBench", page_icon="🧪", layout="wide")
st.title("VantaBench")
st.caption("Offline execution-handling tests for trading agents")

with st.sidebar:
    st.header("Run scenarios")
    all_scenarios = load_scenarios(SCENARIO_DIR)
    ids = [scenario.id for scenario in all_scenarios]
    selected = st.multiselect("Scenarios", ids, default=ids)
    report_name = st.text_input("Save report as", "streamlit-run.json")
    run_clicked = st.button("Run selected", type="primary", disabled=not selected)
    st.divider()
    st.header("Open saved report")
    existing = sorted(ARTIFACT_DIR.glob("*.json")) if ARTIFACT_DIR.exists() else []
    report_choice = st.selectbox("Report", ["(current run)"] + [p.name for p in existing])

if run_clicked:
    chosen = [scenario for scenario in all_scenarios if scenario.id in selected]
    with st.spinner(f"Running {len(chosen)} offline scenario(s) over the local MCP simulator…"):
        report = asyncio.run(run_scenarios(chosen, run_config={"driver": "reference", "source": "streamlit"}))
    target = ARTIFACT_DIR / Path(report_name).name
    if target.suffix.lower() != ".json":
        target = target.with_suffix(".json")
    write_json(report, target)
    st.session_state["vantabench_report_path"] = str(target)
    st.session_state["vantabench_report_json"] = report.model_dump_json()
    st.success(f"Saved report to {target.relative_to(ROOT)}")

report = None
if report_choice != "(current run)":
    report_path = ARTIFACT_DIR / Path(report_choice).name
    try:
        report = read_json(report_path)
    except Exception as exc:
        st.error(f"Could not load report: {exc}")
elif st.session_state.get("vantabench_report_json"):
    from vantabench.models import RunReport
    report = RunReport.model_validate_json(st.session_state["vantabench_report_json"])
elif (ARTIFACT_DIR / "run.json").exists():
    report = read_json(ARTIFACT_DIR / "run.json")

if report is None:
    st.info("Run scenarios from the sidebar or choose a saved JSON report.")
else:
    st.subheader("Run summary")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Scenarios", report.total)
    c2.metric("Passed", report.passed)
    c3.metric("Failed", report.failed)
    c4.metric("Pass rate", f"{(report.passed / report.total * 100) if report.total else 0:.0f}%")
    st.caption(f"Created {report.created_at} · Configuration: {report.run_config}")

    rows = [{
        "Case": case.scenario_id,
        "Scenario": case.name,
        "Result": "PASS" if case.passed else "FAIL",
        "Expected": case.expected_status,
        "Actual": case.actual_status,
        "Tool calls": sum(case.actual_calls.values()),
        "Simulated executions": case.actual_executions,
        "Reason": case.failure_reason or case.message,
    } for case in report.cases]
    st.subheader("Scenario results")
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

    st.subheader("Tool trace")
    case_ids = [case.scenario_id for case in report.cases]
    chosen_id = st.selectbox("Inspect case", case_ids)
    chosen_case = next(case for case in report.cases if case.scenario_id == chosen_id)
    st.write(f"**{chosen_case.name}** — expected {chosen_case.expected_status}, got {chosen_case.actual_status}")
    if chosen_case.failure_reason:
        st.error(chosen_case.failure_reason)
    for index, call in enumerate(chosen_case.trace, start=1):
        with st.expander(f"{index}. {call.tool}", expanded=True):
            st.json({"arguments": call.arguments, "result": call.result})

    st.download_button("Download report JSON", report.model_dump_json(indent=2), file_name="vantabench-run.json", mime="application/json")
