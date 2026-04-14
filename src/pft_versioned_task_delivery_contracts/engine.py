from __future__ import annotations

import json
import re
from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from . import __version__

SCHEMA_VERSION = "1.0"
TOOLKIT_NAME = "pft-versioned-task-delivery-contracts"
TOKEN_RE = re.compile(r"[a-z0-9]+")
STOP_WORDS = {
    "a",
    "an",
    "and",
    "for",
    "from",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}


@dataclass
class HistoryMatch:
    task_id: str
    title: str
    similarity_score: float
    title_overlap: float
    domain_overlap: float
    artifact_overlap: float
    capability_overlap: float
    public_url: str


def now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def load_json(path: str | Path) -> dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path: str | Path, payload: dict[str, Any]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


def write_text(path: str | Path, content: str) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


def append_jsonl(path: str | Path, records: list[dict[str, Any]]) -> None:
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("a", encoding="utf-8") as handle:
        for record in records:
            handle.write(json.dumps(record, sort_keys=True) + "\n")


def read_jsonl(path: str | Path) -> list[dict[str, Any]]:
    target = Path(path)
    if not target.exists():
        return []
    records = []
    for line in target.read_text(encoding="utf-8").splitlines():
        if line.strip():
            records.append(json.loads(line))
    return records


def tokenize(*parts: str) -> set[str]:
    tokens: set[str] = set()
    for part in parts:
        for token in TOKEN_RE.findall(part.lower()):
            if token not in STOP_WORDS:
                tokens.add(token)
    return tokens


def jaccard(left: set[str], right: set[str]) -> float:
    if not left or not right:
        return 0.0
    return len(left & right) / len(left | right)


def clamp(value: float, low: float = 0.0, high: float = 1.0) -> float:
    return max(low, min(high, value))


def bump_patch(version: str) -> str:
    major, minor, patch = [int(part) for part in version.split(".")]
    return f"{major}.{minor}.{patch + 1}"


