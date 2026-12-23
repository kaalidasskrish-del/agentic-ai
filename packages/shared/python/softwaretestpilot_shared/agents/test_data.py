from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class TestCaseContextItem(BaseModel):
    stable_id: str
    title: str
    test_type: str
    requirement_stable_ids: list[str] = Field(default_factory=list)
    preconditions: list[str] = Field(default_factory=list)
    steps: list[str] = Field(default_factory=list)
    expected_result: str


class RequirementBriefItem(BaseModel):
    stable_id: str
    description: str
    source_reference: str


class TestDataAgentInput(BaseModel):
    project_name: str
    project_version_label: str
    test_cases: list[TestCaseContextItem] = Field(default_factory=list)
    requirements: list[RequirementBriefItem] = Field(default_factory=list)


class TestDataValueItem(BaseModel):
    field_name: str = Field(min_length=1, max_length=120)
    value: Any
    declared_type: str = Field(min_length=1, max_length=64)
    is_synthetic: bool = True
    is_inferred: bool = False


class TestDatasetItem(BaseModel):
    stable_id: str = Field(pattern=r"^TD-[A-Z0-9-]+$")
    test_case_stable_id: str = Field(pattern=r"^TC-[A-Z0-9-]+$")
    requirement_stable_ids: list[str] = Field(min_length=1)
    dataset_kind: Literal[
        "valid",
        "invalid",
        "boundary",
        "empty",
        "equivalence_partition",
        "relational",
        "fixture",
    ]
    label: str = Field(min_length=1, max_length=200)
    description: str = Field(max_length=2000, default="")
    values: list[TestDataValueItem] = Field(min_length=1)
    deterministic_seed: str | None = Field(default=None, max_length=64)


class TestDataAgentOutput(BaseModel):
    datasets: list[TestDatasetItem] = Field(default_factory=list)
    notes: str = ""


TEST_DATA_JSON_SCHEMA_HINT = """{
  "datasets": [{
    "stable_id": "TD-001", "test_case_stable_id": "TC-001",
    "requirement_stable_ids": ["REQ-001"],
    "dataset_kind": "valid|invalid|boundary|empty|equivalence_partition|relational|fixture",
    "label": "string", "description": "string",
    "values": [{
      "field_name": "string", "value": "any JSON value",
      "declared_type": "string", "is_synthetic": true, "is_inferred": false
    }],
    "deterministic_seed": "optional-seed"
  }],
  "notes": "string"
}"""