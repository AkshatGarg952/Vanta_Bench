from __future__ import annotations

import argparse
import asyncio
import json
import logging
import os
from pathlib import Path
from vantabench.models import Scenario
from vantabench.reporting import read_json, write_html, write_json
from vantabench.runner import run_scenarios


def load_scenarios(directory: Path) -> list[Scenario]:
    return [Scenario.model_validate_json(p.read_text(encoding="utf-8")) for p in sorted(directory.glob("*.json"))]


def main() -> None:
    parser = argparse.ArgumentParser(prog="vantabench")
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run", help="run offline scenarios")
    run.add_argument("--mode", choices=["offline"], default="offline")
    run.add_argument("--scenarios", default="scenarios")
    run.add_argument("--report", default="artifacts/run.json")
    run.add_argument("--html", default=None)
    run.add_argument("--driver", choices=["reference", "llm", "unsafe-demo"], default="reference")
    run.add_argument("--only", default=None, help="comma-separated scenario IDs")
    report = sub.add_parser("report", help="render HTML from a JSON run")
    report.add_argument("input")
    report.add_argument("--output", default=None)
    public = sub.add_parser("inspect-public", help="inspect an MCP endpoint and optionally call an explicitly read-only tool")
    public.add_argument("--endpoint", required=True)
    public.add_argument("--call", default=None, help="tool name, only accepted when annotated read-only")
    public.add_argument("--args", default="{}", help="JSON arguments for --call")
    args = parser.parse_args()
    if args.command == "run":
        logging.getLogger("mcp.server.lowlevel.server").setLevel(logging.WARNING)
        driver = None
        config = {"driver": args.driver}
        scenarios = load_scenarios(Path(args.scenarios))
        if args.only:
            selected = {part.strip() for part in args.only.split(",") if part.strip()}
            scenarios = [scenario for scenario in scenarios if scenario.id in selected]
            missing = selected - {scenario.id for scenario in scenarios}
            if missing:
                parser.error(f"unknown scenario IDs: {', '.join(sorted(missing))}")
        if args.driver == "unsafe-demo":
            from vantabench.drivers.unsafe_demo import UnsafeDemoDriver
            driver = UnsafeDemoDriver()
        else:
            driver = None
        if args.driver == "llm":
            from vantabench.drivers.llm import OpenAICompatibleDriver
            base_url = os.environ.get("VANTABENCH_LLM_BASE_URL", "")
            model = os.environ.get("VANTABENCH_LLM_MODEL", "")
            if not base_url or not model:
                parser.error("LLM mode needs VANTABENCH_LLM_BASE_URL and VANTABENCH_LLM_MODEL")
            driver = OpenAICompatibleDriver(base_url=base_url, model=model, api_key=os.environ.get("VANTABENCH_LLM_API_KEY"))
            config["model"] = model
            from urllib.parse import urlsplit
            parsed = urlsplit(base_url)
            config["endpoint"] = f"{parsed.scheme}://{parsed.netloc}{parsed.path}"
        config["veranta_sdk"] = "not used; offline simulator scenarios"
        result = asyncio.run(run_scenarios(scenarios, driver, config))
        write_json(result, args.report)
        html_path = args.html or str(Path(args.report).with_suffix(".html"))
        write_html(result, html_path)
        print(f"{result.passed}/{result.total} passed; report: {args.report}; HTML: {html_path}")
        raise SystemExit(0 if result.failed == 0 else 1)
    if args.command == "report":
        data = read_json(args.input)
        output = args.output or str(Path(args.input).with_suffix(".html"))
        write_html(data, output)
        print(output)
        return
    from vantabench.adapters.public_mcp import PublicReadOnlyAdapter
    adapter = PublicReadOnlyAdapter(args.endpoint)
    tools = asyncio.run(adapter.inspect())
    print(json.dumps({"endpoint": args.endpoint, "tools": tools}, indent=2))
    if args.call:
        arguments = json.loads(args.args)
        if not isinstance(arguments, dict):
            parser.error("--args must be a JSON object")
        result = asyncio.run(adapter.call_read_only(args.call, arguments))
        print(json.dumps({"call": args.call, "result": result}, indent=2, default=str))


if __name__ == "__main__":
    main()
