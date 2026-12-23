from softwaretestpilot_shared.intelligence.quality_engine import (
    QualitySourceCounts,
    compute_quality_metrics,
)


def test_compute_metrics_with_full_counts() -> None:
    metrics = compute_quality_metrics(
        QualitySourceCounts(
            requirement_count=10,
            test_case_count=20,
            requirement_mapped_count=5,
            automation_artifact_count=8,
            execution_total=4,
            execution_passed=3,
            execution_failed=1,
            failure_finding_count=2,
            period_days=30,
        )
    )
    by_key = {m.metric_key: m for m in metrics}
    assert by_key["requirement_test_mapping_coverage"].value_numeric == 0.5
    assert by_key["execution_pass_rate"].value_numeric == 0.75
    assert by_key["open_failure_findings"].value_numeric == 2.0


def test_compute_metrics_missing_denominator() -> None:
    metrics = compute_quality_metrics(
        QualitySourceCounts(
            requirement_count=0,
            test_case_count=None,
            requirement_mapped_count=None,
            automation_artifact_count=None,
            execution_total=0,
            execution_passed=0,
            execution_failed=0,
            failure_finding_count=None,
            period_days=30,
        )
    )
    cov = next(m for m in metrics if m.metric_key == "requirement_test_mapping_coverage")
    assert cov.value_numeric is None
    assert cov.completeness == 0.0