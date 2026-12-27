# `data/gst/legal_knowledge/extracted/`

## Purpose
Store **machine-extracted text, Markdown, or page-preserving JSON** derived directly from verified files in `data/gst/legal_knowledge/raw/`.

## Strict Rules
1. Every extracted artifact **must** trace back to an exact file and SHA-256 hash in `data/gst/legal_knowledge/raw/` and a `source_id` in `data/gst/source_registry/sources.csv`.
2. Preserve original page numbers, rule/sub-rule/clause/proviso headings, footnotes, and tables — do not discard statutory structure.
3. Tag all files in this directory as `machine_researched` or `pending_expert_review` — **never** `expert_approved`.
4. Do not extract or copy synthetic case documents or secondary blog posts into this directory.

## Current Milestone D0 Status
**Empty by design.** Awaits genuine primary source files in `raw/`.

## Promotion Flow
Files enter `extracted/` strictly from `raw/`. After a qualified human GST practitioner verifies accuracy, effective dates, and scope, approved passages/documents are copied into `reviewed/`. Replaced or obsolete passages are preserved in `superseded/` (never deleted).
