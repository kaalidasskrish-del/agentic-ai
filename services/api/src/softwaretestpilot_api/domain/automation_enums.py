import enum


class AutomationProjectStatus(enum.StrEnum):
    draft = "draft"
    validating = "validating"
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"
    failed = "failed"


class AutomationArtifactType(enum.StrEnum):
    playwright_spec = "playwright_spec"
    playwright_fixture = "playwright_fixture"
    page_object = "page_object"
    api_test = "api_test"
    shared_util = "shared_util"
    config = "config"
    dependency_manifest = "dependency_manifest"


class AutomationApprovalStatus(enum.StrEnum):
    draft = "draft"
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"