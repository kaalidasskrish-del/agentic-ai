from softwaretestpilot_shared.agents.failure_analysis import FailedTestContext, FailureAnalysisInput
from softwaretestpilot_shared.intelligence.failure_engine import (
    build_failure_analysis,
    classify_failure,
)


def test_classify_timeout_failure() -> None:
    result = classify_failure(
        FailedTestContext(
            test_result_id="1",
            test_name="t",
            failure_message="Timed out 5000ms waiting for locator",
        )
    )
    assert result.category == "timeout"
    assert result.confidence >= 0.7


def test_classify_insufficient_evidence() -> None:
    result = classify_failure(
        FailedTestContext(test_result_id="1", test_name="t", failure_message=None)
    )
    assert result.category == "insufficient_evidence"
    assert result.status == "inconclusive"


def test_build_analysis_groups_duplicates() -> None:
    inp = FailureAnalysisInput(
        execution_run_id="e1",
        project_id="p1",
        correlation_id="c1",
        execution_status="failed",
        target_base_url="http://localhost",
        failed_tests=[
            FailedTestContext(
                test_result_id="1",
                test_name="a",
                nodeid="a",
                failure_message="Timed out 5000ms",
            ),
            FailedTestContext(
                test_result_id="2",
                test_name="b",
                nodeid="b",
                failure_message="Timed out 6000ms",
            ),
        ],
    )
    out = build_failure_analysis(inp)
    assert len(out.findings) == 2
    assert out.findings[0].failure_category == "timeout"