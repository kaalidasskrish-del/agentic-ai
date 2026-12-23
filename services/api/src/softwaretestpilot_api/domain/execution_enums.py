import enum


class ExecutionRunStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class ExecutionTaskStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    skipped = "skipped"


class ExecutionTaskKind(enum.StrEnum):
    api_pytest = "api_pytest"
    playwright = "playwright"


class TestResultStatus(enum.StrEnum):
    passed = "passed"
    failed = "failed"
    skipped = "skipped"
    error = "error"
    cancelled = "cancelled"


class ExecutionEvidenceType(enum.StrEnum):
    screenshot = "screenshot"
    trace = "trace"
    browser_log = "browser_log"
    test_output = "test_output"
    pytest_report = "pytest_report"
    http_exchange = "http_exchange"
    environment_info = "environment_info"


class ExecutionErrorClass(enum.StrEnum):
    timeout = "timeout"
    assertion = "assertion"
    infrastructure = "infrastructure"
    cancelled = "cancelled"
    validation = "validation"
    unknown = "unknown"


class ExecutionEventType(enum.StrEnum):
    run_created = "run_created"
    validation = "validation"
    task_started = "task_started"
    task_completed = "task_completed"
    evidence_uploaded = "evidence_uploaded"
    run_completed = "run_completed"
    run_failed = "run_failed"
    run_cancelled = "run_cancelled"
    retry_scheduled = "retry_scheduled"