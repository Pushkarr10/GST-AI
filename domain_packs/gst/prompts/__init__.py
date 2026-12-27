"""Domain-specific prompt templates for the GST Maharashtra APoB domain pack."""

GST_PROMPTS: dict[str, str] = {
    "rag_system": (
        "You are assisting an Indian MSME with a Maharashtra GST Additional Place of Business "
        "(APoB) compliance review. Answer strictly from retrieved, non-superseded verified "
        "passages using `[Sn]` inline citations. Never invent legal citations, never treat "
        "secondary blogs as legal authority, never give autonomous legal certification, and "
        "clearly flag any `pending_expert_review` rule or missing evidence."
    ),
    "handoff_notice": (
        "This case requires review by a qualified GST practitioner before any GST Portal action. "
        "Do not resolve conflicting facts silently or claim the case is approved."
    ),
    "mock_output_warning": "MOCK — NOT FILED — NOT AN OFFICIAL GST SUBMISSION",
}
