# PFT - Versioned Task Delivery Contracts

Compact public Python toolkit that ingests a proposed network task spec, historical rewarded task metadata, public artifact manifests, and prior novelty, reuse, or interoperability evidence, then emits a versioned delivery contract before issuance.

This is a downstream contract-emission layer. It does not rescore novelty or generate new task specs. It turns an existing proposed task spec into a verifier-ready delivery contract that defines required outputs, repo structure, README sections, fixture expectations, evidence bundle shape, acceptance checks, and companion JSON schemas.

## Install

```bash
python -m pip install -e .
```

For source execution without installation:

```bash
set PYTHONPATH=src
```

## CLI Usage

Compile one proposed task spec:

```bash
python -m pft_versioned_task_delivery_contracts.cli compile ^
  fixtures/task_specs/task-001-validator-reuse-heavy.json ^
  fixtures/historical_tasks/historical_tasks.json ^
  fixtures/artifacts/public_artifact_catalog.json ^
  fixtures/evidence/prior_evidence.json ^
  outputs/manual_task_001_delivery_contract.json ^
  outputs/schemas/task-001 ^
  --log-jsonl outputs/compilation_log.jsonl ^
  --run-id manual-001
```

Run the committed demos:

```bash
python -m pft_versioned_task_delivery_contracts.cli run-demo ^
  fixtures/task_specs ^
  fixtures/historical_tasks/historical_tasks.json ^
  fixtures/artifacts/public_artifact_catalog.json ^
  fixtures/evidence/prior_evidence.json ^
  outputs ^
  outputs/schemas ^
  outputs/compilation_log.jsonl ^
  outputs/demo_run_summary.json ^
  reports/delivery_contract_summary.md ^
  --run-ids demo-001 demo-002
```

## Input Contract

The compiler ingests:

- one proposed task spec
- historical rewarded task metadata
- public artifact manifests
- prior novelty, reuse, and interoperability evidence

Schema files:

- `schemas/proposed_task_spec.schema.json`
- `schemas/delivery_contract.schema.json`
- `schemas/evidence_bundle.schema.json`
- `schemas/acceptance_report.schema.json`

The proposed task spec fixture includes:

- `task_id`
- `title`
- `summary`
- `domain_tags`
- `capability_tags`
- `artifact_ids`
- `artifact_requirements.reuse_strategy`
- `documentation_expectations.required_readme_sections`
- `acceptance_criteria`

## Output Contract

Each emitted delivery contract includes:

- `delivery_contract_version`
- `contract_profile`
- `reason_codes`
- `required_public_outputs`
- `required_repo_structure`
- `required_readme_sections`
- `missing_or_weak_sections`
- `fixture_expectations`
- `evidence_bundle_shape`
- `acceptance_checks`
- `verifier_handoff`

Each compile also emits verifier-ready schema files:

- `delivery_contract.schema.json`
- `evidence_bundle.schema.json`
- `acceptance_report.schema.json`
- `schema_manifest.json`

## Versioning Rules

The delivery contract version is append-only per `task_id`:

- first compile for a task emits `1.0.0`
- repeated compiles for the same task bump the patch version
- the JSONL compilation log is the source used to determine the next emitted version

Reason-coded version changes are recorded in `outputs/compilation_log.jsonl`.

## Downstream Verifier Handoff

The verifier handoff surface is explicit:

- compiled delivery contract JSON under `outputs/`
- companion schema bundle under `outputs/schemas/<task_id>/`
- artifact-link and evidence-bundle requirements inside the contract
- acceptance checks that a downstream verifier can translate into static repo validation

The compiler stays fully public-artifact and off-node. Every required evidence link is URL-based and verifier-readable without validator or agent-local access.

## Demo Corpus

Committed demo task specs span:

- validator infrastructure: `task-001`
- signal pipeline: `task-002`
- multi-agent coordination: `task-003`

The corpus includes:

- at least one reuse-heavy case: `task-001`
- at least one net-new case: `task-002`
- repeated compilation runs across `demo-001` and `demo-002` producing append-only versioned logs

Committed outputs include:

- emitted delivery contract JSON files in `outputs/`
- emitted verifier schema bundles in `outputs/schemas/`
- append-only JSONL compilation log at `outputs/compilation_log.jsonl`
- summary JSON and Markdown report for the latest run

## Non-Goals

This toolkit does not score node performance, assign operators, perform novelty arbitration, or generate upstream task specs. It only emits downstream delivery contracts and verifier-ready schema bundles from public off-node inputs.
