from softwaretestpilot_shared.agents.failure_analysis import (
    FailureAnalysisInput,
    FailureAnalysisOutput,
    FailureFindingItem,
)
from softwaretestpilot_shared.agents.quality_assessment import (
    QualityAssessmentInput,
    QualityAssessmentOutput,
    QualityMetricSnapshot,
)


def test_failure_analysis_contract_roundtrip() -> None:
    payload = FailureAnalysisOutput(
        findings=[
            FailureFindingItem(
                test_result_nodeid="test::x",
                failure_category="timeout",
                severity="high",
                root_cause_hypothesis="Slow UI",
                confidence_score=0.8,
                explanation="Evidence",
                recommended_action="Investigate",
                analysis_status="completed",
            )
        ]
    )
    assert payload.model_validate_json(payload.model_dump_json())


def test_quality_assessment_contract_roundtrip() -> None:
    payload = QualityAssessmentOutput(
        narrative_summary="Measured metrics indicate gaps.",
        recommendations=[],
    )
    inp = QualityAssessmentInput(
        project_id="p",
        correlation_id="c",
        measured_metrics=[
            QualityMetricSnapshot(
                metric_key="execution_pass_rate",
                definition="pass rate",
                calculation_method="passed/total",
                reporting_period="last_30_days",
                value_numeric=0.5,
                completeness=1.0,
                explanation="ok",
            )
        ],
    )
    assert inp.model_validate_json(inp.model_dump_json())
    assert payload.model_validate_json(payload.model_dump_json())