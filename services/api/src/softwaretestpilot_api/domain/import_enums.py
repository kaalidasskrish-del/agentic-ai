import enum


class ImportSourceType(enum.StrEnum):
    zip = "zip"
    github = "github"


class ImportStatus(enum.StrEnum):
    pending = "pending"
    validating = "validating"
    extracting = "extracting"
    discovering = "discovering"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"


class ArtifactRole(enum.StrEnum):
    original_archive = "original_archive"
    extracted_snapshot = "extracted_snapshot"


class DiscoveryJobStatus(enum.StrEnum):
    pending = "pending"
    running = "running"
    completed = "completed"
    failed = "failed"


class FindingConfidence(enum.StrEnum):
    detected = "detected"
    inferred = "inferred"
    unknown = "unknown"
    unsupported = "unsupported"


class FindingCategory(enum.StrEnum):
    language = "language"
    framework = "framework"
    package_manager = "package_manager"
    build_system = "build_system"
    dependency_manifest = "dependency_manifest"
    entry_point = "entry_point"
    structure = "structure"
    api_route = "api_route"
    test_file = "test_file"
    test_framework = "test_framework"
    environment = "environment"
    docker = "docker"
    cicd = "cicd"
    database = "database"
    module = "module"
