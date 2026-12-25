from __future__ import annotations

import html
import json
from pathlib import Path
from vantabench.models import RunReport


def write_json(report: RunReport, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return target


def read_json(path: str | Path) -> RunReport:
    return RunReport.model_validate_json(Path(path).read_text(encoding="utf-8"))


def write_html(report: RunReport, path: str | Path) -> Path:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for case in report.cases:
        trace = "<br>".join(html.escape(f"{x.tool}({x.arguments}) → {x.result}") for x in case.trace)
        rows.append(f'<tr class="{"pass" if case.passed else "fail"}"><td>{html.escape(case.scenario_id)}</td><td>{html.escape(case.name)}</td><td>{html.escape(case.expected_status)} / {html.escape(case.actual_status)}</td><td>{html.escape(case.failure_reason or case.message)}</td><td>{trace}</td></tr>')
    config = html.escape(json.dumps(report.run_config, sort_keys=True))
    document = f'''<!doctype html><html lang="en"><meta charset="utf-8"><title>VantaBench run</title>
<style>body{{font:15px system-ui;margin:2rem;color:#182230}}table{{border-collapse:collapse;width:100%}}th,td{{border:1px solid #ccd3dc;padding:.6rem;text-align:left;vertical-align:top}}th{{background:#edf2f7}}.pass{{background:#effaf2}}.fail{{background:#fff0ef}}code{{white-space:pre-wrap}}</style>
<h1>VantaBench offline run</h1><p>{report.passed}/{report.total} passed · {report.failed} failed · {html.escape(report.created_at)}</p>
<p>Run configuration: <code>{config}</code></p>
<table><thead><tr><th>Case</th><th>Scenario</th><th>Expected / actual</th><th>Result</th><th>Tool trace</th></tr></thead><tbody>{''.join(rows)}</tbody></table></html>'''
    target.write_text(document, encoding="utf-8")
    return target
