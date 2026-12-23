from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DiscoveryContextItem(BaseModel):
    category: str
    title: str
    value: str | None = None
    source_file: str | None = None
    confidence: str
    evidence: str | None = None


class RequirementAnalystInput(BaseModel):
    project_name: str
    project_version_label: str
    discovery_findings: list[DiscoveryContextItem] = Field(default_factory=list)


class RequirementItem(BaseModel):
    stable_id: str = Field(pattern=r"^REQ-[A-Z0-9-]+$")
    category: Literal[
        "functional",
        "non_functional",
        "business_rule",
        "integration",
        "security",
        "constraint",
        "actor_journey",
    ]
    description: str = Field(min_length=10, max_length=4000)
    priority: Literal["critical", "high", "medium", "low"]
    source_reference: str = Field(min_length=1, max_length=512)
    confidence: Literal["extracted", "inferred"]
    acceptance_criteria: list[str] = Field(default_factory=list)
    dependencies: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)
    validation_status: Literal["draft", "needs_review"] = "draft"


class RequirementAnalystOutput(BaseModel):
    requirements: list[RequirementItem] = Field(default_factory=list)
    analysis_notes: str = ""
    incomplete_areas: list[str] = Field(default_factory=list)


REQUIREMENT_ANALYST_JSON_SCHEMA_HINT = """{
  "requirements": [{
    "stable_id": "REQ-001",
    "category": (
        "functional|non_functional|business_rule|integration|"
        "security|constraint|actor_journey"
    ),
    "description": "string",
    "priority": "critical|high|medium|low",
    "source_reference": "file path or discovery finding reference",
    "confidence": "extracted|inferred",
    "acceptance_criteria": ["string"],
    "dependencies": ["REQ-id or short note"],
    "ambiguities": ["string"],
    "validation_status": "draft|needs_review"
  }],
  "analysis_notes": "string",
  "incomplete_areas": ["string"]
}"""
