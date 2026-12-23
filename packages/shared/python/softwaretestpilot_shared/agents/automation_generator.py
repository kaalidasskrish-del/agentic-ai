from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class DiscoveryEvidenceItem(BaseModel):
    category: str
    title: str
    value: str | None = None
    source_file: str | None = None
    evidence: str | None = None


class ApprovedTestCaseItem(BaseModel):
    stable_id: str
    title: str
    test_type: str
    steps: list[str] = Field(default_factory=list)
    expected_result: str
    requirement_stable_ids: list[str] = Field(default_factory=list)


class TestDatasetBriefItem(BaseModel):
    test_case_stable_id: str
    dataset_kind: str
    label: str
    payload: list[dict] = Field(default_factory=list)


class AutomationGeneratorInput(BaseModel):
    project_name: str
    project_version_label: str
    discovery_evidence: list[DiscoveryEvidenceItem] = Field(default_factory=list)
    approved_test_cases: list[ApprovedTestCaseItem] = Field(min_length=1)
    test_datasets: list[TestDatasetBriefItem] = Field(default_factory=list)
    preferred_api_framework: str | None = None
    preferred_ui_framework: str | None = None


class GeneratedArtifactItem(BaseModel):
    path: str = Field(min_length=1, max_length=512, pattern=r"^[a-zA-Z0-9_./-]+$")
    artifact_type: Literal[
        "playwright_spec",
        "playwright_fixture",
        "page_object",
        "api_test",
        "shared_util",
        "config",
        "dependency_manifest",
    ]
    language: Literal["typescript", "javascript", "python"]
    content: str = Field(min_length=1, max_length=200_000)
    test_case_stable_ids: list[str] = Field(default_factory=list)
    depends_on_paths: list[str] = Field(default_factory=list)
    notes: str = ""


class AutomationGeneratorOutput(BaseModel):
    strategy_summary: str = ""
    target_frameworks: list[str] = Field(default_factory=list)
    uncertainties: list[str] = Field(default_factory=list)
    artifacts: list[GeneratedArtifactItem] = Field(min_length=1)
    missing_evidence: list[str] = Field(default_factory=list)


AUTOMATION_GENERATOR_JSON_SCHEMA_HINT = """{
  "strategy_summary": "string",
  "target_frameworks": ["playwright", "pytest"],
  "uncertainties": ["string"],
  "missing_evidence": ["string"],
  "artifacts": [{
    "path": "tests/e2e/example.spec.ts",
    "artifact_type": (
        "playwright_spec|playwright_fixture|page_object|api_test|"
        "shared_util|config|dependency_manifest"
    ),
    "language": "typescript|javascript|python",
    "content": "full source code",
    "test_case_stable_ids": ["TC-001"],
    "depends_on_paths": ["playwright.config.ts"],
    "notes": "string"
  }]
}"""