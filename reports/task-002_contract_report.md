# Delivery Contract Report: task-002

Contract version: `1.0.5`
Profile: `net_new`

## Required Outputs

- `delivery_contract_json`: outputs/task-002_delivery_contract.json
- `schema_manifest_json`: outputs/schemas/task-002/schema_manifest.json
- `readme_report_md`: reports/task-002_contract_report.md

## Reason Codes

- `DELIVERY_CONTRACT_COMPILED`
- `DELIVERY_CONTRACT_VERSION_BUMPED`
- `NET_NEW_DELIVERY_SURFACE`
- `PUBLIC_ARTIFACT_EVIDENCE_INGESTED`
- `VERIFIER_SCHEMA_SET_EMITTED`
- `WEAK_EVIDENCE_REQUIREMENTS_HARDENED`

## Acceptance Checks

- `schema_presence`: Verifier-ready delivery-contract, evidence-bundle, and acceptance-report schemas are emitted.
- `repo_structure`: Repo contains required directories, README sections, fixtures, and outputs.
- `public_evidence_shape`: Evidence bundle can be verified without node access and includes artifact URLs.
