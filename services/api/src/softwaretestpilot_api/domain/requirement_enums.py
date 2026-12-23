import enum


class RequirementValidationStatus(enum.StrEnum):
    draft = "draft"
    needs_review = "needs_review"
    approved = "approved"
    rejected = "rejected"
