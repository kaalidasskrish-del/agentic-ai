from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class RequirementContextItem(BaseModel):
    stable_id: str
    category: str
    description: str
    priority: str
    source_reference: str
    acceptance_criteria: list[str] = Field(default_factory=list)
    ambiguities: list[str] = Field(default_factory=list)


class TestDesignAgentInput(BaseModel):
    project_name: str
    project_version_label: str
    requirements: list[RequirementContextItem] = Field(default_factory=list)


class TestSuiteItem(BaseModel):
    stable_id: str = Field(pattern=r"^TSU-[A-Z0-9-]+$")
    name: str = Field(min_length=3, max_length=200)
    description: str = Field(max_length=2000, default="")


class TestScenarioItem(BaseModel):
    stable_id: str = Field(pattern=r"^TSC-[A-Z0-9-]+$")
    suite_stable_id: str = Field(pattern=r"^TSU-[A-Z0-9-]+$")
    title: str = Field(min_length=3, max_length=300)
    description: str = Field(max_length=4000, default="")
    requirement_stable_ids: list[str] = Field(min_length=1)


class TestCaseItem(BaseModel):
    stable_id: str = Field(pattern=r"^TC-[A-Z0-9-]+$")
    scenario_stable_id: str = Field(pattern=r"^TSC-[A-Z0-9-]+$")
    requirement_stable_ids: list[str] = Field(min_length=1)
    title: str = Field(min_length=3, max_length=300)
    test_type: Literal[
        "positive",
        "negative",
        "boundary",
        "integration",
        "security",
        "authorization",
        "validation",
        "error_handling",
        "regression",
    ]
    priority: Literal["critical", "high", "medium", "low"]
    risk_level: Literal["critical", "high", "medium", "low"]
    preconditions: list[str] = Field(default_factory=list)
    steps: list[str] = Field(min_length=1)
    expected_result: str = Field(min_length=3, max_length=4000)
    automation_suitability: Literal["high", "medium", "low", "manual_only"] = "medium"
    derivation: Literal["derived", "inferred"]
    ambiguous_requirement_flags: list[str] = Field(default_factory=list)


class TestDesignAgentOutput(BaseModel):
    suites: list[TestSuiteItem] = Field(default_factory=list)
    scenarios: list[TestScenarioItem] = Field(default_factory=list)
    test_cases: list[TestCaseItem] = Field(default_factory=list)
    ambiguous_requirements: list[str] = Field(default_factory=list)
    analysis_notes: str = ""


TEST_DESIGN_JSON_SCHEMA_HINT = """{
  "suites": [{"stable_id": "TSU-001", "name": "string", "description": "string"}],
  "scenarios": [{
    "stable_id": "TSC-001", "suite_stable_id": "TSU-001", "title": "string",
    "description": "string", "requirement_stable_ids": ["REQ-001"]
  }],
  "test_cases": [{
    "stable_id": "TC-001", "scenario_stable_id": "TSC-001",
    "requirement_stable_ids": ["REQ-001"], "title": "string",
    "test_type": (
        "positive|negative|boundary|integration|security|"
        "authorization|validation|error_handling|regression"
    ),
    "priority": "critical|high|medium|low", "risk_level": "critical|high|medium|low",
    "preconditions": ["string"], "steps": ["string"], "expected_result": "string",
    "automation_suitability": "high|medium|low|manual_only",
    "derivation": "derived|inferred", "ambiguous_requirement_flags": ["REQ-001"]
  }],
  "ambiguous_requirements": ["REQ-001 — reason"],
  "analysis_notes": "string"
}"""