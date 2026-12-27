# GST Domain — Frozen Initial Scope and Assumptions

- **Document Status**: Frozen for Milestone D0 (authoritative scope reference for all subsequent GST milestones)
- **Domain**: Indian GST Registration Compliance (`domain_id: gst`)
- **Dataset Version**: `0.1.0-d0`
- **Last Updated**: `2026-12-25`
- **Approval Status**: Scope frozen by project lead; legal assumptions remain `pending_expert_review` (zero assumptions are `expert_approved`)

---

## 1. Authoritative Initial Use Case

A fictional Indian manufacturing Micro, Small and Medium Enterprise (MSME) already holds **one active, regular GST registration in Maharashtra** (State code `27`).

The business intends to add **one new warehouse in Maharashtra** as an **Additional Place of Business (APoB)** under its existing registration.

The business owner may communicate in:
- English
- Marathi
- Marathi–English mixed (code-switched) language

The business owner may provide facts via typed input (and later, voice transcripts in Milestone D4) plus uploaded supporting documents, such as:
- Existing GST registration certificate (`FORM GST REG-06`)
- Lease or rent agreement (registered or unregistered)
- Electricity bill (or other utility/property record)
- Property ownership evidence (e.g., sale deed, property tax receipt, municipal record)
- Consent letter / NOC (where applicable)
- Lessor identity proof (only where specifically applicable under current CBIC instructions)

Uploaded documents and spoken statements may contain incomplete, inconsistent, or differently formatted addresses.

---

## 2. In-Scope Boundaries (Frozen)

| Dimension | Frozen Scope |
| --- | --- |
| Existing registrations | Exactly **one** existing GST registration |
| Taxpayer type | **Regular** taxpayer registration only |
| Registration status | **Active** only |
| Existing jurisdiction | **Maharashtra** (`IN-MH`, GSTIN state prefix `27`) |
| Proposed change | Addition of **one** new warehouse as an **Additional Place of Business (APoB)** |
| Warehouse jurisdiction | **Maharashtra** (`IN-MH`) — independently verified by state, district, taluka, and address, **not** inferred solely from PIN code |
| Input modes (priority order) | Typed conversation + uploaded documents first; voice/speech deferred to Milestone D4 |
| Languages | English, Marathi, Marathi–English code-switched |
| Decision mechanism | Deterministic, explainable rule engine (`pass` / `handoff` / `ask`) backed by traceable legal citations |
| Final outputs | (A) **GST Review Pack** with mock amendment draft; (B) **Human Handoff Pack** |
| Output safety label | Every generated application/form output MUST visibly state: **`MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION`** |
| Structural placement | Python code under `domain_packs/gst/`; data, source registry, and manifests under `data/gst/`; empty `gst-data/` left untouched |

---

## 3. Explicitly Excluded Scenarios (Out of Scope / Handoff)

Do **not** silently process, auto-approve, or expand workflows to cover the following. Detect them and trigger `handoff` (or refuse out-of-scope automation):

### 3.1 Excluded Registration Categories & Special Regimes
- Inactive, suspended, cancelled, or provisional GST registrations
- Composition Scheme taxpayers
- Casual Taxable Persons (CTP)
- Non-Resident Taxable Persons (NRTP)
- Input Service Distributors (ISD)
- TDS / TCS deductor/collector registrations
- OIDAR suppliers and UIN holders
- **SEZ Units and SEZ Developers** (separate registration mandatory under the second proviso to Section 25(1) of the CGST Act, 2017)
- **Rule 14A** optional simplified registrations (inserted by Notification No. 18/2025–Central Tax; B2B monthly output tax liability ≤ ₹2.5 lakh) — requires verification of whether any amendment rule difference applies before supporting
- **Rule 14B** simplified e-commerce warehouse registrations (reported inserted by Notification No. 05/2026–Central Tax; ECO warehouse as PPoB in another state, B2B monthly output tax ≤ ₹2.5 lakh) — distinct pathway requiring fresh registration under `FORM GST REG-01`, not same-state APoB addition

### 3.2 Excluded Operational Scenarios
- Interstate warehouse additions (e.g., Goa or any state/UT other than Maharashtra — requires separate state registration, not APoB amendment)
- Changes to or replacement of the **Principal Place of Business (PPoB)** (must not be confused with adding an APoB; different approval pathway under Rule 19)
- Multiple warehouses added in a single workflow run
- Adding a location already listed as the PPoB or an existing APoB
- Changes involving legal constitution / PAN change (requires fresh registration, not `REG-14`)
- Real-time GST Portal submission, filing, API integration, or OTP execution
- Automatic/autonomous legal certification or professional sign-off
- Payment processing, tax computation, return filing, or refund workflows
- Non-GST compliance domains (deferred to future domain packs)
- Public cloud deployment, AWS dependencies, Redis/Kafka/Kubernetes, or database migration to Supabase

---

## 4. System Responsibilities vs Human Handoff Boundaries

### 4.1 System Responsibilities
1. Extract structured facts from conversation and uploaded documents while preserving **raw values**, **source provenance** (document name + page, or conversation turn), **confidence**, and **verification status**.
2. Never silently merge conflicting facts or overwrite raw values with normalized values.
3. Compare addresses field-by-field (`match`, `spelling_variant`, `missing`, `conflict`) without auto-correcting plot numbers, survey/Gat numbers, PIN codes, or assuming distinct localities are equivalent.
4. Retrieve only current, non-superseded, jurisdiction-matched, domain-matched official guidance for default queries (preserving historical retrieval only when explicitly requested for an earlier effective date).
5. Evaluate ordered deterministic rules without delegating legal authority to an LLM.
6. Generate structured template-driven **Review Packs** (mock only) and **Human Handoff Packs** with full traceability back to facts, rules, and legal source versions.
7. Never submit anything to the GST Portal or claim legal certification.

