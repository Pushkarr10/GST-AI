"""Download genuinely accessible official GST primary sources and compute SHA-256 hashes.

Strict integrity rules:
- Never fabricate documents, excerpts, or hashes.
- Reject empty responses, HTML error pages, or obvious bot/challenge pages.
- Record every download attempt (success, HTTP status, content type, blocker) truthfully.
- Write downloaded raw files strictly into `data/gst/legal_knowledge/raw/` without overwriting
  existing immutable files.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from pathlib import Path

import httpx

REPO_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = REPO_ROOT / "data" / "gst" / "legal_knowledge" / "raw"
REPORT_PATH = REPO_ROOT / "data" / "gst" / "manifests" / "fetch_attempts.json"

TARGETS: list[dict[str, str]] = [
    {
        "source_id": "SRC-GSTN-ADV-686-2026",
        "filename": "SRC-GSTN-ADV-686-2026.html",
        "url": "https://services.gst.gov.in/services/advisoryandreleases/read/686",
        "kind": "html",
    },
    {
        "source_id": "SRC-GST-PORTAL-MAN-AMEND-CORE",
        "filename": "SRC-GST-PORTAL-MAN-AMEND-CORE.html",
        "url": "https://tutorial.gst.gov.in/userguide/registration/index.htm",
        "kind": "html",
    },
    {
        "source_id": "SRC-GST-PORTAL-FAQ-REG-AMEND",
        "filename": "SRC-GST-PORTAL-FAQ-REG-AMEND.html",
        "url": "https://www.gst.gov.in/help/faq",
        "kind": "html",
    },
    {
        "source_id": "SRC-CGST-ACT-2017-S2",
        "filename": "SRC-CGST-ACT-2017-indiacode.html",
        "url": "https://www.indiacode.nic.in/handle/123456789/15689",
        "kind": "html",
    },
    {
        "source_id": "SRC-CGST-RULES-2017-R8-R10",
        "filename": "SRC-CGST-RULES-2017-cbic.html",
        "url": "https://www.cbic.gov.in/entities/cbic-content-mst/MjE0MjE%3D",
        "kind": "html",
    },
    {
        "source_id": "SRC-CGST-ACT-2017-S25",
        "filename": "SRC-CGST-ACT-2017-cbic.html",
        "url": "https://www.cbic.gov.in/entities/cbic-content-mst/MjE0MjA%3D",
        "kind": "html",
    },
    {
        "source_id": "SRC-CBIC-TAXINFO-HOME",
        "filename": "SRC-CBIC-TAXINFO-API-check.json",
        "url": "https://taxinformation.cbic.gov.in/",
        "kind": "html",
    },
    {
        "source_id": "SRC-EGAZETTE-CHECK",
        "filename": "SRC-EGAZETTE-check.html",
        "url": "https://egazette.gov.in/",
        "kind": "html",
    },
    {
        "source_id": "SRC-MH-SGST-ACT-RULES",
        "filename": "SRC-MH-SGST-mahagst.html",
        "url": "https://mahagst.gov.in/en",
        "kind": "html",
    },
]

CHALLENGE_MARKERS = (
    "captcha",
    "cf-browser-verification",
    "just a moment...",
    "access denied",
    "verify you are human",
    "enable javascript and cookies",
)


def is_valid_payload(content: bytes, content_type: str, kind: str) -> tuple[bool, str]:
    if not content or len(content) < 200:
        return False, f"payload_too_small ({len(content)} bytes)"
    if kind == "pdf":
        if not content.startswith(b"%PDF"):
            return False, f"not_pdf_magic_bytes (content_type={content_type})"
        return True, "ok_pdf"
    text_sample = content[:8192].decode("utf-8", errors="ignore").lower()
    for marker in CHALLENGE_MARKERS:
        if marker in text_sample:
            return False, f"challenge_or_denied_marker:{marker}"
    return True, "ok_html"


def main() -> None:
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    results: list[dict[str, object]] = []
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept": "text/html,application/xhtml+xml,application/pdf,*/*;q=0.8",
    }

    with httpx.Client(timeout=20.0, follow_redirects=True, headers=headers) as client:
        for target in TARGETS:
            sid = target["source_id"]
            url = target["url"]
            dest = RAW_DIR / target["filename"]
            entry: dict[str, object] = {
                "source_id": sid,
                "url": url,
                "attempted_at": datetime.now(UTC).isoformat(),
                "saved": False,
            }
            if dest.exists():
                raw = dest.read_bytes()
                entry["saved"] = True
                entry["local_path"] = str(dest.relative_to(REPO_ROOT)).replace("\\", "/")
                entry["bytes"] = len(raw)
                entry["sha256"] = hashlib.sha256(raw).hexdigest()
                entry["note"] = "already_existed_not_overwritten"
                results.append(entry)
                continue
            try:
                resp = client.get(url)
                ctype = resp.headers.get("content-type", "")
                entry["http_status"] = resp.status_code
                entry["final_url"] = str(resp.url)
                entry["content_type"] = ctype
                if resp.status_code != 200:
                    entry["reason"] = f"http_status_{resp.status_code}"
                    results.append(entry)
                    continue
                ok, reason = is_valid_payload(resp.content, ctype, target["kind"])
                entry["validation"] = reason
                if not ok:
                    entry["reason"] = reason
                    results.append(entry)
                    continue
                # Do not save generic SPA shells for JS-only portals without useful text
                if sid in {"SRC-CBIC-TAXINFO-HOME", "SRC-EGAZETTE-CHECK"}:
                    entry["bytes"] = len(resp.content)
                    entry["note"] = "portal_reachability_check_only_not_saved_as_legal_source"
                    results.append(entry)
                    continue
                dest.write_bytes(resp.content)
                entry["saved"] = True
                entry["local_path"] = str(dest.relative_to(REPO_ROOT)).replace("\\", "/")
                entry["bytes"] = len(resp.content)
                entry["sha256"] = hashlib.sha256(resp.content).hexdigest()
            except Exception as exc:
                entry["reason"] = f"{type(exc).__name__}: {exc}"
            results.append(entry)

    REPORT_PATH.write_text(json.dumps({"attempts": results}, indent=2), encoding="utf-8")
    saved_count = sum(1 for r in results if r.get("saved"))
    print(f"Fetch completed: {saved_count}/{len(results)} saved. Log: {REPORT_PATH}")
    for r in results:
        print(
            f"  - {r['source_id']}: saved={r['saved']} "
            f"status={r.get('http_status')} reason={r.get('reason', r.get('validation', r.get('note')))}"
        )


if __name__ == "__main__":
    main()
