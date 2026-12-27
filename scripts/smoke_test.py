"""Standalone end-to-end smoke test exercising all 12 foundational steps.

Uses an isolated temp SQLite database + temp storage root so it requires NO paid
API keys and NO running PostgreSQL server, while testing real FastAPI routing,
PyMuPDF PDF extraction, chunking, embedding, hybrid retrieval, citations,
conversation persistence, and full persistence across app restarts.
"""

from __future__ import annotations

import json
import sys
import tempfile
from pathlib import Path

import pymupdf
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))

from app.config import Settings  # noqa: E402
from app.main import create_app  # noqa: E402


def _make_sample_pdf(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        db_path = tmp_path / "smoke.db"
        storage_root = tmp_path / "storage"
        cfg = Settings(
            app_env="testing",
            database_url=f"sqlite:///{db_path.as_posix()}",
            storage_root=storage_root,
            domain_packs_dir=ROOT / "domain_packs",
            enabled_domain_packs=["gst"],
            llm_provider="mock",
            embedding_provider="mock",
            embedding_dimension=384,
            log_json=False,
        )

        # App instance #1
        app1 = create_app(cfg)
        with TestClient(app1) as client:
            # 1. Create fictional organization
            org = client.post(
                "/api/v1/organizations",
                json={"name": "Sahyadri Precision Works", "slug": "sahyadri-precision"},
            )
            assert org.status_code == 201, org.text
            org_id = org.json()["id"]

            # 2. Create generic compliance case
            case = client.post(
                "/api/v1/cases",
                json={
                    "organization_id": org_id,
                    "domain": "generic_compliance",
                    "title": "Warehouse Compliance Readiness Check",
                },
            )
            assert case.status_code == 201, case.text
            case_id = case.json()["id"]

            # 3-7. Upload sample PDF -> extract text -> chunk -> embed -> store
            pdf_bytes = _make_sample_pdf(
                "Warehouse Lease Summary\n\n"
                "Premises located at Plot 42, MIDC Bhosari, Pune 411026, Maharashtra.\n"
                "Monthly rent is INR 45000 payable before the 5th day of each month.\n"
                "Lease duration is 36 months with electricity bill provided separately."
            )
            upload = client.post(
                "/api/v1/documents/upload",
                files={"file": ("lease_summary.pdf", pdf_bytes, "application/pdf")},
                data={
                    "organization_id": org_id,
                    "domain": "generic_compliance",
                    "case_id": case_id,
                    "create_chunks": "true",
                },
            )
            assert upload.status_code == 201, upload.text
            doc_id = upload.json()["id"]
            assert upload.json()["processing_status"] == "processed"
            assert "MIDC Bhosari" in upload.json()["extracted_text"]

            # 8. Ingest into knowledge base from the uploaded document
            ingest = client.post(
                "/api/v1/knowledge/ingest",
                json={
                    "domain": "generic_compliance",
                    "organization_id": org_id,
                    "title": "Lease Summary Evidence",
                    "source_document_id": doc_id,
                    "jurisdiction": "IN-MH",
                    "source_authority": "uploaded_lease",
                    "version": "1.0",
                },
            )
            assert ingest.status_code == 201, ingest.text
            assert ingest.json()["chunks_indexed"] >= 1

            # Create conversation
            conv = client.post(
                f"/api/v1/conversations?organization_id={org_id}",
                json={"case_id": case_id, "title": "Intake Q&A", "language": "en"},
            )
            assert conv.status_code == 201, conv.text
            conv_id = conv.json()["id"]

            # 9-11. Search, return response with citations, persist conversation history
            answer = client.post(
                "/api/v1/rag/answer",
                json={
                    "query": "Where is the warehouse located and what is the monthly rent?",
                    "domain": "generic_compliance",
                    "organization_id": org_id,
                    "jurisdiction": "IN-MH",
                    "case_id": case_id,
                    "conversation_id": conv_id,
                    "record_interaction": True,
                },
            )
            assert answer.status_code == 200, answer.text
            ans_body = answer.json()
            assert ans_body["insufficient_evidence"] is False
            assert ans_body["is_mock"] is True
            assert len(ans_body["citations"]) >= 1
            assert "MIDC Bhosari" in ans_body["citations"][0]["excerpt"]

        # 12. Simulate full application restart & retrieve persisted case
        app2 = create_app(cfg)
        with TestClient(app2) as client2:
            resumed = client2.get(f"/api/v1/cases/{case_id}/resume?organization_id={org_id}")
            assert resumed.status_code == 200, resumed.text
            snap = resumed.json()
            assert len(snap["documents"]) == 1
            assert len(snap["conversations"]) == 1
            assert len(snap["citations"]) >= 1
            assert snap["workflow_state"]["current_state"] == "intake"

            msgs = client2.get(f"/api/v1/conversations/{conv_id}/messages?organization_id={org_id}")
            assert msgs.status_code == 200, msgs.text
            assert len(msgs.json()) == 2

            print(
                json.dumps(
                    {
                        "smoke_test": "PASSED",
                        "db_mode": "sqlite_offline_fallback",
                        "llm_is_mock": ans_body["is_mock"],
                        "embedding_provider": cfg.embedding_provider,
                        "documents_persisted": len(snap["documents"]),
                        "citations_persisted": len(snap["citations"]),
                        "messages_persisted": len(msgs.json()),
                        "top_citation_source": ans_body["citations"][0]["source_title"],
                    },
                    indent=2,
                )
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
