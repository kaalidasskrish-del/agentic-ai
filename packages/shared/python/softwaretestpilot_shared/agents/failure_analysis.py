from __future__ import annotations

from pydantic import BaseModel, Field

FAILURE_ANALYSIS_JSON_SCHEMA_HINT = """{
  "type": "object",
  "properties": {
    "findings": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "test_result_nodeid": {"type": "string"},
          "failure_category": {"type": "string"},
          "severity": {"type": "string"},
          "root_cause_hypothesis": {"type": "string"},
          "confidence_score": {"type": "number"},
          "explanation": {"type": "string"},
          "recommended_action": {"type": "string"},
          "analysis_status": {"type": "string"},
          "evidence_summary": {"type": "array", "items": {"type": "string"}}
        },
        "required": [
          "test_result_nodeid",
          "failure_category",
          "severity",
          "root_cause_hypothesis",
          "confidence_score",
          "explanation",
          "recommended_action",
          "analysis_status"
        ]
      }
    },
    "duplicate_groups": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "group_key": {"type": "string"},
          "test_result_nodeids": {"type": "array", "items": {"type": "string"}},
          "summary": {"type": "string"}
        }
      }
    }
  },
  "required": ["findings"]
}"""


class FailureEvidenceRef(BaseModel):
    artifact_id: str | None = None
    evidence_type: str
    silo_key: str | None = None
    excerpt: str | None = None


class FailedTestContext(BaseModel):
    test_result_id: str
    test_name: str
    nodeid: str | None = None
    test_case_stable_id: str | None = None
    failure_message: str | None = None
    output_excerpt: str | None = None
    duration_ms: int | None = None
    artifact_paths: list[str] = Field(default_factory=list)
    evidence: list[FailureEvidenceRef] = Field(default_factory=list)


class FailureAnalysisInput(BaseModel):
    execution_run_id: str
    project_id: str
    correlation_id: str
    execution_status: str
    target_base_url: str
    failed_tests: list[FailedTestContext] = Field(default_factory=list)
    passed_count: int = 0
    failed_count: int = 0
    log_excerpts: list[str] = Field(default_factory=list)


class FailureFindingItem(BaseModel):
    test_result_nodeid: str
    failure_category: str
    severity: str
    root_cause_hypothesis: str
    confidence_score: float = Field(ge=0, le=1)
    explanation: str
    recommended_action: str
    analysis_status: str = "completed"
    evidence_summary: list[str] = Field(default_factory=list)


class FailureAnalysisOutput(BaseModel):
    findings: list[FailureFindingItem] = Field(default_factory=list)
    duplicate_groups: list[dict[str, str | list[str]]] = Field(default_factory=list)