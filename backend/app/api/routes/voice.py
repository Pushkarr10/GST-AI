"""Decoupled STT and TTS API endpoints."""

from __future__ import annotations

import base64

from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.api.schemas import TTSSynthesizeRequest
from app.dependencies import AppContainer, get_container

router = APIRouter(prefix="/voice", tags=["Voice"])


@router.post("/stt/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    language_hint: str | None = Form(default=None),
    container: AppContainer = Depends(get_container),
) -> dict[str, object]:
    audio_bytes = await file.read()
    res = container.stt_service.transcribe(
        audio_bytes,
        filename=file.filename or "audio.wav",
        language_hint=language_hint,
    )
    return {
        "text": res.text,
        "language": res.language,
        "language_confidence": res.language_confidence,
        "duration_seconds": res.duration_seconds,
        "processing_time_ms": res.processing_time_ms,
        "provider": res.metadata.model_dump(),
    }


@router.post("/tts/synthesize")
def synthesize_speech(
    payload: TTSSynthesizeRequest,
    container: AppContainer = Depends(get_container),
) -> dict[str, object]:
    res = container.tts_service.synthesize(
        payload.text,
        language=payload.language,
        voice=payload.voice,
        audio_format=payload.audio_format,
    )
    return {
        "language": res.language,
        "voice": res.voice,
        "audio_format": res.audio_format,
        "status": res.status,
        "processing_time_ms": res.processing_time_ms,
        "audio_base64": base64.b64encode(res.audio_bytes).decode("ascii"),
        "provider": res.metadata.model_dump(),
    }
