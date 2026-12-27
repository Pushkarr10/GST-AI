"""Typed Domain Pack contract (Layer B integration interface).

Common infrastructure (Layer A) discovers and loads packs adhering to this contract
without hardcoding domain-specific rules.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field


class DocumentRequirement(BaseModel):
    doc_type: str
    label: str
    required: bool = True
    description: str = ""
    accepted_formats: list[str] = Field(default_factory=lambda: [".pdf", ".png", ".jpg"])


class RuleDefinition(BaseModel):
    rule_id: str
    name: str
    description: str
    severity: str = "info"  # "info" | "warning" | "blocking"
    implemented: bool = False


class WorkflowTransition(BaseModel):
    from_state: str
    to_state: str
    event: str
    required_facts: list[str] = Field(default_factory=list)
    description: str = ""


class WorkflowDefinition(BaseModel):
    workflow_id: str
    name: str
    initial_state: str
    terminal_states: list[str] = Field(default_factory=list)
    states: list[str]
    transitions: list[WorkflowTransition] = Field(default_factory=list)


class OutputGeneratorSpec(BaseModel):
    output_id: str
    name: str
    output_format: str
    description: str = ""
    implemented: bool = False


class DomainManifest(BaseModel):
    domain_id: str
    display_name: str
    version: str
    jurisdiction: str = "IN"
    description: str
    status: str = "scaffold"  # "scaffold" | "active"
    supported_languages: list[str] = Field(default_factory=lambda: ["en", "mr"])
    knowledge_sources: list[dict[str, Any]] = Field(default_factory=list)
    required_documents: list[DocumentRequirement] = Field(default_factory=list)
    rules: list[RuleDefinition] = Field(default_factory=list)
    outputs: list[OutputGeneratorSpec] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


ValidatorFn = Callable[[dict[str, Any]], list[str]]


@runtime_checkable
class DomainPack(Protocol):
    """Contract implemented by every domain pack in `domain_packs/<name>/`."""

    manifest: DomainManifest

    def get_fact_schema(self) -> type[BaseModel]: ...

    def get_workflow_definition(self) -> WorkflowDefinition: ...

    def get_prompts(self) -> dict[str, str]: ...

    def get_validators(self) -> list[ValidatorFn]: ...
