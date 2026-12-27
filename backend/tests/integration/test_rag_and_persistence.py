"""Integration tests: Alembic migrations, uploads, RAG, dimension guards, conflicts, domains."""

from __future__ import annotations

import subprocess
import sys
import uuid
from datetime import date
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel

from app.ai.extraction import FactCandidate, StructuredExtractionService
from app.ai.llm import LLMService
from app.config import Settings
from app.core.exceptions import EmbeddingDimensionMismatchError
from app.core.interfaces import (
    ChunkIndexRecord,
    DomainManifest,
    RetrievalFilters,
    WorkflowDefinition,
    WorkflowTransition,
)
from app.core.schemas import FactStatus, SourceType
from app.domain_registry import DomainPackRegistry
from app.infrastructure.database import (
    KnowledgeSource,
    SQLAlchemyVectorStore,
    build_engine,
    create_session_factory,
    init_sqlite_schema,
    unit_of_work,
)
from app.infrastructure.providers import MockEmbeddingProvider, MockLLMProvider
from app.rag.indexing import EmbeddingIndexer
from tests.conftest import REPO_ROOT, make_docx_bytes, make_pdf_bytes, make_png_bytes


@pytest.mark.integration
def test_alembic_migration_upgrade_head_on_fresh_sqlite(tmp_path: Path) -> None:
    db_file = tmp_path / "migrated.db"
    env = {"DATABASE_URL": f"sqlite:///{db_file.as_posix()}"}
    import os

    full_env = {**os.environ, **env}
    proc = subprocess.run(
        [sys.executable, "-m", "alembic", "upgrade", "head"],
        cwd=str(REPO_ROOT / "backend"),
        env=full_env,
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Alembic failed: {proc.stderr}"
    assert db_file.exists()


@pytest.mark.integration
def test_document_upload_pdf_docx_txt_and_scanned_ocr(client: TestClient) -> None:
    org_id = client.post(
        "/api/v1/organizations", json={"name": "Doc Org", "slug": "doc-org"}
    ).json()["id"]
    case_id = client.post(
        "/api/v1/cases",
        json={"organization_id": org_id, "domain": "generic", "title": "Docs Case"},
    ).json()["id"]

    # PDF with extractable text
    pdf_resp = client.post(
        "/api/v1/documents/upload",
        files={
            "file": (
                "notice.pdf",
                make_pdf_bytes(["Section 1: Tax Filing Guide"]),
                "application/pdf",
            )
        },
        data={"organization_id": org_id, "domain": "generic", "case_id": case_id},
    )
    assert pdf_resp.status_code == 201, pdf_resp.text
    assert pdf_resp.json()["processing_status"] == "processed"
    assert "Tax Filing Guide" in pdf_resp.json()["extracted_text"]
    assert len(pdf_resp.json()["checksum_sha256"]) == 64

    # DOCX
    docx_resp = client.post(
        "/api/v1/documents/upload",
        files={
            "file": (
                "lease.docx",
                make_docx_bytes("Warehouse Lease", "Plot 12, Chakan Industrial Area"),
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
        data={"organization_id": org_id, "domain": "generic", "case_id": case_id},
    )
    assert docx_resp.status_code == 201, docx_resp.text
    assert "Chakan Industrial Area" in docx_resp.json()["extracted_text"]

    # Image routed through OCRProvider interface (mock)
    img_resp = client.post(
        "/api/v1/documents/upload",
        files={"file": ("scan.png", make_png_bytes(), "image/png")},
        data={"organization_id": org_id, "domain": "generic", "case_id": case_id},
    )
    assert img_resp.status_code == 201, img_resp.text
    assert img_resp.json()["extraction_metadata_json"]["parser"] == "ocr:mock"


@pytest.mark.integration
def test_embedding_dimension_guard_and_domain_isolation(tmp_path: Path) -> None:
    cfg = Settings(database_url=f"sqlite:///{(tmp_path / 'vec.db').as_posix()}")
    engine = build_engine(cfg)
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    emb_384 = MockEmbeddingProvider(model_name="mock-384", dimension=384)
    emb_128 = MockEmbeddingProvider(model_name="mock-128", dimension=128)

    with unit_of_work(sf) as session:
        src_a = KnowledgeSource(
            domain="domain_alpha",
            title="Alpha Doc",
            jurisdiction="IN-MH",
            version="1.0",
            effective_from=date(2025, 1, 1),
        )
        src_b = KnowledgeSource(
            domain="domain_beta",
            title="Beta Doc",
            jurisdiction="IN-KA",
            version="1.0",
        )
        session.add_all([src_a, src_b])
        session.flush()

        store = SQLAlchemyVectorStore(session)
        store.upsert_knowledge_chunks(
            source_id=src_a.id,
            records=[
                ChunkIndexRecord(
                    chunk_id=uuid.uuid4(),
                    source_id=src_a.id,
                    chunk_index=0,
                    content="Alpha warehouse registration in Maharashtra",
                    embedding=emb_384.embed_query("Alpha warehouse registration in Maharashtra"),
                )
            ],
            model_name=emb_384.model_name,
            model_version="1.0",
            dimension=384,
            provider_name="mock",
        )

        # Incompatible dimension MUST be refused
        with pytest.raises(EmbeddingDimensionMismatchError):
            store.upsert_knowledge_chunks(
                source_id=src_b.id,
                records=[
                    ChunkIndexRecord(
                        chunk_id=uuid.uuid4(),
                        source_id=src_b.id,
                        chunk_index=0,
                        content="Beta doc",
                        embedding=emb_128.embed_query("Beta doc"),
                    )
                ],
                model_name=emb_128.model_name,
                model_version="1.0",
                dimension=128,
                provider_name="mock",
            )

        # Index src_b with matching dimension
        store.upsert_knowledge_chunks(
            source_id=src_b.id,
            records=[
                ChunkIndexRecord(
                    chunk_id=uuid.uuid4(),
                    source_id=src_b.id,
                    chunk_index=0,
                    content="Alpha warehouse registration in Karnataka",
                    embedding=emb_384.embed_query("Alpha warehouse registration in Karnataka"),
                )
            ],
            model_name=emb_384.model_name,
            model_version="1.0",
            dimension=384,
            provider_name="mock",
        )

        # Domain isolation: querying domain_alpha MUST never return domain_beta
        qvec = emb_384.embed_query("warehouse registration")
        hits_alpha = store.hybrid_search(
            "warehouse registration",
            qvec,
            RetrievalFilters(domain="domain_alpha", effective_on=date(2025, 6, 1)),
            top_k=5,
        )
        assert len(hits_alpha) == 1
        assert hits_alpha[0].domain == "domain_alpha"
        assert hits_alpha[0].source_title == "Alpha Doc"

        # Effective date filter before source effective_from excludes it
        hits_early = store.hybrid_search(
            "warehouse",
            qvec,
            RetrievalFilters(domain="domain_alpha", effective_on=date(2024, 1, 1)),
            top_k=5,
        )
        assert hits_early == []

        # Explicit reindexing to a new model version updates metadata cleanly
        emb_384_v2 = MockEmbeddingProvider(
            model_name="mock-384", model_version="2.0", dimension=384
        )
        summary = EmbeddingIndexer().reindex_all_knowledge_sources(session, emb_384_v2)
        assert summary["chunks_reindexed"] == 2
        assert summary["model_version"] == "2.0"

    engine.dispose()


@pytest.mark.integration
def test_fact_provenance_and_conflict_detection(tmp_path: Path) -> None:
    cfg = Settings(database_url=f"sqlite:///{(tmp_path / 'facts.db').as_posix()}")
    engine = build_engine(cfg)
    init_sqlite_schema(engine)
    sf = create_session_factory(engine)
    ext = StructuredExtractionService(LLMService(MockLLMProvider()))

    with unit_of_work(sf) as session:
        from app.infrastructure.database.models import Case, Organization

        org = Organization(name="Fact Org", slug="fact-org")
        session.add(org)
        session.flush()
        case = Case(organization_id=org.id, domain="generic", title="Fact Case")
        session.add(case)
        session.flush()

        f1 = ext.persist_fact(
            session,
            organization_id=org.id,
            case_id=case.id,
            domain="generic",
            candidate=FactCandidate(
                fact_key="warehouse_address",
                raw_value="Plot 10, Pune",
                confidence=0.9,
                evidence_excerpt="Spoken by owner",
            ),
            source_type=SourceType.CONVERSATION,
        )
        assert f1.status == FactStatus.UNVERIFIED_CLAIM

        f2 = ext.persist_fact(
            session,
            organization_id=org.id,
            case_id=case.id,
            domain="generic",
            candidate=FactCandidate(
                fact_key="warehouse_address",
                raw_value="Plot 99, Mumbai",
                confidence=0.95,
                evidence_excerpt="Lease clause 2",
            ),
            source_type=SourceType.DOCUMENT,
        )
        assert f2.status == FactStatus.CONFLICTING
        assert f1.status == FactStatus.CONFLICTING
        assert f1.conflict_group == f2.conflict_group
    engine.dispose()


@pytest.mark.integration
def test_domain_pack_registry_loads_gst_and_new_domain_without_core_edits(
    client: TestClient,
) -> None:
    resp = client.get("/api/v1/domains")
    assert resp.status_code == 200
    domains = {d["domain_id"]: d for d in resp.json()}
    assert "gst" in domains
    assert domains["gst"]["status"] == "active"

    # Register a hypothetical future domain purely via DomainPack protocol
    class _ShopActFacts(BaseModel):
        shop_name: str | None = None

    class _ShopActPack:
        manifest = DomainManifest(
            domain_id="shop_act",
            display_name="Maharashtra Shop Act",
            version="0.1.0",
            description="Hypothetical future domain pack",
            status="scaffold",
        )

        def get_fact_schema(self):
            return _ShopActFacts

        def get_workflow_definition(self):
            return WorkflowDefinition(
                workflow_id="shop_act_v1",
                name="Shop Act Flow",
                initial_state="start",
                states=["start", "done"],
                transitions=[
                    WorkflowTransition(from_state="start", to_state="done", event="finish")
                ],
            )

        def get_prompts(self):
            return {"rag_system": "Shop Act helper."}

        def get_validators(self):
            return []

    reg = DomainPackRegistry()
    reg.register(_ShopActPack())
    assert "shop_act" in reg.list_ids()
    assert reg.get_workflow_or_default("shop_act").workflow_id == "shop_act_v1"
