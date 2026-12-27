"""Shared pytest fixtures for unit, integration, and end-to-end tests."""

from __future__ import annotations

import io
from pathlib import Path

import pymupdf
import pytest
from docx import Document as DocxDocument
from fastapi.testclient import TestClient
from PIL import Image

from app.config import Settings
from app.main import create_app

REPO_ROOT = Path(__file__).resolve().parent.parent.parent


def make_pdf_bytes(pages: list[str]) -> bytes:
    doc = pymupdf.open()
    for text in pages:
        page = doc.new_page()
        if text:
            page.insert_text((72, 72), text, fontsize=11)
    data = doc.tobytes()
    doc.close()
    return data


def make_docx_bytes(heading: str, body: str) -> bytes:
    doc = DocxDocument()
    doc.add_heading(heading, level=1)
    doc.add_paragraph(body)
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_png_bytes() -> bytes:
    img = Image.new("RGB", (64, 32), color=(255, 255, 255))
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_platform.db"
    return Settings(
        app_env="testing",
        database_url=f"sqlite:///{db_file.as_posix()}",
        storage_root=tmp_path / "storage",
        domain_packs_dir=REPO_ROOT / "domain_packs",
        enabled_domain_packs=["gst"],
        llm_provider="mock",
        embedding_provider="mock",
        embedding_dimension=384,
        stt_provider="mock",
        tts_provider="mock",
        ocr_provider="mock",
        log_json=False,
    )


@pytest.fixture()
def client(test_settings: Settings) -> TestClient:
    app = create_app(test_settings)
    with TestClient(app) as tc:
        yield tc