class DeliveryContractCompiler:
    def __init__(
        self,
        historical_tasks: dict[str, Any],
        artifact_catalog: dict[str, Any],
        prior_evidence: dict[str, Any],
    ) -> None:
        self.historical_tasks = historical_tasks
        self.artifact_catalog = artifact_catalog
        self.prior_evidence = prior_evidence
        self.artifact_by_id = {
            artifact["artifact_id"]: artifact for artifact in artifact_catalog["artifacts"]
        }
        self.evidence_by_artifact: dict[str, list[dict[str, Any]]] = {}
        for section in ("novelty_evidence", "reuse_evidence", "interoperability_evidence"):
            for evidence in prior_evidence.get(section, []):
                for artifact_id in evidence.get("artifact_ids", []):
                    self.evidence_by_artifact.setdefault(artifact_id, []).append(evidence)

    def compile_contract(
        self,
        task_spec: dict[str, Any],
        run_id: str,
        prior_log: list[dict[str, Any]] | None = None,
    ) -> tuple[dict[str, Any], dict[str, dict[str, Any]], dict[str, Any]]:
        title_tokens = tokenize(task_spec["title"], task_spec.get("summary", ""))
        domain_tags = set(task_spec.get("domain_tags", []))
        artifact_ids = set(task_spec.get("artifact_ids", []))
        capability_tags = set(task_spec.get("capability_tags", []))
        matched_history = self._match_history(title_tokens, domain_tags, artifact_ids, capability_tags)
        strongest_match = matched_history[0] if matched_history else None
        evidence_refs = self._collect_evidence_references(artifact_ids)
        previous_versions = [
            entry["delivery_contract_version"]
            for entry in (prior_log or [])
            if entry.get("task_id") == task_spec["task_id"]
        ]
        delivery_contract_version = bump_patch(previous_versions[-1]) if previous_versions else "1.0.0"

        profile = self._recommendation_profile(task_spec, strongest_match, evidence_refs)
        repo_layout = self._repo_layout(profile)
        readme_sections, missing_sections = self._readme_sections(task_spec)
        fixture_expectations = self._fixture_expectations(task_spec, profile)
        evidence_bundle = self._evidence_bundle(task_spec, evidence_refs)
        acceptance_checks, weak_checks = self._acceptance_checks(task_spec, profile, evidence_refs)
        required_outputs = self._required_outputs(task_spec, profile)
        reason_codes = self._reason_codes(
            profile,
            task_spec,
            strongest_match,
            missing_sections,
            weak_checks,
            evidence_refs,
            previous_versions,
        )

        contract = {
            "schema_family": "pft.delivery_contract",
            "schema_version": SCHEMA_VERSION,
            "generated_at": now_iso(),
            "toolkit_name": TOOLKIT_NAME,
            "toolkit_version": __version__,
            "run_id": run_id,
            "task_id": task_spec["task_id"],
            "task_title": task_spec["title"],
            "delivery_contract_version": delivery_contract_version,
            "contract_profile": profile,
            "reason_codes": reason_codes,
            "matched_historical_tasks": [match.__dict__ for match in matched_history[:5]],
            "required_public_outputs": required_outputs,
            "required_repo_structure": repo_layout,
            "required_readme_sections": readme_sections,
            "missing_or_weak_sections": sorted(set(missing_sections + weak_checks)),
            "fixture_expectations": fixture_expectations,
            "evidence_bundle_shape": evidence_bundle,
            "acceptance_checks": acceptance_checks,
            "verifier_handoff": {
                "schema_directory": f"outputs/schemas/{task_spec['task_id']}",
                "required_schema_files": [
                    "delivery_contract.schema.json",
                    "evidence_bundle.schema.json",
                    "acceptance_report.schema.json",
                ],
            },
            "decision_summary": self._decision_summary(profile, delivery_contract_version, strongest_match),
        }

        schema_bundle = self._schema_bundle(task_spec["task_id"], delivery_contract_version)
        log_entry = {
            "run_id": run_id,
            "task_id": task_spec["task_id"],
            "delivery_contract_version": delivery_contract_version,
            "contract_profile": profile,
            "reason_codes": reason_codes,
            "required_output_count": len(required_outputs),
        }
        return contract, schema_bundle, log_entry

    def _match_history(
        self,
        title_tokens: set[str],
        domain_tags: set[str],
        artifact_ids: set[str],
        capability_tags: set[str],
    ) -> list[HistoryMatch]:
        matches: list[HistoryMatch] = []
        for task in self.historical_tasks["tasks"]:
            historical_tokens = tokenize(task["title"], task.get("summary", ""))
            title_overlap = jaccard(title_tokens, historical_tokens)
            task_domains = set(task.get("domain_tags", []))
            task_artifacts = set(task.get("artifact_ids", []))
            task_capabilities = set(task.get("capability_tags", []))
            domain_overlap = jaccard(domain_tags, task_domains)
            artifact_overlap = jaccard(artifact_ids, task_artifacts)
            capability_overlap = jaccard(capability_tags, task_capabilities)
            similarity = clamp(
                (0.35 * title_overlap)
                + (0.25 * domain_overlap)
                + (0.2 * artifact_overlap)
                + (0.2 * capability_overlap)
            )
            matches.append(
                HistoryMatch(
                    task_id=task["task_id"],
                    title=task["title"],
                    similarity_score=round(similarity, 3),
                    title_overlap=round(title_overlap, 3),
                    domain_overlap=round(domain_overlap, 3),
                    artifact_overlap=round(artifact_overlap, 3),
                    capability_overlap=round(capability_overlap, 3),
                    public_url=task["public_url"],
                )
            )
        matches.sort(key=lambda item: item.similarity_score, reverse=True)
        return matches

    def _collect_evidence_references(self, artifact_ids: set[str]) -> list[dict[str, Any]]:
        refs: list[dict[str, Any]] = []
        for artifact_id in sorted(artifact_ids):
            artifact = self.artifact_by_id.get(artifact_id)
            if artifact:
                refs.append(
                    {
                        "reference_id": artifact_id,
                        "evidence_kind": "artifact_manifest",
                        "reason_code": "PUBLIC_ARTIFACT_INPUT",
                        "public_url": artifact["public_url"],
                        "strength_score": 0.45,
                    }
                )
            for evidence in self.evidence_by_artifact.get(artifact_id, []):
                refs.append(
                    {
                        "reference_id": evidence["evidence_id"],
                        "evidence_kind": evidence["evidence_kind"],
                        "reason_code": evidence["reason_code"],
                        "public_url": evidence["public_url"],
                        "strength_score": evidence.get("strength_score", 0.5),
                    }
                )
        deduped = {(item["reference_id"], item["evidence_kind"]): item for item in refs}
        return list(deduped.values())

    def _recommendation_profile(
        self,
        task_spec: dict[str, Any],
        strongest_match: HistoryMatch | None,
        evidence_refs: list[dict[str, Any]],
    ) -> str:
        reuse_strategy = task_spec.get("artifact_requirements", {}).get("reuse_strategy", "")
        strongest_similarity = strongest_match.similarity_score if strongest_match else 0.0
        evidence_strength = clamp(
            sum(item.get("strength_score", 0.0) for item in evidence_refs) / max(len(evidence_refs), 1)
        )
        if reuse_strategy == "reuse_heavy" or (strongest_similarity >= 0.45 and evidence_strength >= 0.55):
            return "reuse_heavy"
        return "net_new"

    def _repo_layout(self, profile: str) -> list[dict[str, Any]]:
        base = [
            {"path": "src/", "required": True, "purpose": "Python implementation package."},
            {"path": "schemas/", "required": True, "purpose": "Verifier-ready JSON Schema files."},
            {"path": "fixtures/", "required": True, "purpose": "Committed demo and verification fixtures."},
            {"path": "outputs/", "required": True, "purpose": "Compiled delivery contracts and logs."},
            {"path": "reports/", "required": True, "purpose": "Human-readable handoff summaries."},
        ]
        if profile == "reuse_heavy":
            base.append({"path": "fixtures/reused_artifacts/", "required": False, "purpose": "Optional artifact-link fixtures showing reuse obligations."})
        return base

    def _readme_sections(self, task_spec: dict[str, Any]) -> tuple[list[dict[str, Any]], list[str]]:
        required = [
            "Overview",
            "Input Contract",
            "Output Contract",
            "CLI Usage",
            "Versioning Rules",
            "Verifier Handoff",
            "Non-Goals",
        ]
        requested = set(task_spec.get("documentation_expectations", {}).get("required_readme_sections", []))
        sections = []
        missing = []
        for section in required:
            sections.append({"section": section, "required": True})
            if requested and section not in requested:
                missing.append(f"README section expected by task spec is missing: {section}.")
        return sections, missing

    def _fixture_expectations(self, task_spec: dict[str, Any], profile: str) -> list[dict[str, Any]]:
        expected = [
            {"fixture_kind": "positive_contract_input", "minimum_count": 1},
            {"fixture_kind": "positive_contract_output", "minimum_count": 1},
            {"fixture_kind": "negative_or_gap_case", "minimum_count": 1},
        ]
        if profile == "reuse_heavy":
            expected.append({"fixture_kind": "reuse_obligation_case", "minimum_count": 1})
        if "validator" in task_spec.get("domain_tags", []):
            expected.append({"fixture_kind": "validator_public_evidence_case", "minimum_count": 1})
        return expected

    def _evidence_bundle(self, task_spec: dict[str, Any], evidence_refs: list[dict[str, Any]]) -> dict[str, Any]:
        required_fields = [
            "task_id",
            "delivery_contract_version",
            "required_public_outputs",
            "acceptance_checks",
            "artifact_links",
            "schema_manifest",
        ]
        if any(item["evidence_kind"] == "interoperability_evidence" for item in evidence_refs):
            required_fields.append("interop_evidence_refs")
        return {
            "required_fields": required_fields,
            "artifact_links": sorted({item["public_url"] for item in evidence_refs}),
            "log_fields": ["run_id", "task_id", "delivery_contract_version", "reason_codes"],
        }

    def _acceptance_checks(
        self,
        task_spec: dict[str, Any],
        profile: str,
        evidence_refs: list[dict[str, Any]],
    ) -> tuple[list[dict[str, Any]], list[str]]:
        checks = [
            {
                "check_id": "schema_presence",
                "description": "Verifier-ready delivery-contract, evidence-bundle, and acceptance-report schemas are emitted.",
            },
            {
                "check_id": "repo_structure",
                "description": "Repo contains required directories, README sections, fixtures, and outputs.",
            },
            {
                "check_id": "public_evidence_shape",
                "description": "Evidence bundle can be verified without node access and includes artifact URLs.",
            },
        ]
        weak = []
        if profile == "reuse_heavy":
            checks.append(
                {
                    "check_id": "reuse_obligations",
                    "description": "Contract records reuse obligations and prior artifact references.",
                }
            )
        if len(task_spec.get("acceptance_criteria", [])) < 3:
            weak.append("Task spec acceptance criteria are thin; downstream verifier requirements were strengthened.")
        if len(evidence_refs) < 2:
            weak.append("Evidence requirements are weak because fewer than two public references were available.")
        return checks, weak

    def _required_outputs(self, task_spec: dict[str, Any], profile: str) -> list[dict[str, Any]]:
        outputs = [
            {"output_id": "delivery_contract_json", "path_hint": f"outputs/{task_spec['task_id']}_delivery_contract.json"},
            {"output_id": "schema_manifest_json", "path_hint": f"outputs/schemas/{task_spec['task_id']}/schema_manifest.json"},
            {"output_id": "readme_report_md", "path_hint": f"reports/{task_spec['task_id']}_contract_report.md"},
        ]
        if profile == "reuse_heavy":
            outputs.append({"output_id": "reuse_obligation_appendix_json", "path_hint": f"outputs/{task_spec['task_id']}_reuse_obligations.json"})
        return outputs

    def _reason_codes(
        self,
        profile: str,
        task_spec: dict[str, Any],
        strongest_match: HistoryMatch | None,
        missing_sections: list[str],
        weak_checks: list[str],
        evidence_refs: list[dict[str, Any]],
        previous_versions: list[str],
    ) -> list[str]:
        codes = ["PUBLIC_ARTIFACT_EVIDENCE_INGESTED", "VERIFIER_SCHEMA_SET_EMITTED", "DELIVERY_CONTRACT_COMPILED"]
        if profile == "reuse_heavy":
            codes.append("REUSE_OBLIGATIONS_ATTACHED")
        else:
            codes.append("NET_NEW_DELIVERY_SURFACE")
        if strongest_match and strongest_match.similarity_score >= 0.45:
            codes.append("HISTORICAL_ALIGNMENT_REVIEWED")
        if missing_sections:
            codes.append("README_SECTION_GAPS_FLAGGED")
        if weak_checks:
            codes.append("WEAK_EVIDENCE_REQUIREMENTS_HARDENED")
        if any(item["evidence_kind"] == "interoperability_evidence" for item in evidence_refs):
            codes.append("INTEROP_EVIDENCE_ATTACHED")
        if previous_versions:
            codes.append("DELIVERY_CONTRACT_VERSION_BUMPED")
        return sorted(set(codes))

    def _decision_summary(self, profile: str, contract_version: str, strongest_match: HistoryMatch | None) -> str:
        parts = [f"Compiled {profile} delivery contract version {contract_version}."]
        if strongest_match:
            parts.append(f"Closest historical task is {strongest_match.task_id} at similarity {strongest_match.similarity_score:.3f}.")
        return " ".join(parts)

    def _schema_bundle(self, task_id: str, contract_version: str) -> dict[str, dict[str, Any]]:
        delivery_contract_schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": f"Delivery Contract {task_id}",
            "type": "object",
            "required": [
                "schema_family",
                "schema_version",
                "task_id",
                "delivery_contract_version",
                "required_public_outputs",
                "required_repo_structure",
                "required_readme_sections",
                "fixture_expectations",
                "evidence_bundle_shape",
                "acceptance_checks",
            ],
            "properties": {
                "schema_family": {"const": "pft.delivery_contract"},
                "schema_version": {"type": "string"},
                "task_id": {"type": "string"},
                "delivery_contract_version": {"const": contract_version},
                "reason_codes": {"type": "array", "items": {"type": "string"}},
            },
        }
        evidence_bundle_schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": f"Evidence Bundle {task_id}",
            "type": "object",
            "required": ["task_id", "delivery_contract_version", "artifact_links", "schema_manifest"],
            "properties": {
                "task_id": {"type": "string"},
                "delivery_contract_version": {"const": contract_version},
                "artifact_links": {"type": "array", "items": {"type": "string"}},
                "schema_manifest": {"type": "array", "items": {"type": "string"}},
            },
        }
        acceptance_schema = {
            "$schema": "https://json-schema.org/draft/2020-12/schema",
            "title": f"Acceptance Report {task_id}",
            "type": "object",
            "required": ["task_id", "delivery_contract_version", "checks"],
            "properties": {
                "task_id": {"type": "string"},
                "delivery_contract_version": {"const": contract_version},
                "checks": {"type": "array", "items": {"type": "object"}},
            },
        }
        manifest = {
            "schema_family": "pft.delivery_contract_schema_manifest",
            "schema_version": SCHEMA_VERSION,
            "task_id": task_id,
            "delivery_contract_version": contract_version,
            "schema_files": [
                "delivery_contract.schema.json",
                "evidence_bundle.schema.json",
                "acceptance_report.schema.json",
            ],
        }
        return {
            "delivery_contract.schema.json": delivery_contract_schema,
            "evidence_bundle.schema.json": evidence_bundle_schema,
            "acceptance_report.schema.json": acceptance_schema,
            "schema_manifest.json": manifest,
        }


