from softwaretestpilot_shared.automation.validation import (
    validate_artifact_syntax,
    validate_test_case_mappings,
)


def test_validate_python_syntax_passes() -> None:
    result = validate_artifact_syntax(
        path="tests/test_api.py",
        language="python",
        content="def test_health():\n    assert True\n",
    )
    assert result.passed is True


def test_validate_python_syntax_fails() -> None:
    result = validate_artifact_syntax(
        path="tests/test_api.py",
        language="python",
        content="def broken(:\n",
    )
    assert result.passed is False
    assert result.errors[0].code == "syntax_error"


def test_validate_test_case_mappings() -> None:
    ok = validate_test_case_mappings(
        artifacts=[("tests/a.spec.ts", ["TC-001"])],
        expected_case_ids={"TC-001"},
    )
    assert ok.passed is True
    missing = validate_test_case_mappings(
        artifacts=[("tests/a.spec.ts", [])],
        expected_case_ids={"TC-001"},
    )
    assert missing.passed is False