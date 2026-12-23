import enum


class TestReviewStatus(enum.StrEnum):
    draft = "draft"
    pending_review = "pending_review"
    approved = "approved"
    rejected = "rejected"


class TestDerivation(enum.StrEnum):
    derived = "derived"
    inferred = "inferred"


class TestDatasetKind(enum.StrEnum):
    valid = "valid"
    invalid = "invalid"
    boundary = "boundary"
    empty = "empty"
    equivalence_partition = "equivalence_partition"
    relational = "relational"
    fixture = "fixture"