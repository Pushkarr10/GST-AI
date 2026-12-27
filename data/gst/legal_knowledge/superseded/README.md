# `data/gst/legal_knowledge/superseded/`

## Purpose
Preserve **historical, amended, revoked, or outdated official GST documents and passages** so that past compliance positions remain auditable and traceable.

## Strict Rules
1. **Never delete historical content.** Outdated provisions (e.g., pre-November-2026 Rule 19, CBIC Instruction No. 03/2023–GST, legacy GST Portal tutorials treating APoB as officer-approved) belong here once downloaded.
2. Every record stored here must document:
   - Original `source_id` and `version_record_id`
   - Why it is superseded or outdated
   - Replacement `source_id` / `version_record_id` (`superseded_by`)
   - Last valid effective date (`effective_to`), if known
   - Explicit status: `superseded` (or `disputed` if supersession is still being verified)
3. **Exclude from default retrieval.** Current-guidance RAG queries must filter out `superseded/` passages by default. Support explicit historical retrieval only when a user asks about an earlier effective date.

## Current Milestone D0 Status
**No raw historical files downloaded yet.** Superseded/disputed metadata entries are tracked in `data/gst/source_registry/sources.csv` and `data/gst/source_registry/source_versions.csv` (`SRC-CGST-RULES-2017-R19-PRE2026`, `SRC-CBIC-INSTR-03-2023-GST`, and disputed `SRC-GST-PORTAL-MAN-AMEND-CORE`).
