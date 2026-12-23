from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass

from softwaretestpilot_shared.agents.failure_analysis import (
    FailedTestContext,
    FailureAnalysisInput,
    FailureAnalysisOutput,
    FailureFindingItem,
)


@dataclass(frozen=True, slots=True)
class ClassifiedFailure:
    category: str
    severity: str
    hypothesis: str
    confidence: float
    explanation: str
    action: str
    status: str


def _normalize_message(message: str | None) -> str:
    if not message:
        return ""
    text = message.lower()
    text = re.sub(r"\d+ms", "<ms>", text)
    text = re.sub(r"line \d+", "line <n>", text)
    return text.strip()[:500]


def classify_failure(test: FailedTestContext) -> ClassifiedFailure:
    msg = (test.failure_message or "") + "\n" + (test.output_excerpt or "")
    lower = msg.lower()
    evidence_types = {e.evidence_type for e in test.evidence}

    if not msg.strip() and not test.evidence:
        return ClassifiedFailure(
            category="insufficient_evidence",
            severity="informational",
            hypothesis="Failure recorded without message or attached evidence.",
            confidence=0.35,
            explanation="No failure text or evidence artifacts were available for this result.",
            action="Re-run the test with trace and screenshot collection enabled.",
            status="inconclusive",
        )

    if "timed out" in lower or "timeout" in lower:
        return ClassifiedFailure(
            category="timeout",
            severity="high",
            hypothesis="The test exceeded its configured wait or execution timeout.",
            confidence=0.78,
            explanation="Failure text indicates a timeout waiting for UI or API behaviour.",
            action="Inspect target responsiveness, increase timeout only after root cause review.",
            status="completed",
        )

    if "401" in lower or "403" in lower or "unauthorized" in lower or "authentication" in lower:
        return ClassifiedFailure(
            category="authentication_failure",
            severity="high",
            hypothesis="Authentication or authorization prevented expected behaviour.",
            confidence=0.72,
            explanation="HTTP or auth-related terms appear in the failure output.",
            action="Verify credentials, session setup, and test environment auth configuration.",
            status="completed",
        )

    if "enoent" in lower or "econnrefused" in lower or "network" in lower or "host.docker" in lower:
        return ClassifiedFailure(
            category="environment_failure",
            severity="high",
            hypothesis="Infrastructure or network prevented reaching the target application.",
            confidence=0.8,
            explanation="Environment or connectivity errors dominate the failure output.",
            action="Validate target URL, container networking, and service availability.",
            status="completed",
        )

    if "module_not_found" in lower or "syntaxerror" in lower or "referenceerror" in lower:
        return ClassifiedFailure(
            category="automation_defect",
            severity="medium",
            hypothesis="The automation script or its dependencies are invalid.",
            confidence=0.75,
            explanation="Script or import errors suggest automation defects rather than application bugs.",
            action="Fix the generated or authored automation artifact and re-execute.",
            status="completed",
        )

    if "expected string" in lower and "received string" in lower:
        if "screenshot" in evidence_types or "trace" in evidence_types:
            return ClassifiedFailure(
                category="application_defect",
                severity="medium",
                hypothesis="Application UI did not render the expected value; assertion mismatch is evidence-backed.",
                confidence=0.65,
                explanation="Assertion shows expected vs actual text with visual/trace evidence attached.",
                action="Investigate application behaviour; treat as suspected defect pending human confirmation.",
                status="needs_review",
            )
        return ClassifiedFailure(
            category="application_defect",
            severity="medium",
            hypothesis="Assertion expected different application output than observed.",
            confidence=0.55,
            explanation="Textual assertion failure without rich evidence — hypothesis only.",
            action="Confirm with screenshots or logs before logging a defect.",
            status="needs_review",
        )

    if "assert" in lower or "expect(" in lower:
        return ClassifiedFailure(
            category="application_defect",
            severity="medium",
            hypothesis="Test assertion failed against observed application behaviour.",
            confidence=0.58,
            explanation="Generic assertion failure in test output.",
            action="Review failure message, linked evidence, and application logs.",
            status="needs_review",
        )

    return ClassifiedFailure(
        category="unknown",
        severity="medium",
        hypothesis="Failure cause could not be classified from available evidence.",
        confidence=0.4,
        explanation="Failure message did not match known classification patterns.",
        action="Perform manual review of logs, traces, and screenshots.",
        status="inconclusive",
    )


def duplicate_group_key(test: FailedTestContext) -> str:
    basis = _normalize_message(test.failure_message)
    return hashlib.sha256(basis.encode("utf-8")).hexdigest()[:16]


def build_failure_analysis(input_data: FailureAnalysisInput) -> FailureAnalysisOutput:
    findings: list[FailureFindingItem] = []
    groups: dict[str, list[str]] = {}

    for test in input_data.failed_tests:
        classified = classify_failure(test)
        nodeid = test.nodeid or test.test_name
        key = duplicate_group_key(test)
        groups.setdefault(key, []).append(nodeid)
        evidence_summary = [e.evidence_type for e in test.evidence]
        if test.failure_message:
            evidence_summary.append("failure_message")
        findings.append(
            FailureFindingItem(
                test_result_nodeid=nodeid,
                failure_category=classified.category,
                severity=classified.severity,
                root_cause_hypothesis=classified.hypothesis,
                confidence_score=classified.confidence,
                explanation=classified.explanation,
                recommended_action=classified.action,
                analysis_status=classified.status,
                evidence_summary=evidence_summary,
            )
        )

    duplicate_groups = [
        {
            "group_key": key,
            "test_result_nodeids": nodeids,
            "summary": f"{len(nodeids)} related failure(s) share a similar signature.",
        }
        for key, nodeids in groups.items()
        if len(nodeids) > 1
    ]
    return FailureAnalysisOutput(findings=findings, duplicate_groups=duplicate_groups)