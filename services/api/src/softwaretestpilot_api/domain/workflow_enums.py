import enum


class WorkflowRunStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    waiting_approval = "waiting_approval"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class WorkflowTaskStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    skipped = "skipped"


class AgentExecutionStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class WorkflowType(enum.StrEnum):
    requirement_analysis = "requirement_analysis"
    test_engineering = "test_engineering"
    automation_generation = "automation_generation"
    test_execution = "test_execution"
    failure_analysis = "failure_analysis"
    quality_intelligence = "quality_intelligence"
    post_execution_intelligence = "post_execution_intelligence"
