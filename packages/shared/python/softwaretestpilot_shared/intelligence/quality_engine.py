from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from softwaretestpilot_shared.agents.quality_assessment import QualityMetricSnapshot


@dataclass(frozen=True, slots=True)
class QualitySourceCounts:
    requirement_count: int | None
    test_case_count: int | None
    requirement_mapped_count: int | None
    automation_artifact_count: int | None
    execution_total: int | None
    execution_passed: int | None
    execution_failed: int | None
    failure_finding_count: int | None
    period_days: int


def _ratio(numerator: int | None, denominator: int | None) -> tuple[float | None, float, str]:
    if numerator is None or denominator is None:
        return None, 0.0, "Source counts unavailable; metric not computed."
    if denominator <= 0:
        return None, 0.0, "Denominator is zero; metric not computed."
    value = round(numerator / denominator, 4)
    return value, 1.0, f"Computed as {numerator}/{denominator}."


def compute_quality_metrics(counts: QualitySourceCounts) -> list[QualityMetricSnapshot]:
    period = f"last_{counts.period_days}_days"
    metrics: list[QualityMetricSnapshot] = []

    cov_val, cov_comp, cov_exp = _ratio(counts.requirement_mapped_count, counts.requirement_count)
    metrics.append(
        QualityMetricSnapshot(
            metric_key="requirement_test_mapping_coverage",
            definition="Share of requirements with at least one linked test case.",
            calculation_method="requirement_mapped_count / requirement_count",
            reporting_period=period,
            value_numeric=cov_val,
            value_text=f"{cov_val * 100:.1f}%" if cov_val is not None else None,
            completeness=cov_comp,
            is_measured=True,
            explanation=cov_exp,
        )
    )

    auto_val, auto_comp, auto_exp = _ratio(counts.automation_artifact_count, counts.test_case_count)
    metrics.append(
        QualityMetricSnapshot(
            metric_key="automation_coverage",
            definition="Share of test cases with approved automation artifacts.",
            calculation_method="automation_artifact_count / test_case_count",
            reporting_period=period,
            value_numeric=auto_val,
            value_text=f"{auto_val * 100:.1f}%" if auto_val is not None else None,
            completeness=auto_comp,
            is_measured=True,
            explanation=auto_exp,
        )
    )

    exec_total = counts.execution_total
    pass_rate_val: float | None = None
    pass_comp = 0.0
    pass_exp = "No execution runs in reporting period."
    if exec_total is not None and counts.execution_passed is not None and exec_total > 0:
        pass_rate_val = round(counts.execution_passed / exec_total, 4)
        pass_comp = 1.0
        pass_exp = f"{counts.execution_passed} passed of {exec_total} runs."
    metrics.append(
        QualityMetricSnapshot(
            metric_key="execution_pass_rate",
            definition="Passed execution runs divided by total runs in period.",
            calculation_method="execution_passed / execution_total",
            reporting_period=period,
            value_numeric=pass_rate_val,
            value_text=f"{pass_rate_val * 100:.1f}%" if pass_rate_val is not None else None,
            completeness=pass_comp,
            is_measured=True,
            explanation=pass_exp,
        )
    )

    fail_rate_val: float | None = None
    fail_comp = 0.0
    fail_exp = "No execution runs in reporting period."
    if exec_total is not None and counts.execution_failed is not None and exec_total > 0:
        fail_rate_val = round(counts.execution_failed / exec_total, 4)
        fail_comp = 1.0
        fail_exp = f"{counts.execution_failed} failed of {exec_total} runs."
    metrics.append(
        QualityMetricSnapshot(
            metric_key="execution_fail_rate",
            definition="Failed execution runs divided by total runs in period.",
            calculation_method="execution_failed / execution_total",
            reporting_period=period,
            value_numeric=fail_rate_val,
            value_text=f"{fail_rate_val * 100:.1f}%" if fail_rate_val is not None else None,
            completeness=fail_comp,
            is_measured=True,
            explanation=fail_exp,
        )
    )

    if counts.failure_finding_count is not None:
        metrics.append(
            QualityMetricSnapshot(
                metric_key="open_failure_findings",
                definition="Count of failure analysis findings in the reporting period.",
                calculation_method="count(failure_findings)",
                reporting_period=period,
                value_numeric=float(counts.failure_finding_count),
                value_text=str(counts.failure_finding_count),
                completeness=1.0,
                is_measured=True,
                explanation="Sourced from persisted failure findings.",
            )
        )
    else:
        metrics.append(
            QualityMetricSnapshot(
                metric_key="open_failure_findings",
                definition="Count of failure analysis findings in the reporting period.",
                calculation_method="count(failure_findings)",
                reporting_period=period,
                value_numeric=None,
                completeness=0.0,
                is_measured=True,
                explanation="Failure findings not available for this assessment.",
            )
        )

    return metrics


def reporting_window(days: int) -> tuple[datetime, datetime]:
    end = datetime.now(UTC)
    start = end - timedelta(days=days)
    return start, end