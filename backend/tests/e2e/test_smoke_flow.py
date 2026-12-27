"""End-to-end smoke test covering all 12 required steps + restart persistence + org isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from tests.conftest import make_pdf_bytes


@pytest.mark.e2e
def test_full_end_to_end_smoke_flow_and_restart_persistence(test_settings: Settings) -> None:
    app1 = create_app(test_settings)
    with TestClient(app1) as client:
        # Health & readiness
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json()["status"] == "healthy"
        assert "X-Request-Id" in health.headers

        # 1. Fictional organization
        org_resp = client.post(
            "/api/v1/organizations",
            json={"name": "Deccan Fab Works", "slug": "deccan-fab-works"},
        )
        assert org_resp.status_code == 201
        org_id = org_resp.json()["id"]

        # Second org for isolation check
        org2_id = client.post(
            "/api/v1/organizations",
            json={"name": "Other Org", "slug": "other-org"},
        ).json()["id"]

        # 2. Generic compliance case
        case_resp = client.post(
            "/api/v1/cases",
            json={
                "organization_id": org_id,
                "domain": "generic_compliance",
                "title": "MSME Annual Compliance Check",
            },
        )
        assert case_resp.status_code == 201
        case_id = case_resp.json()["id"]

        # Cross-org isolation check
        denied = client.get(f"/api/v1/cases/{case_id}?organization_id={org2_id}")
        assert denied.status_code == 404

        # Workflow invalid transition blocked explicitly
        bad_tx = client.post(
            f"/api/v1/workflows/{case_id}/transition?organization_id={org_id}",
            json={"event": "complete_case"},
        )
        assert bad_tx.status_code == 409

        # Valid transition persists
        good_tx = client.post(
            f"/api/v1/workflows/{case_id}/transition?organization_id={org_id}",
            json={"event": "start_document_collection"},
        )
        assert good_tx.status_code == 200
        assert good_tx.json()["current_state"] == "collecting_documents"

        # 3-7. Upload sample PDF -> extract -> chunk -> embed -> store
        pdf_bytes = make_pdf_bytes(
            [
                "Industrial Warehouse Lease Agreement\n\n"
                "Property: Unit 7, Chinchwad MIDC, Pune 411019, Maharashtra.\n"
                "Annual rent: INR 600000. Security deposit: INR 150000."
            ]
        )
        upload = client.post(
            "/api/v1/documents/upload",
            files={"file": ("chinchwad_lease.pdf", pdf_bytes, "application/pdf")},
            data={
                "organization_id": org_id,
                "domain": "generic_compliance",
                "case_id": case_id,
                "create_chunks": "true",
            },
        )
        assert upload.status_code == 201, upload.text
        doc_id = upload.json()["id"]
        assert "Chinchwad MIDC" in upload.json()["extracted_text"]

        # Ingest into knowledge base
        ingest = client.post(
            "/api/v1/knowledge/ingest",
            json={
                "domain": "generic_compliance",
                "organization_id": org_id,
                "title": "Chinchwad Lease Evidence",
                "source_document_id": doc_id,
                "jurisdiction": "IN-MH",
                "version": "1.0",
            },
        )
        assert ingest.status_code == 201, ingest.text
        assert ingest.json()["chunks_indexed"] >= 1

        # Create conversation
        conv_id = client.post(
            f"/api/v1/conversations?organization_id={org_id}",
            json={"case_id": case_id, "language": "en"},
        ).json()["id"]

        # 8-11. Hybrid search + grounded answer with citations + conversation persistence
        ans = client.post(
            "/api/v1/rag/answer",
            json={
                "query": "What is the security deposit and warehouse address in Chinchwad?",
                "domain": "generic_compliance",
                "organization_id": org_id,
                "jurisdiction": "IN-MH",
                "case_id": case_id,
                "conversation_id": conv_id,
                "record_interaction": True,
            },
        )
        assert ans.status_code == 200, ans.text
        body = ans.json()
        assert body["insufficient_evidence"] is False
        assert body["is_mock"] is True
        assert "NO REAL LLM INFERENCE" in body["answer"]
        assert len(body["citations"]) >= 1
        assert body["citations"][0]["source_title"] == "Chinchwad Lease Evidence"

        # Insufficient evidence when querying unrelated domain
        empty_ans = client.post(
            "/api/v1/rag/answer",
            json={
                "query": "security deposit",
                "domain": "unrelated_domain",
                "organization_id": org_id,
            },
        )
        assert empty_ans.status_code == 200
        assert empty_ans.json()["insufficient_evidence"] is True
        assert empty_ans.json()["citations"] == []

        # Voice endpoints respond cleanly in mock mode
        stt_resp = client.post(
            "/api/v1/voice/stt/transcribe",
            files={"file": ("clip.wav", b"RIFF0000WAVE", "audio/wav")},
            data={"language_hint": "mr"},
        )
        assert stt_resp.status_code == 200
        assert stt_resp.json()["provider"]["is_mock"] is True

        tts_resp = client.post(
            "/api/v1/voice/tts/synthesize",
            json={"text": "नमस्कार", "language": "mr"},
        )
        assert tts_resp.status_code == 200
        assert tts_resp.json()["provider"]["is_mock"] is True

    # 12. Simulate complete application restart and confirm persistence
    app2 = create_app(test_settings)
    with TestClient(app2) as client2:
        snap = client2.get(f"/api/v1/cases/{case_id}/resume?organization_id={org_id}")
        assert snap.status_code == 200
        data = snap.json()
        assert data["workflow_state"]["current_state"] == "collecting_documents"
        assert len(data["documents"]) == 1
        assert len(data["conversations"]) == 1
        assert len(data["citations"]) >= 1
        assert len(data["audit_events"]) >= 2

        msgs = client2.get(f"/api/v1/conversations/{conv_id}/messages?organization_id={org_id}")
        assert msgs.status_code == 200
        assert len(msgs.json()) == 2
        assert msgs.json()[1]["is_mock"] is True
