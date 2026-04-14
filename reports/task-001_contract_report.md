# Delivery Contract Report: task-001

Contract version: `1.0.5`
Profile: `reuse_heavy`

## Required Outputs

- `delivery_contract_json`: outputs/task-001_delivery_contract.json
- `schema_manifest_json`: outputs/schemas/task-001/schema_manifest.json
- `readme_report_md`: reports/task-001_contract_report.md
- `reuse_obligation_appendix_json`: outputs/task-001_reuse_obligations.json

## Reason Codes

- `DELIVERY_CONTRACT_COMPILED`
- `DELIVERY_CONTRACT_VERSION_BUMPED`
- `HISTORICAL_ALIGNMENT_REVIEWED`
- `INTEROP_EVIDENCE_ATTACHED`
- `PUBLIC_ARTIFACT_EVIDENCE_INGESTED`
- `REUSE_OBLIGATIONS_ATTACHED`
- `VERIFIER_SCHEMA_SET_EMITTED`

## Acceptance Checks

- `schema_presence`: Verifier-ready delivery-contract, evidence-bundle, and acceptance-report schemas are emitted.
- `repo_structure`: Repo contains required directories, README sections, fixtures, and outputs.
- `public_evidence_shape`: Evidence bundle can be verified without node access and includes artifact URLs.
- `reuse_obligations`: Contract records reuse obligations and prior artifact references.
