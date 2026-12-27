# `data/gst/legal_knowledge/reviewed/`

## Purpose
Store **human-expert-reviewed legal knowledge units and annotations** cleared for default RAG retrieval and authoritative rule backing.

## Strict Rules
1. **ZERO automated promotion.** No AI agent or script may place a document here or mark it `expert_approved`.
2. Every file placed here must record:
   - Reviewer identity/role (qualified GST practitioner or legal reviewer)
   - Review date
   - Verified `source_id`, `version_record_id`, and `raw` SHA-256 hash
   - Effective date range (`effective_from`, `effective_to`)
   - Explicit status: `expert_approved` (only after genuine sign-off) or `disputed` / `pending_expert_review` if issues remain.
3. Default RAG retrieval in later milestones should prioritize `reviewed/` (`expert_approved`) non-superseded content.

## Current Milestone D0 Status
**Empty — zero `expert_approved` legal documents exist.**

## Promotion Flow
`raw/` -> `extracted/` -> human legal review -> `reviewed/`. When later amended or replaced by a new notification, move or copy the retired version to `superseded/` with an explicit `superseded_by` reference — never delete historical records.
