from __future__ import annotations

import argparse
from pathlib import Path

from .engine import (
    DeliveryContractCompiler,
    append_jsonl,
    build_contract_report,
    build_markdown_report,
    build_summary,
    load_json,
    read_jsonl,
    write_json,
    write_schema_bundle,
    write_text,
)


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Emit versioned delivery contracts from proposed task specs and public evidence.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    compile_cmd = subparsers.add_parser("compile", help="Compile one proposed task spec into a delivery contract.")
    compile_cmd.add_argument("task_spec_json")
    compile_cmd.add_argument("historical_tasks_json")
    compile_cmd.add_argument("artifact_catalog_json")
    compile_cmd.add_argument("prior_evidence_json")
    compile_cmd.add_argument("output_contract_json")
    compile_cmd.add_argument("output_schema_dir")
    compile_cmd.add_argument("--report-md")
    compile_cmd.add_argument("--log-jsonl")
    compile_cmd.add_argument("--run-id", required=True)

    demo = subparsers.add_parser("run-demo", help="Run the committed demo fixture set and generate contracts, schemas, and logs.")
    demo.add_argument("task_specs_dir")
    demo.add_argument("historical_tasks_json")
    demo.add_argument("artifact_catalog_json")
    demo.add_argument("prior_evidence_json")
    demo.add_argument("outputs_dir")
    demo.add_argument("schemas_root_dir")
    demo.add_argument("log_jsonl")
    demo.add_argument("summary_json")
    demo.add_argument("summary_report_md")
    demo.add_argument("--run-ids", nargs="+", required=True)
    return parser.parse_args()


def make_compiler(args: argparse.Namespace) -> DeliveryContractCompiler:
    return DeliveryContractCompiler(
        load_json(args.historical_tasks_json),
        load_json(args.artifact_catalog_json),
        load_json(args.prior_evidence_json),
    )


def command_compile(args: argparse.Namespace) -> int:
    compiler = make_compiler(args)
    prior_log = read_jsonl(args.log_jsonl) if args.log_jsonl else []
    contract, schemas, log_entry = compiler.compile_contract(load_json(args.task_spec_json), args.run_id, prior_log)
    write_json(args.output_contract_json, contract)
    write_schema_bundle(args.output_schema_dir, schemas)
    if contract["contract_profile"] == "reuse_heavy":
        reuse_appendix = {
            "task_id": contract["task_id"],
            "delivery_contract_version": contract["delivery_contract_version"],
            "reused_artifact_ids": [item["reference_id"] for item in contract["matched_historical_tasks"][:1]],
            "reason_codes": [code for code in contract["reason_codes"] if "REUSE" in code or "HISTORICAL" in code],
        }
        write_json(Path(args.output_contract_json).with_name(f"{contract['task_id']}_reuse_obligations.json"), reuse_appendix)
    if args.report_md:
        write_text(args.report_md, build_contract_report(contract))
    if args.log_jsonl:
        append_jsonl(args.log_jsonl, [log_entry])
    return 0


def command_run_demo(args: argparse.Namespace) -> int:
    compiler = make_compiler(args)
    task_spec_paths = sorted(Path(args.task_specs_dir).glob("*.json"))
    outputs_dir = Path(args.outputs_dir)
    outputs_dir.mkdir(parents=True, exist_ok=True)
    schema_root = Path(args.schemas_root_dir)
    schema_root.mkdir(parents=True, exist_ok=True)

    latest_contracts = []
    for run_id in args.run_ids:
        prior_log = read_jsonl(args.log_jsonl)
        latest_contracts = []
        log_entries = []
        for task_spec_path in task_spec_paths:
            task_spec = load_json(task_spec_path)
            contract, schemas, log_entry = compiler.compile_contract(task_spec, run_id, prior_log)
            write_json(outputs_dir / f"{task_spec['task_id']}_{run_id}_delivery_contract.json", contract)
            write_schema_bundle(schema_root / task_spec["task_id"], schemas)
            write_text(Path("reports") / f"{task_spec['task_id']}_contract_report.md", build_contract_report(contract))
            if contract["contract_profile"] == "reuse_heavy":
                reuse_appendix = {
                    "task_id": contract["task_id"],
                    "delivery_contract_version": contract["delivery_contract_version"],
                    "matched_historical_task_ids": [item["task_id"] for item in contract["matched_historical_tasks"][:3]],
                    "reason_codes": [code for code in contract["reason_codes"] if "REUSE" in code or "HISTORICAL" in code],
                }
                write_json(outputs_dir / f"{task_spec['task_id']}_{run_id}_reuse_obligations.json", reuse_appendix)
            latest_contracts.append(contract)
            log_entries.append(log_entry)
            prior_log.append(log_entry)
        append_jsonl(args.log_jsonl, log_entries)

    summary = build_summary(latest_contracts)
    write_json(args.summary_json, summary)
    write_text(args.summary_report_md, build_markdown_report(summary))
    return 0


def main() -> int:
    args = parse_args()
    if args.command == "compile":
        return command_compile(args)
    return command_run_demo(args)


if __name__ == "__main__":
    raise SystemExit(main())