### 4.2 Mandatory Human Handoff Boundaries
Trigger human handoff (`handoff`) rather than guessing or proceeding when any of the following occur:
- Registration is not active or not a regular taxpayer registration.
- Special registration regime detected (SEZ, Rule 14A, Rule 14B, composition, ISD, CTP, NRTP, TDS/TCS, UIN, etc.).
- GSTIN does not start with state code `27` (Maharashtra) or warehouse is located outside Maharashtra.
- Proposed address appears to replace the PPoB or duplicates an already-listed place of business.
- Conflicting ownership/lessor identity, expired lease, or irreconcilable conflict across documents or between spoken input and documents.
- Unclear legal status, disputed source interpretation, or potentially exceeded statutory amendment timeline (must hand off for practitioner review — never auto-declare an application legally invalid).
- Missing or ambiguous evidence that cannot be resolved via follow-up questions (`ask`).

---

## 5. Mock-Only Output Restrictions

- The system **must never** submit, transmit, or initiate filings on `gst.gov.in` or any GSP/ASP API.
- The system **must never** generate fake ARNs, fake OTP verification receipts, or fake `FORM GST REG-15` amendment orders.
- Every mock form or application draft output must visibly display:
  > **MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION**
- Synthetic taxpayer data (GSTINs, names, addresses, documents) must be clearly marked fictional test data and must never use real taxpayer credentials or private documents.

---

## 6. Assumptions Requiring Legal Verification (Do Not Treat as Approved Rules Yet)

All items below are **`pending_expert_review`** and **must not** be converted into approved legal conclusions until verified against primary Gazette/CBIC PDFs and reviewed by a qualified GST practitioner:

| ID | Assumption / Working Hypothesis | Current Status | Verification Needed |
| --- | --- | --- | --- |
| `ASM-01` | Substituted Rule 19 (reported in Notification No. 05/2026–Central Tax, effective 1 Nov 2026) makes APoB additions auto-amended on submission + online/OTP validation without officer approval, while keeping officer approval for PPoB. | `pending_expert_review` | Obtain primary Gazette PDF of Notification No. 05/2026–Central Tax + corrigenda (`G.S.R. 1001(E)`, `G.S.R. 1005(E)`) and full text of GSTN Advisory No. 686. |
| `ASM-02` | The 15-day deadline under Rule 19(1) applies to adding a same-state warehouse as an APoB via `FORM GST REG-14`. | `pending_expert_review` | Verify exact text of substituted Rule 19(1) and confirm triggering event (lease execution date vs possession date vs actual commencement of storage/business use). |
| `ASM-03` | Mandatory 3-day OTP verification applies to both Primary Authorised Signatory and one selected Promoter/Partner/Director/Karta/Trustee for APoB amendments, failing which no ARN is generated. | `pending_expert_review` | Download and verify full text of GSTN Advisory No. 686 (`read/686`) and whether exact OTP rules differ for proprietorships vs companies/LLPs. |
| `ASM-04` | CBIC Instruction No. 03/2025–GST (17 Apr 2025) document-proof principles for rented/leased premises (registered lease vs unregistered lease + lessor ID, prohibition on demanding lessor PAN/Aadhaar/photos) apply equally to APoB additions in `FORM GST REG-14`. | `pending_expert_review` | Download primary PDF of Instruction No. 03/2025–GST and verify whether it covers amendments (`REG-14`) or only fresh registrations (`REG-01`), and verify Maharashtra State GST alignment. |
| `ASM-05` | Document requirements differ by possession type (`owned`, `registered_lease`, `unregistered_lease`, `consent`, `coworking`). | `pending_expert_review` | Verify statutory requirements vs dynamic GST portal upload prompts vs useful supporting evidence for each possession type. |
| `ASM-06` | Late filing beyond 15 days triggers practitioner review (`handoff`) rather than automatic legal invalidity. | `pending_expert_review` | Confirm penalty/condonation provisions under CGST Act / Maharashtra SGST Act for delayed `REG-14` intimation. |
| `ASM-07` | Existing Maharashtra regular taxpayer registrations are unaffected by Rule 14A/14B unless the taxpayer specifically opted into Rule 14A (`REG-01` option) or obtained a Rule 14B registration. | `pending_expert_review` | Verify primary texts of Notification No. 18/2025–Central Tax (Rule 14A) and Notification No. 05/2026–Central Tax (Rule 14B) for any special amendment rules on Rule 14A/14B registrations. |
| `ASM-08` | Maharashtra SGST Act/Rules mirror CGST Act Section 28 and CGST Rules Rule 19 seamlessly for deemed approval/rejection under Section 28(3). | `pending_expert_review` | Confirm corresponding Maharashtra GST amendment notification(s) and effective dates. |
| `ASM-09` | Older GST Portal tutorials stating APoB requires officer approval (core field) or suggesting minimal/no documents are superseded by post-Nov-2026 rules and current portal upload instructions. | `pending_expert_review` | Preserve historical portal manuals in `data/gst/legal_knowledge/superseded/` once downloaded and verify exact superseded passages. |

---

## 7. Repository Convention Decisions (Frozen in D0)

1. GST Python implementation lives under **`domain_packs/gst/`** (existing Layer B convention; no `backend/app/domains/gst/` folder).
2. GST datasets, source registry, legal knowledge corpus, synthetic cases, evaluation datasets, and manifests live under **`data/gst/`**.
3. The pre-existing empty **`gst-data/`** directory is left untouched pending explicit later cleanup decision.
