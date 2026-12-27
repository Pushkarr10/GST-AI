# `data/gst/legal_knowledge/raw/`

## Purpose
Store **unaltered, genuinely downloaded primary official source files** (PDF, HTML snapshots, Gazette notifications, CBIC circulars/instructions, official GSTN advisories, official forms, and portal manuals) exactly as retrieved from authoritative issuers.

## Strict Rules
1. **Never fabricate files.** Do not place summaries, AI-generated text, mock PDFs, or reconstructed statutes here.
2. **Never place synthetic business cases or secondary blogs here.** Synthetic case documents belong under `data/gst/synthetic_cases/documents/`.
3. **Preserve immutability.** Once added, never overwrite or edit a raw file. If an issuer updates a document, store the new file under a new versioned filename (e.g., `<source_id>_<version_date>.pdf`).
4. **Register every file.** Record the exact `url`, `retrieved` date, file path, and computed **SHA-256 hash** in `data/gst/source_registry/sources.csv` and flip `raw_file_accessed` to `true`.

## Current Milestone D0 Status
**Empty by design.** Because the build sandbox shell has no outbound network access, no official primary PDF/HTML files have been directly downloaded or hashed yet. See `docs/gst_data/source-review-report.md` for the exact manual download checklist.

## Promotion Flow
`raw/` -> `extracted/` (clean text + page markers) -> `reviewed/` (only after qualified human expert review -> `expert_approved`). Outdated or replaced sources are preserved in `superseded/`.