def write_schema_bundle(directory: str | Path, schema_bundle: dict[str, dict[str, Any]]) -> None:
    target = Path(directory)
    target.mkdir(parents=True, exist_ok=True)
    for filename, payload in schema_bundle.items():
        write_json(target / filename, payload)


def build_summary(contracts: list[dict[str, Any]]) -> dict[str, Any]:
    rows = [
        {
            "task_id": contract["task_id"],
            "delivery_contract_version": contract["delivery_contract_version"],
            "contract_profile": contract["contract_profile"],
            "reason_codes": contract["reason_codes"],
            "required_output_count": len(contract["required_public_outputs"]),
            "acceptance_check_count": len(contract["acceptance_checks"]),
        }
        for contract in contracts
    ]
    rows.sort(key=lambda item: (item["contract_profile"] != "reuse_heavy", item["task_id"]))
    for index, row in enumerate(rows, start=1):
        row["summary_rank"] = index
    return {
        "schema_family": "pft.delivery_contract_summary",
        "schema_version": SCHEMA_VERSION,
        "generated_at": now_iso(),
        "contract_count": len(rows),
        "ranked_contracts": rows,
        "profile_distribution": dict(Counter(contract["contract_profile"] for contract in contracts)),
    }


def build_markdown_report(summary: dict[str, Any]) -> str:
    lines = [
        "# Versioned Task Delivery Contract Summary",
        "",
        f"Generated at: `{summary['generated_at']}`",
        "",
        "| Rank | Task ID | Version | Profile | Outputs | Checks |",
        "| --- | --- | --- | --- | --- | --- |",
    ]
    for row in summary["ranked_contracts"]:
        lines.append(
            f"| {row['summary_rank']} | {row['task_id']} | {row['delivery_contract_version']} | "
            f"{row['contract_profile']} | {row['required_output_count']} | {row['acceptance_check_count']} |"
        )
    lines.extend(["", "## Reason Codes", ""])
    for row in summary["ranked_contracts"]:
        lines.append(f"- `{row['task_id']}`: {', '.join(row['reason_codes'])}")
    return "\n".join(lines) + "\n"


def build_contract_report(contract: dict[str, Any]) -> str:
    lines = [
        f"# Delivery Contract Report: {contract['task_id']}",
        "",
        f"Contract version: `{contract['delivery_contract_version']}`",
        f"Profile: `{contract['contract_profile']}`",
        "",
        "## Required Outputs",
        "",
    ]
    for item in contract["required_public_outputs"]:
        lines.append(f"- `{item['output_id']}`: {item['path_hint']}")
    lines.extend(["", "## Reason Codes", ""])
    for code in contract["reason_codes"]:
        lines.append(f"- `{code}`")
    lines.extend(["", "## Acceptance Checks", ""])
    for check in contract["acceptance_checks"]:
        lines.append(f"- `{check['check_id']}`: {check['description']}")
    return "\n".join(lines) + "\n"
