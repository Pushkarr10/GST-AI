"""Prompt builder keeping system instructions strictly separate from untrusted data."""

from __future__ import annotations

from app.core.interfaces import LLMMessage
from app.core.schemas import RetrievedChunk
from app.core.security import UNTRUSTED_DATA_INSTRUCTION, wrap_untrusted_text

DEFAULT_RAG_SYSTEM_PROMPT = (
    "You are a careful government compliance assistant for Indian MSMEs. "
    "Answer concisely, accurately, and strictly within the evidence provided. "
    "Cite source numbers like [S1], [S2] when stating facts from passages. "
    "If the provided evidence is insufficient to answer the question, state clearly "
    "that sufficient evidence is not available."
)


def build_rag_messages(
    *,
    query: str,
    passages: list[RetrievedChunk],
    conversation_history: list[LLMMessage] | None = None,
    system_prompt: str | None = None,
) -> list[LLMMessage]:
    """Assemble grounded RAG chat messages with prompt-injection boundaries."""
    sys_parts = [system_prompt or DEFAULT_RAG_SYSTEM_PROMPT, UNTRUSTED_DATA_INSTRUCTION]
    messages: list[LLMMessage] = [LLMMessage(role="system", content="\n\n".join(sys_parts))]

    if conversation_history:
        for msg in conversation_history[-8:]:
            if msg.role in {"user", "assistant"}:
                messages.append(msg)

    passage_blocks: list[str] = []
    for idx, p in enumerate(passages, start=1):
        header = (
            f"[S{idx}] source_id={p.source_id} | chunk_id={p.chunk_id} | "
            f"title={p.source_title} | version={p.version or 'n/a'} | "
            f"page={p.page_number or 'n/a'} | section={p.section or 'n/a'}"
        )
        wrapped = wrap_untrusted_text(p.content, label=f"S{idx}", source_id=str(p.source_id))
        passage_blocks.append(f"{header}\n{wrapped}")

    evidence_text = "\n\n".join(passage_blocks) if passage_blocks else "(No passages retrieved)"
    user_payload = (
        f"User Query:\n{query}\n\n"
        f"Retrieved Evidence Passages:\n{evidence_text}\n\n"
        "Respond strictly based on the retrieved evidence above. "
        "Do not fabricate facts or citations."
    )
    messages.append(LLMMessage(role="user", content=user_payload))
    return messages


def build_extraction_messages(
    *,
    source_text: str,
    schema_description: str,
    source_label: str = "document",
) -> list[LLMMessage]:
    """Assemble structured JSON extraction prompt with untrusted-data framing."""
    system_prompt = (
        "You extract structured factual fields into strict JSON.\n"
        f"{UNTRUSTED_DATA_INSTRUCTION}\n"
        "Return a JSON object with a top-level 'facts' array. Each item must contain: "
        "fact_key, raw_value, normalized_value, confidence (0.0-1.0), evidence_excerpt."
    )
    wrapped = wrap_untrusted_text(source_text, label=source_label)
    user_prompt = (
        f"Target Schema:\n{schema_description}\n\n"
        f"Source Text:\n{wrapped}\n\n"
        "Extract only facts explicitly present in the source text. "
        "Leave absent fields omitted."
    )
    return [
        LLMMessage(role="system", content=system_prompt),
        LLMMessage(role="user", content=user_prompt),
    ]
