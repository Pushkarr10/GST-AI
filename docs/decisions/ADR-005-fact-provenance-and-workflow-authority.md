# ADR-005: Fact Provenance & Explicit Workflow Authority

- **Status**: Accepted
- **Context**: Compliance workflows cannot silently overwrite conflicting statements or let an LLM bypass mandatory state transitions.
- **Decision**: Persist every extracted fact with source provenance (`source_type`, document/chunk/message IDs, excerpt, confidence, extractor version) and explicit epistemic status (`user_confirmed`, `document_supported`, `unverified_claim`, `conflicting`). Enforce state transitions deterministically in `WorkflowEngine` with optional `required_facts` checks.
- **Consequences**: Full auditability for regulatory review; conflicting claims surface explicitly instead of vanishing; predictable resumable workflows.
