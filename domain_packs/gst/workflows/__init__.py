"""Maharashtra GST APoB workflow definition."""

from app.core.interfaces import WorkflowDefinition, WorkflowTransition

GST_APOB_WORKFLOW = WorkflowDefinition(
    workflow_id="gst_mh_apob_v1",
    name="GST Maharashtra Warehouse APoB Review Workflow",
    initial_state="intake",
    states=[
        "intake",
        "collecting_documents",
        "evaluating_rules",
        "needs_clarification",
        "human_handoff",
        "review_pack_ready",
        "completed",
    ],
    terminal_states=["completed", "human_handoff"],
    transitions=[
        WorkflowTransition(
            from_state="intake",
            to_state="collecting_documents",
            event="start_document_collection",
            description="Begin collecting registration, warehouse, and premises documents.",
        ),
        WorkflowTransition(
            from_state="collecting_documents",
            to_state="evaluating_rules",
            event="evaluate_case",
            description="Run deterministic GST APoB rule engine on captured facts and evidence.",
        ),
        WorkflowTransition(
            from_state="evaluating_rules",
            to_state="needs_clarification",
            event="request_clarification",
            description="Request missing facts, address confirmations, or documents (`ask`).",
        ),
        WorkflowTransition(
            from_state="needs_clarification",
            to_state="collecting_documents",
            event="provide_additional_info",
            description="Return to collection after taxpayer supplies missing/clarified data.",
        ),
        WorkflowTransition(
            from_state="evaluating_rules",
            to_state="human_handoff",
            event="escalate_to_human",
            description="Generate Human Handoff Pack for a qualified GST practitioner (`handoff`).",
        ),
        WorkflowTransition(
            from_state="evaluating_rules",
            to_state="review_pack_ready",
            event="generate_review_pack",
            description="Generate MOCK GST Review Pack (NOT FILED — NOT AN OFFICIAL GST SUBMISSION).",
        ),
        WorkflowTransition(
            from_state="review_pack_ready",
            to_state="completed",
            event="complete_case",
            description="Mark mock review pack workflow complete (no portal filing performed).",
        ),
    ],
)

# Backwards-compatible alias
GST_SCAFFOLD_WORKFLOW = GST_APOB_WORKFLOW
