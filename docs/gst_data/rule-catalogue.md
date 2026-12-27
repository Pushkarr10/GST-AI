# GST Deterministic Rule Catalogue (`gst_mh_apob_rules_v1`)

All rules run deterministically inside `domain_packs/gst/rules/engine.py` with **zero LLM involvement**.
- **Possible outcomes**: `pass`, `ask`, `handoff`.
- **Overall precedence**: any `handoff` → `HANDOFF`; else any `ask` → `ASK`; else `PASS`.
- **Zero rules are marked `expert_approved`.**

| Order | Rule ID | Name | Rule Basis | Review Status | Trigger Summary | Source IDs |
| ---: | --- | --- | --- | --- | --- | --- |
| 10 | `GST-REG-001` | Active Regular Registration Check | `engineering_safety_rule` | `machine_researched` | `ask` if missing; `handoff` if non-active or non-regular taxpayer | `SRC-CGST-ACT-2017-S28` |
| 20 | `GST-REG-002` | Special Regime / Excluded Category Check | `confirmed_legal_requirement` | `pending_expert_review` | `handoff` on SEZ unit/dev, Rule 14A, Rule 14B, or special regime flags | `SRC-CGST-ACT-2017-S25`, `SRC-CBIC-NOTIF-18-2025-CT`, `SRC-CBIC-NOTIF-05-2026-CT` |
| 30 | `GST-REG-003` | Single-Warehouse & Pending ARN Guard | `engineering_safety_rule` | `machine_researched` | `handoff` if >1 warehouse requested or pending amendment ARN | `SRC-GST-PORTAL-MAN-AMEND-CORE` |
| 40 | `GST-STA-001` | Maharashtra GSTIN Prefix Check (`27`) | `engineering_safety_rule` | `machine_researched` | `ask` if missing GSTIN; `handoff` if prefix ≠ `27` | `SRC-CGST-ACT-2017-S25` |
| 50 | `GST-STA-002` | Warehouse State Verification | `confirmed_legal_requirement` | `pending_expert_review` | `ask` if state missing (never infer from PIN); `handoff` if outside Maharashtra | `SRC-CGST-ACT-2017-S25`, `SRC-CGST-ACT-2017-S2` |
| 60 | `GST-LOC-001` | Principal Place Replacement Exclusion | `provisional_interpretation` | `pending_expert_review` | `handoff` if replacing PPoB (separate approval pathway under Rule 19) | `SRC-CBIC-NOTIF-05-2026-CT`, `SRC-GSTN-ADV-686-2026` |
| 70 | `GST-LOC-002` | Duplicate Location Check | `engineering_safety_rule` | `machine_researched` | `handoff` if proposed warehouse matches PPoB or an existing APoB | `SRC-CGST-ACT-2017-S28` |
| 80 | `GST-CON-001` | Unresolved Spoken/Document Conflicts | `engineering_safety_rule` | `machine_researched` | `handoff` if any unresolved `FactConflict` exists | — |
| 90 | `GST-ADD-001` | Warehouse Address Completeness | `engineering_safety_rule` | `machine_researched` | `ask` for any missing plot, Gat/survey, street, locality, taluka, district, state, or PIN | `SRC-GST-FORM-REG-14`, `SRC-GST-PORTAL-FAQ-REG-AMEND` |
| 100 | `GST-ADD-002` | Cross-Document Address Consistency | `engineering_safety_rule` | `machine_researched` | `handoff` on protected identifier conflict (plot/Gat/PIN); `ask` on non-id wording conflict | `SRC-GST-FORM-REG-14` |
| 110 | `GST-PRM-001` | Possession Type & Coworking Review | `provisional_interpretation` | `pending_expert_review` | `ask` if unclear/shared; `handoff` if coworking/multi-tier (LQ-10) | `SRC-GST-FORM-REG-01`, `SRC-CBIC-INSTR-03-2025-GST` |
| 120 | `GST-PRM-002` | Lease Validity Window | `engineering_safety_rule` | `pending_expert_review` | `handoff` if expired; `ask` if future-dated or dates missing | `SRC-CBIC-INSTR-03-2025-GST`, `SRC-CBIC-NOTIF-05-2026-CT` |
| 130 | `GST-PRM-003` | Owner / Lessor Identity Consistency | `engineering_safety_rule` | `machine_researched` | `handoff` on owner mismatch across **premises documents** (`gst_certificate` excluded!) | `SRC-CBIC-INSTR-03-2025-GST` |
| 140 | `GST-PRM-004` | Supporting Premises Evidence Presence | `provisional_interpretation` | `pending_expert_review` | `ask` for missing provisional mandatory docs (waives extra lessor docs if tenant-name utility bill hypothesis applies) | `SRC-CBIC-INSTR-03-2025-GST`, `SRC-GST-FORM-REG-01`, `SRC-GST-PORTAL-FAQ-REG-AMEND` |
| 150 | `GST-TIM-001` | 15-Day Amendment Timeline Check | `unresolved_legal_question` | `pending_expert_review` | `ask` if starting-use date missing/unclear; `handoff` if >15 days elapsed (never auto-invalidates!) | `SRC-CBIC-NOTIF-05-2026-CT`, `SRC-CGST-RULES-2017-R19-PRE2026` |

## Change Note (Bug Fixed During Evaluation)
- **`GST-PRM-003`**: Initial evaluation run flagged 7 false-positive handoffs because taxpayer `gst_certificate` (`REG-06`) carried `extracted_owner_or_lessor_name = legal_name`, which differed from the warehouse landlord on the lease. Fixed `GST-PRM-003` to exclude `gst_certificate` / `form_gst_reg_06` (which identify the taxpayer, not the warehouse owner). Re-evaluation yielded **30/30 accuracy, 0 missed handoffs, 0 false positives**.
