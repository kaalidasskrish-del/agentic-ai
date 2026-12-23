from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field


@dataclass(slots=True)
class ArtifactValidationIssue:
    code: str
    message: str
    path: str | None = None


@dataclass(slots=True)
class ArtifactValidationResult:
    passed: bool
    errors: list[ArtifactValidationIssue] = field(default_factory=list)
    warnings: list[ArtifactValidationIssue] = field(default_factory=list)


def validate_artifact_syntax(*, path: str, language: str, content: str) -> ArtifactValidationResult:
    errors: list[ArtifactValidationIssue] = []
    warnings: list[ArtifactValidationIssue] = []

    if language == "python":
        try:
            ast.parse(content)
        except SyntaxError as exc:
            errors.append(
                ArtifactValidationIssue(
                    code="syntax_error",
                    message=str(exc),
                    path=path,
                )
            )
    elif language in ("typescript", "javascript"):
        if content.count("{") != content.count("}"):
            errors.append(
                ArtifactValidationIssue(
                    code="unbalanced_braces",
                    message="Unbalanced curly braces in JavaScript/TypeScript source.",
                    path=path,
                )
            )
        if content.count("(") != content.count(")"):
            errors.append(
                ArtifactValidationIssue(
                    code="unbalanced_parens",
                    message="Unbalanced parentheses in JavaScript/TypeScript source.",
                    path=path,
                )
            )
        if (
            "test(" not in content
            and "test.describe" not in content
            and "expect(" not in content
            and (path.endswith(".spec.ts") or path.endswith(".spec.js"))
        ):
            warnings.append(
                ArtifactValidationIssue(
                    code="no_test_hook",
                    message="No obvious Playwright/Jest test hooks found.",
                    path=path,
                )
            )
    else:
        errors.append(
            ArtifactValidationIssue(
                code="unsupported_language",
                message=f"Unsupported language: {language}",
                path=path,
            )
        )

    return ArtifactValidationResult(passed=len(errors) == 0, errors=errors, warnings=warnings)


def validate_artifact_graph(
    artifacts: list[tuple[str, str, str]],
) -> ArtifactValidationResult:
    """Validate dependency references between generated paths."""
    paths = {item[0] for item in artifacts}
    errors: list[ArtifactValidationIssue] = []
    for path, _language, content in artifacts:
        for match in re.findall(r"from ['\"](\\.\\.?/[^'\"]+)['\"]", content):
            dep = match.replace("\\", "/")
            if dep.startswith("./"):
                dep = dep[2:]
            if dep not in paths and not any(p.endswith(dep) for p in paths):
                errors.append(
                    ArtifactValidationIssue(
                        code="missing_dependency",
                        message=f"Referenced dependency not found in generated set: {match}",
                        path=path,
                    )
                )
    return ArtifactValidationResult(passed=len(errors) == 0, errors=errors)


def validate_test_case_mappings(
    *,
    artifacts: list[tuple[str, list[str]]],
    expected_case_ids: set[str],
) -> ArtifactValidationResult:
    mapped: set[str] = set()
    for _path, case_ids in artifacts:
        mapped.update(case_ids)
    errors: list[ArtifactValidationIssue] = []
    missing = expected_case_ids - mapped
    if missing:
        errors.append(
            ArtifactValidationIssue(
                code="unmapped_test_cases",
                message=f"Test cases without automation mapping: {sorted(missing)}",
            )
        )
    return ArtifactValidationResult(passed=len(errors) == 0, errors=errors)