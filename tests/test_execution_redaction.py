from softwaretestpilot_shared.execution.redaction import redact_secrets


def test_redact_secrets_masks_common_patterns() -> None:
    raw = "Authorization: Bearer secret-token-12345 Cookie: session=abc"
    redacted = redact_secrets(raw)
    assert "secret-token-12345" not in redacted
    assert "[REDACTED]" in redacted