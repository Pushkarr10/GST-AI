# GST Official Source Review Report — Milestone D0

- **Dataset Version**: `0.1.0-d0`
- **Review Date**: `2026-12-25`
- **Authoritative Scope**: [scope-and-assumptions.md](file:///c:/Users/Pushkar/Desktop/Nirmala%20Tai/docs/gst_data/scope-and-assumptions.md)
- **Registry Files**: [sources.csv](file:///c:/Users/Pushkar/Desktop/Nirmala%20Tai/data/gst/source_registry/sources.csv), [source_versions.csv](file:///c:/Users/Pushkar/Desktop/Nirmala%20Tai/data/gst/source_registry/source_versions.csv)
- **Expert Approval Status**: **0 of 21 entries are `expert_approved`.** 4 public HTML pages were downloaded & SHA-256 hashed via `scripts/fetch_gst_sources.py` (3 are client-side JS SPA shells without legal body text; 1 is the MAHAGST homepage HTML, not an amendment notification). **0 authoritative full-text Gazette/CBIC PDFs are downloaded yet.**

> [!IMPORTANT]
> **Honesty & Evidentiary Standard**: Every legal finding below comes from **search-indexed excerpts**, **not** from full downloaded Gazette/CBIC PDFs. Direct download attempts ran on `2026-12-25` via `scripts/fetch_gst_sources.py` (logged in `data/gst/manifests/fetch_attempts.json`):
> - `SRC-GSTN-ADV-686-2026`: HTTP 200 saved (`7,825` bytes, SHA-256 `60fb94c5...`), **JS SPA shell only (89 visible chars)**.
> - `SRC-GST-PORTAL-MAN-AMEND-CORE`: HTTP 200 saved (`33,174` bytes, SHA-256 `8de13754...`), **JS SPA shell only (47 visible chars)**.
> - `SRC-CGST-ACT-2017-S2` (India Code): HTTP 200 saved (`6,818` bytes, SHA-256 `8940c465...`), **JS SPA shell only (10 visible chars)**.
> - `SRC-MH-SGST-ACT-RULES` (MAHAGST): HTTP 200 saved (`143,429` bytes, SHA-256 `ae601b24...`), **landing page only, not the MGST Rules notification**.
> - `SRC-GST-PORTAL-FAQ-REG-AMEND`: **HTTP 404** at `/help/faq`.
> - CBIC (`cbic.gov.in`, `taxinformation.cbic.gov.in`) & eGazette (`egazette.gov.in`): **`SSL: CERTIFICATE_VERIFY_FAILED`** (missing Indian Govt root issuer CA in Python's cert bundle; SSL verification was intentionally NOT disabled).
> Treat every statutory and procedural interpretation as **provisional / `pending_expert_review`** until the primary PDF is manually downloaded via browser, hashed, inspected verbatim, and signed off by a qualified GST practitioner.

---

## 1. Summary of Source Registry Status

| Category | Count | Details |
| --- | ---: | --- |
| Primary official entries registered | 18 | Statutes, rules, notifications, corrigenda, CBIC instructions, GSTN advisory, forms, portal manual/FAQ, Maharashtra SGST placeholder, PIB release |
| Secondary reference entries registered | 3 | Supplied blogs (`finaccle.in`, `growthoraadvisory.com`, `razorpay.com`) — **non-authoritative**, used only to surface questions/conflicts |
| Raw files downloaded into `raw/` | **0** | Offline shell sandbox cannot fetch PDFs/JS-rendered portal pages |
| SHA-256 hashes computed | **0** | Will be populated strictly after genuine files are saved in `raw/` |
| `expert_approved` | **0** | Never auto-promoted |
| `machine_researched` | 5 | 2 primary (`NOTIF-18-2025-CT`, `INSTR-03-2025-GST`) + 3 secondary references |
| `pending_expert_review` | 13 | Primary sources needing full-text download & legal verification |
| `disputed` | 1 | Legacy GST Portal Core-Fields Amendment tutorial (`SRC-GST-PORTAL-MAN-AMEND-CORE`) |
| `superseded` | 2 | Pre-2026 Rule 19 (`SRC-CGST-RULES-2017-R19-PRE2026`), CBIC Instruction 03/2023–GST (`SRC-CBIC-INSTR-03-2023-GST`) |

---

## 2. Sources Verified via Search Metadata (Raw Full Text Still Pending Download)

No source can be marked "full text verified & hashed" in D0. Below is what official-domain search snippets confirmed vs what still must be checked verbatim in the primary document:

| `source_id` | Official Domain Surfaced | What Search Excerpts Establish (Provisional) | Gaps Requiring Primary Full Text |
| --- | --- | --- | --- |
| `SRC-CGST-ACT-2017-S28` | `cbic.gov.in` / `indiacode.nic.in` | Section 28(1) requires informing the proper officer of registration changes in prescribed form/manner/period; Section 28(2) first proviso allows prescribed particulars without officer approval; Section 28(2) second proviso mandates opportunity of being heard before rejection; Section 28(3) deems SGST/UTGST approval/rejection as CGST approval/rejection. Enforced `2017-06-22`. | Confirm any Finance Act amendments up to 2026; verify exact consolidated wording. |
| `SRC-CGST-ACT-2017-S25` | `cbic.gov.in` | Second proviso to Section 25(1) (inserted by CGST Amendment Act 2018, w.e.f. `2019-02-01`) mandates **separate registration** for an SEZ unit/developer distinct from places of business outside the SEZ in the same State/UT. | Confirm exact amendment Act/notification citation and Section 25(4)/(5) interplay. |
| `SRC-CGST-ACT-2017-S2` | `indiacode.nic.in` (ref only) | Section 2(85) defines "place of business" to include a warehouse, godown, or place storing/supplying/receiving goods or keeping books of account. | Download consolidated text including Section 2(89) ("principal place of business"). |
| `SRC-CBIC-NOTIF-18-2025-CT` | `cbic.gov.in` | Dated `2025-10-31`, effective `2025-11-01` (CGST Fourth Amendment Rules, 2025). Inserts **Rule 9A** and **Rule 14A** (optional simplified registration via Aadhaar auth for B2B monthly output tax ≤ ₹2.5 lakh; electronic grant in 3 working days; exit via `FORM GST REG-32`/`REG-33`). Updates Rule 10(1). | Download Gazette PDF; confirm exact interaction (if any) between Rule 14A and Rule 19 amendments. |
| `SRC-CBIC-INSTR-03-2025-GST` | `cbic.gov.in`, `pib.gov.in` | Dated `2025-04-17`; supersedes `Instruction No. 03/2023-GST`. Standardizes premises proof for **rented/leased** premises: (a) registered agreement + 1 ownership doc (no lessor ID allowed); (b) unregistered agreement + 1 ownership doc + copy of lessor ID proof; (c) tenant-name utility bill + agreement requires no extra lessor docs. Prohibits demanding lessor PAN, Aadhaar, or photos, and bans presumptive queries. | Download primary PDF; **verify whether it explicitly applies to `FORM GST REG-14` APoB amendments** (not just `REG-01` fresh registrations) and whether Maharashtra SGST issued mirroring guidance. |
| `SRC-CBIC-NOTIF-05-2026-CT` | `cbic.gov.in`, `taxguru.in`, `progst.in`, `lawnut.com`, etc. | Reported dated `2026-10-26` (CGST Amendment Rules, 2026), mostly effective `2026-11-01` (with phased dates reported for select refund/other rules). Reportedly **substitutes Rule 19** (making APoB auto-amended without officer approval while keeping officer approval for PPoB) and **inserts Rule 14B** (ECO warehouse in another state as PPoB; B2B monthly output tax ≤ ₹2.5 lakh; ECO consent within 7 working days). | **CRITICAL**: Official Gazette PDF not downloaded. Exact wording, provisos, effective dates per sub-rule, and exact Rule 14B/19 text must be verified directly from Gazette/CBIC before encoding rules. |
| `SRC-CBIC-CORR-GSR-1001E-2026` | `cbic.gov.in` / secondary citations | Reported technical corrigendum dated `2026-11-18` to Notification 05/2026–CT (reported relating to refund revalidation/documentation). | Download Gazette PDF to verify it does **not** alter Rule 19 or Rule 14B. |
| `SRC-CBIC-CORR-GSR-1005E-2026` | `egazette.gov.in` / secondary citations | Reported technical corrigendum dated `2026-11-25` to Notification 05/2026–CT restoring Rule 21 clauses (f) and (g) cancellation grounds. | Download Gazette PDF to verify exact text and confirm no impact on Rule 19 / Rule 14B. |
| `SRC-GSTN-ADV-686-2026` | `services.gst.gov.in` (URL known; JS page not fetched) | Reported dated `2026-11-01`. Operationalizes substituted Rule 19 for `FORM GST REG-14`: APoB and several other non-PPoB changes no longer need officer approval; online PAN/DIN/CIN validation; **mandatory 3-day OTP verification** (mobile + email) of Primary Authorised Signatory **and** one selected Promoter/Partner/Director/Karta/Trustee at `/services/otpVerification` — failure lapses the application and **no ARN is generated**. | **CRITICAL**: Save exact advisory text/PDF from the live portal URL (`read/686`) to verify every word, exception (e.g., proprietorship where PAS == proprietor), and effective date. |
| `SRC-GST-PORTAL-FAQ-REG-AMEND` | `gst.gov.in` | Excerpt confirms maximum **500** APoBs per registration, PDF/JPEG upload formats, and dynamic upload instructions based on selected *Nature of Possession of Premises*. | Download full FAQ page and record publication/update date; inspect for outdated core/non-core text. |

---

## 3. Sources Unavailable or Requiring Manual Download

All 18 primary official sources currently have `raw_file_accessed = false` and require manual download (from an internet-enabled browser) into `data/gst/legal_knowledge/raw/` followed by SHA-256 hashing and `sources.csv` update.

**Highest-priority manual downloads (blocking D1 rule finalization):**
1. **`SRC-CBIC-NOTIF-05-2026-CT`** — Notification No. 05/2026–Central Tax (official Gazette/CBIC PDF)
2. **`SRC-CBIC-CORR-GSR-1001E-2026` & `SRC-CBIC-CORR-GSR-1005E-2026`** — Both November 2026 corrigenda
3. **`SRC-GSTN-ADV-686-2026`** — Save full text/PDF from `https://services.gst.gov.in/services/advisoryandreleases/read/686`
4. **`SRC-GST-FORM-REG-14`** & **`SRC-GST-FORM-REG-01`** — Latest official forms + Part B instructions
5. **`SRC-CBIC-INSTR-03-2025-GST`** — CBIC Instruction No. 03/2025–GST (dated `2025-04-17`)
6. **`SRC-CBIC-NOTIF-18-2025-CT`** — Notification No. 18/2025–Central Tax (Rule 14A / 9A)
7. **`SRC-CGST-ACT-2017-S28`, `S25`, `S2`** — Consolidated CGST Act PDF from India Code / CBIC
8. **`SRC-MH-SGST-ACT-RULES`** — **Completely unavailable in this pass**; check `mahagst.gov.in` for Maharashtra notifications mirroring Notifications 18/2025–CT and 05/2026–CT.

---

## 4. Conflicts Between Old and New Guidance

### Conflict C-01 — APoB Approval Pathway (CRITICAL)
- **Old / Legacy Guidance** (`SRC-CGST-RULES-2017-R19-PRE2026`, `SRC-GST-PORTAL-MAN-AMEND-CORE` on `tutorial.gst.gov.in`, and older secondary guides): Classifies **Additional Place of Business (APoB)** as a **core field** requiring proper-officer verification and approval via `FORM GST REG-15` (within 15 working days, or `REG-03` notice).
- **New Guidance** (reported `SRC-CBIC-NOTIF-05-2026-CT` + `SRC-GSTN-ADV-686-2026`, w.e.f. `2026-11-01`): Substitutes Rule 19 so that adding/modifying an **APoB** (along with legal name without PAN change, partners/directors, etc.) is **system-processed / auto-amended** upon successful submission, online validations (PAN/DIN/CIN), and **3-day OTP verification** — reserving officer approval strictly for **Principal Place of Business (PPoB)** (and special categories).
- **Resolution Status**: **`disputed` / `pending_expert_review`** until raw PDFs of Notification 05/2026–CT and Advisory 686 are verified verbatim and the live GST Portal UI/tutorial is checked. Do **not** delete the legacy tutorial; preserve it in `superseded/` once downloaded.

### Conflict C-02 — Core vs Non-Core Terminology
- Secondary sites disagree on whether APoB is now called a "non-core field" or "non-PPoB field under substituted Rule 19" — even post-Nov-2026 articles mix old and new terminology.
- **Handling**: Avoid encoding ambiguous "core/non-core" labels as legal truth; reference exact statutory provision numbers once Notification 05/2026–CT is downloaded.

### Conflict C-03 — Supporting Documents for APoB vs PPoB
- Older informal claims suggest APoB updates may not always require strict premises proof, whereas current GST Portal FAQs (`SRC-GST-PORTAL-FAQ-REG-AMEND`) state documentary proof **must** be uploaded dynamically based on *Nature of Possession of Premises* (PDF/JPEG).
- Meanwhile, `CBIC Instruction No. 03/2025-GST` explicitly lists documents for rented/leased **Principal Place of Business** and prohibits extraneous lessor demands — its exact applicability to `REG-14` APoB additions needs confirmation.

### Conflict C-04 — Officer-Approval Timeline vs Taxpayer 15-Day Filing Timeline vs 3-Day OTP Window
- Sources frequently blur three distinct clocks:
  1. **15 days** (`Rule 19(1)`): taxpayer deadline to *intimate/apply* in `REG-14` after a change occurs.
  2. **3 days** (reported `GSTN Advisory 686`): window after submission to finish mandatory dual OTP verification before the application lapses with **no ARN**.
  3. **15 working days / 15 days** (old vs reported new `Rule 19`): proper-officer timeline to act on **PPoB** amendments (before deemed approval).
- These must be modelled separately in D1 once primary texts confirm exact wording (calendar days vs working days!).

---

## 5. Deep-Dive on Focus Topics

1. **15-Day Amendment Timeline & Triggering Event (`pending_expert_review`)**
   - Baseline Rule 19(1) requires filing `FORM GST REG-14` within **15 days** of the change.
   - **Unresolved**: What legally starts the 15-day clock for a new warehouse — execution date of the lease/rent agreement, date possession is handed over, lease start date (especially if future-dated!), or actual date goods/business operations commence at the warehouse?
   - **Policy for D1**: Any apparently late case triggers `handoff` for practitioner review — never auto-declared legally invalid.

2. **Current APoB Amendment Procedure (`pending_expert_review`)**
   - Confirm exact portal navigation (`Services > Registration > ...`) after Nov 2026 rollout, whether `Have Additional Places of Business` toggle prerequisite still applies, whether a pending amendment blocks a second `REG-14`, and whether any geo-mapping/latitude-longitude prompt is mandatory.

3. **Reported Three-Day OTP Verification Process (`pending_expert_review`)**
   - Reported in Advisory 686: mobile + email OTP verification within **3 days** for (1) Primary Authorised Signatory and (2) one selected Promoter/Partner/Director/Karta/Trustee at `https://services.gst.gov.in/services/otpVerification`. Failure means no ARN is generated.
   - **Unresolved**: How does this behave for a **sole proprietorship** where PAS and proprietor are the same person? Are the 3 days calendar days or working days? Is there any extension/re-filing penalty?

4. **Documents Required for Owned, Leased, Consent-Based, and Coworking Premises (`pending_expert_review`)**
   - **Owned**: Sale deed / property tax receipt / municipal Khata / electricity bill (confirm exact Maharashtra municipal/7-12/MIDC documents accepted on portal).
   - **Registered lease**: Registered lease/rent agreement + one ownership doc (under Instruction 03/2025–GST, lessor ID proof must **not** be demanded; confirm applicability to APoB/`REG-14`!).
   - **Unregistered lease**: Lease/rent agreement + one ownership doc + lessor ID proof copy (confirm whether Maharashtra stamp/registration law affects enforceability of >11-month leases).
   - **Tenant-name utility bill**: Utility bill in applicant's name + rent agreement (verify whether no extra lessor docs apply to APoB).
   - **Consent / shared premises**: Consent letter / NOC from owner + owner's ownership proof (electricity bill / property tax receipt / municipal doc). Confirm whether notarization or stamp paper is required or merely officer-preferred.
   - **Coworking / virtual office**: Service/licence agreement + underlying owner/operator proof + NOC (high scrutiny risk; confirm whether handoff is warranted when ownership chain is multi-tier).

5. **Rule 14A, Rule 14B, SEZ & Special Registration Cases**
   - **Rule 14A** (`Notification 18/2025-CT`, w.e.f. `2025-11-01`): Optional fast-track registration for B2B monthly output tax ≤ ₹2.5L; exit via `REG-32`. Verify whether adding a warehouse under an existing Rule 14A GSTIN has special conditions. **Initial scope: detect & `handoff`.**
   - **Rule 14B** (`Notification 05/2026-CT`, w.e.f. `2026-11-01`): Interstate ECO-warehouse registration (no physical presence, B2B monthly output tax ≤ ₹2.5L, ECO consent within 7 working days). Distinct from same-state APoB addition. **Initial scope: detect & `handoff`.**
   - **SEZ** (`Section 25(1)` second proviso): Separate registration mandatory even inside the same State/UT. **Initial scope: detect & `handoff`.**
   - **Other special regimes** (composition, CTP, NRTP, ISD, TDS/TCS, OIDAR, UIN): **Initial scope: detect & `handoff`.**

---

## 6. Unresolved Legal Questions (Summary Checklist)

| ID | Open Question | Blocking Milestone |
| --- | --- | --- |
| `LQ-01` | What is the exact verbatim text of substituted Rule 19 (including all provisos and effective dates) in Notification No. 05/2026–CT? | D1 rule finalization |
| `LQ-02` | Do corrigenda `G.S.R. 1001(E)` or `G.S.R. 1005(E)` touch any part of Rule 19, Rule 14B, or REG-14? | D1 rule finalization |
| `LQ-03` | Does the 15-day `REG-14` deadline run from agreement execution, lease start date, possession handover, or actual use commencement? | D1 timing rule |
| `LQ-04` | Is there any legal/penalty nuance for late `REG-14` filing (e.g., general penalty u/s 125 vs practical portal acceptance)? | D1 timing rule |
| `LQ-05` | Under Advisory 686, are the "3 days" calendar or working days, and how does dual OTP work for sole proprietorships? | D3 mock draft / D1 pathway text |
| `LQ-06` | Does CBIC Instruction No. 03/2025–GST apply directly to `FORM GST REG-14` APoB additions, not only fresh `REG-01` registrations? | D1 document matrix |
| `LQ-07` | What Maharashtra-specific ownership documents (e.g., MIDC allotment letter, 7/12 extract, Index II, Gram Panchayat Namuna 8) are valid on the portal? | D1 document matrix |
| `LQ-08` | Has Maharashtra State GST issued matching MGST Rules notifications for `18/2025-CT` and `05/2026-CT`? | D1 rule finalization |
| `LQ-09` | Do Rule 14A registrations have any restriction on adding an APoB or triggering re-verification? | D1 escalation rule |
| `LQ-10` | Are multi-tier coworking/sub-lease agreements accepted for a manufacturing MSME warehouse APoB, or should they trigger automatic handoff? | D1 document matrix & rules |

---

## 7. Provisional Guidance Safety Matrix

| Topic | Safe to Use Provisionally (with `pending_expert_review` badge)? | Must Remain Blocked from Hardcoded Legal Claims? |
| --- | --- | --- |
| Same-state warehouse = APoB; different state = fresh registration | Yes (core CGST Act Section 2(85) & Section 25 framework) | — |
| SEZ unit requires separate registration | Yes (Section 25(1) second proviso) | — |
| Special regimes (Rule 14A, 14B, composition, CTP, etc.) -> `handoff` | Yes (conservative safety boundary) | Detailed eligibility/approval advice for those regimes |
| Never infer State solely from PIN code | Yes (engineering/data-integrity rule) | — |
| APoB auto-amendment (no officer approval) & 3-day dual OTP | **No — provisional research note only** | Must NOT be stated as `expert_approved` until raw Gazette/Advisory 686 verified |
| Exact 15-day trigger date & late-filing penalty consequence | **No — flag for `handoff`** | Must NOT auto-declare late filing legally invalid |
| Exact mandatory document matrix per possession type | **No — research hypothesis only** | Must NOT reject user documents as legally invalid without expert sign-off |

---

## 8. Explicit Compliance Notes

- Secondary blogs (`finaccle.in`, `growthoraadvisory.com`, `razorpay.com`) are tracked solely in `sources.csv` with `source_tier = secondary_non_authoritative` and **must never** be ingested into the official legal RAG corpus.
- No deterministic GST rules, schemas, database changes, RAG changes, or synthetic cases were created in Milestone D0.
