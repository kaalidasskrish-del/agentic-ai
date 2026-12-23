import enum


class FailureCategory(enum.StrEnum):
    application_defect = "application_defect"
    automation_defect = "automation_defect"
    environment_failure = "environment_failure"
    dependency_failure = "dependency_failure"
    configuration_failure = "configuration_failure"
    authentication_failure = "authentication_failure"
    timeout = "timeout"
    flaky_behaviour = "flaky_behaviour"
    test_data_failure = "test_data_failure"
    insufficient_evidence = "insufficient_evidence"
    unknown = "unknown"


class FindingSeverity(enum.StrEnum):
    critical = "critical"
    high = "high"
    medium = "medium"
    low = "low"
    informational = "informational"


class FindingAnalysisStatus(enum.StrEnum):
    pending = "pending"
    completed = "completed"
    inconclusive = "inconclusive"
    needs_review = "needs_review"


class FindingReviewStatus(enum.StrEnum):
    open = "open"
    accepted = "accepted"
    rejected = "rejected"
    resolved = "resolved"


class IntelligenceRunStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class MetricKind(enum.StrEnum):
    measured = "measured"
    derived = "derived"
    ai_assessment = "ai_assessment"