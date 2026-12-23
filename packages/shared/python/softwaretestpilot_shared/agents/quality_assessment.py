from __future__ import annotations

from pydantic import BaseModel, Field

QUALITY_ASSESSMENT_JSON_SCHEMA_HINT = """{
  "type": "object",
  "properties": {
    "narrative_summary": {"type": "string"},
    "risk_highlights": {"type": "array", "items": {"type": "string"}},
    "recommendations": {
      "type": "array",
      "items": {
        "type": "object",
        "properties": {
          "priority": {"type": "string"},
          "text": {"type": "string"},
          "evidence_refs": {"type": "array", "items": {"type": "string"}}
        },
        "required": ["priority", "text"]
      }
    }
  },
  "required": ["narrative_summary", "recommendations"]
}"""


class QualityMetricSnapshot(BaseModel):
    metric_key: str
    definition: str
    calculation_method: str
    reporting_period: str = "unspecified"
    value_numeric: float | None = None
    value_text: str | None = None
    completeness: float = Field(ge=0, le=1)
    is_measured: bool = True
    explanation: str


class QualityAssessmentInput(BaseModel):
    project_id: str
    project_version_id: str | None = None
    correlation_id: str
    reporting_period_days: int = 30
    measured_metrics: list[QualityMetricSnapshot] = Field(default_factory=list)
    failure_summary: dict[str, int] = Field(default_factory=dict)
    execution_summary: dict[str, int] = Field(default_factory=dict)


class QualityRecommendationItem(BaseModel):
    priority: str
    text: str
    evidence_refs: list[str] = Field(default_factory=list)


class QualityAssessmentOutput(BaseModel):
    narrative_summary: str
    risk_highlights: list[str] = Field(default_factory=list)
    recommendations: list[QualityRecommendationItem] = Field(default_factory=list)