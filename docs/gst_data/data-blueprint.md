# GST Data Blueprint, Architecture & Data Dictionary

- **Domain**: Indian GST Registration Compliance — Maharashtra APoB (`domain_id: gst`)
- **Dataset Version**: `0.2.0`
- **Status**: Complete data-engineering foundation (legal interpretations `pending_expert_review`; live PostgreSQL + pgvector verification pending)

---

## 1. Layered Architecture & Data Flow

```mermaid
flowchart LR
    A["Typed / Voice Input (en, mr, mr-en)"] --> B["Critical ID Extractor & Read-Back"]
    C["Uploaded Docs (PDF/DOCX/OCR)"] --> D["Document Pipeline & Fact Provenance"]
    B --> E["GSTAPoBCase Schema"]
    D --> E
    E --> F["Address Comparator (Aliases + Protected IDs)"]
    E --> G["Document Requirement Matrix (v1.0.0-provisional)"]
    F --> H["Deterministic Rule Engine (15 ordered rules)"]
    G --> H
    I["Official Legal Corpus (raw -> extracted -> reviewed)"] --> J["LegalUnitChunker + Hybrid RAG (RRF)"]
    J --> K["Citation Filter ([Sn] only)"]
    H --> L["Review Pack / Human Handoff Pack (MOCK ONLY)"]
    K --> L
```

### Strict Layer Separation
- **Layer A (`backend/app/`)**: Domain-independent platform (FastAPI, SQLAlchemy 2, Alembic, PostgreSQL/pgvector + SQLite fallback, `LegalUnitChunker`, `SQLAlchemyVectorStore`, `filter_cited_chunks`, `GeneratedArtifact`, `AuditService`, `DomainPackRegistry`).
- **Layer B (`domain_packs/gst/`)**: GST Maharashtra APoB domain pack (`schemas/`, `address/`, `document_requirements/`, `rules/`, `outputs/`, `voice/`, `workflows/`, `prompts/`, `manifest.yaml`).
- **Datasets (`data/gst/`)**: Kept strictly separate from application code and synthetic cases are strictly isolated from legal RAG corpora.
- **Legacy Folder (`gst-data/`)**: Pre-existing empty folder left untouched per approved project decision.

---

## 2. Data Dictionary

### 2.1 Source Registry (`data/gst/source_registry/sources.csv`)
| Column | Description |
| --- | --- |
| `source_id` | Stable unique identifier (e.g., `SRC-CBIC-NOTIF-05-2026-CT`) |
| `title`, `url`, `issuer` | Official title, authoritative URL, issuing authority |
| `published`, `effective_from` | Publication & effective date (ISO `YYYY-MM-DD`, blank if unverified) |
| `superseded_by` | Replacement `source_id` if superseded/disputed |
| `retrieved`, `hash` | Retrieval date and **real SHA-256 hash** (empty when not downloaded) |
| `document_type`, `source_tier` | `primary_official` vs `secondary_non_authoritative` |
| `raw_file_accessed`, `local_raw_path` | Honest boolean + relative path in `data/gst/legal_knowledge/raw/` |
| `verification_status` | `machine_researched`, `pending_expert_review`, `expert_approved` (0!), `disputed`, `superseded` |

### 2.2 Core GST Fact Schemas (`domain_packs/gst/schemas/facts.py`)
| Model | Key Fields | Safety Invariants |
| --- | --- | --- |
| `GSTAddress` | `building_or_plot`, `survey_gat_number`, `street`, `locality`, `taluka`, `district`, `state`, `pin_code` | 6-digit PIN regex; **never** infers `state` from PIN code |
| `RegistrationFacts` | `gstin`, `is_synthetic_test_data`, `legal_name`, `state`, `registration_type`, `registration_status`, `principal_address`, `existing_apobs`, `special_regime_flags`, `pending_amendment_arn` | 15-char length check; synthetic flag preserved |
| `WarehouseFacts` | `address`, `date_of_starting_use`, `change_date_unclear`, `is_replacing_principal_place`, `is_inside_sez`, `is_eco_warehouse_interstate`, `warehouse_count_requested` | Single-warehouse scope enforced in rule engine |
| `PremisesFacts` | `possession_type`, `owner_name`, `lease_start_date`, `lease_end_date`, `has_consent_letter`, `has_ownership_evidence`, `has_lessor_id_proof`, `utility_bill_in_applicant_name`, `supporting_evidence` | Tracks document evidence separately from stated claims |
| `FactProvenance` | `fact_id`, `field_path`, `raw_value`, `normalized_value`, `evidence`, `extraction_confidence`, `verification_status`, `user_confirmed`, `reviewer_correction` | Raw value **never** overwritten |
| `FactConflict` | `conflict_id`, `field_path`, `values[]`, `summary`, `resolution_status` | Conflicting values preserved side-by-side |

### 2.3 Address Comparison (`domain_packs/gst/address/`)
- **Returns**: `match` | `spelling_variant` | `missing` | `conflict`.
- **Protected identifiers** (`building_or_plot`, `survey_gat_number`, `pin_code`, GSTIN, dates): never alias-mapped or fuzzy-corrected; substantive differences yield `conflict` -> `handoff`.
- **Alias table**: Configurable JSON at `data/gst/structured_rules/address_aliases.json` covering Marathi/English street tokens, localities, talukas, districts, and states.

### 2.4 Document Matrix (`data/gst/structured_rules/document_requirements/apob_document_matrix_v1.json`)
Categories explicitly distinguished:
- `statutory_requirement`
- `portal_requirement`
- `administrative_instruction`
- `recommended_supporting_evidence`
- `unverified_or_disputed`

### 2.5 RAG Metadata Contract (`RetrievalFilters` + `SQLAlchemyVectorStore`)
- `is_active`: Milestone 1A chunk-reindex generation flag (protects historical citations via `ON DELETE RESTRICT`).
- `is_superseded` / `review_status` in `metadata_json`: Legal validity filter (default excludes superseded; `include_superseded=True` enables historical queries; `exclude_unreviewed=True` restricts to expert-approved items).
- `filter_cited_chunks(answer_text, retrieved_chunks)`: Prevents attaching uncited retrieved chunks as citations.

---

## 3. Outputs & Safety Labeling

Both `ReviewPackOutput` and `HandoffPackOutput` (JSON & Markdown) prominently carry:

> **MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION**

Persisted cleanly via Layer A `GeneratedArtifact` (`persist_output_artifact()`).
