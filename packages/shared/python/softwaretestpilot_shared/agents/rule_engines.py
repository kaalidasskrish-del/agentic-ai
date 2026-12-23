"""Deterministic agent outputs when AI provider is not configured (rule-based, not AI)."""

from __future__ import annotations

from softwaretestpilot_shared.agents.automation_generator import (
    AutomationGeneratorInput,
    AutomationGeneratorOutput,
    GeneratedArtifactItem,
)
from softwaretestpilot_shared.agents.requirement_analyst import (
    RequirementAnalystInput,
    RequirementAnalystOutput,
    RequirementItem,
)
from softwaretestpilot_shared.agents.test_data import (
    TestDataAgentInput,
    TestDataAgentOutput,
    TestDatasetItem,
    TestDataValueItem,
)
from softwaretestpilot_shared.agents.test_design import (
    TestCaseItem,
    TestDesignAgentInput,
    TestDesignAgentOutput,
    TestScenarioItem,
    TestSuiteItem,
)

RULE_ANALYSIS_NOTES = (
    "Rule-based requirement extraction from discovery findings (AI provider not configured)."
)
RULE_DESIGN_NOTES = "Rule-based test design derived from persisted requirements (non-AI)."
RULE_DATA_NOTES = "Minimal synthetic datasets generated without AI."
RULE_AUTOMATION_NOTES = (
    "Rule-based Playwright specs for acceptance target (playwright-target fixture contract)."
)

PLAYWRIGHT_PASS_SPEC = """import { test, expect } from '@playwright/test';

test('displays expected status badge', async ({ page }) => {
  await page.goto('/ui');
  await expect(page.locator('#status-badge')).toHaveText('SYSTEM OK');
});
"""

PLAYWRIGHT_FAIL_SPEC = """import { test, expect } from '@playwright/test';

test('intentional failure for verification', async ({ page }) => {
  await page.goto('/ui');
  await expect(page.locator('#status-badge')).toHaveText('THIS TEXT IS WRONG');
});
"""


def build_rule_requirements(data: RequirementAnalystInput) -> RequirementAnalystOutput:
    requirements: list[RequirementItem] = []
    incomplete: list[str] = []
    if not data.discovery_findings:
        incomplete.append("No discovery findings available to derive requirements.")
        return RequirementAnalystOutput(
            requirements=[],
            analysis_notes=RULE_ANALYSIS_NOTES,
            incomplete_areas=incomplete,
        )
    for index, finding in enumerate(data.discovery_findings[:12], start=1):
        stable = f"REQ-{index:03d}"
        ref = finding.source_file or finding.title or f"discovery:{finding.category}"
        desc = (
            f"The project should satisfy the discovered {finding.category} evidence: "
            f"{finding.title}"
        )
        if finding.value:
            desc += f" ({finding.value})"
        requirements.append(
            RequirementItem(
                stable_id=stable,
                category="functional",
                description=desc[:4000],
                priority="medium" if index > 1 else "high",
                source_reference=ref[:512],
                confidence="extracted",
                acceptance_criteria=[
                    f"Verify behaviour implied by discovery finding '{finding.title}'."
                ],
                validation_status="draft",
            )
        )
    return RequirementAnalystOutput(
        requirements=requirements,
        analysis_notes=RULE_ANALYSIS_NOTES,
        incomplete_areas=incomplete,
    )


def build_rule_test_design(data: TestDesignAgentInput) -> TestDesignAgentOutput:
    if not data.requirements:
        return TestDesignAgentOutput(
            analysis_notes=RULE_DESIGN_NOTES + " No requirements to design from.",
        )
    suite = TestSuiteItem(
        stable_id="TSU-001",
        name="Rule-based suite",
        description="Generated without AI from imported requirements.",
    )
    scenarios: list[TestScenarioItem] = []
    cases: list[TestCaseItem] = []
    for index, req in enumerate(data.requirements[:5], start=1):
        tsc = f"TSC-{index:03d}"
        scenarios.append(
            TestScenarioItem(
                stable_id=tsc,
                suite_stable_id=suite.stable_id,
                title=f"Validate {req.stable_id}",
                description=req.description[:500],
                requirement_stable_ids=[req.stable_id],
            )
        )
        cases.append(
            TestCaseItem(
                stable_id=f"TC-{index:03d}A",
                scenario_stable_id=tsc,
                requirement_stable_ids=[req.stable_id],
                title=f"Positive path for {req.stable_id}",
                test_type="positive",
                priority=req.priority if req.priority in {"critical", "high", "medium", "low"} else "medium",
                risk_level="medium",
                steps=["Launch acceptance UI", "Observe expected status badge"],
                expected_result="Status badge shows SYSTEM OK.",
                automation_suitability="high",
                derivation="derived",
            )
        )
        if index == 1:
            cases.append(
                TestCaseItem(
                    stable_id=f"TC-{index:03d}B",
                    scenario_stable_id=tsc,
                    requirement_stable_ids=[req.stable_id],
                    title=f"Negative assertion for {req.stable_id}",
                    test_type="negative",
                    priority="high",
                    risk_level="high",
                    steps=["Launch acceptance UI", "Assert incorrect badge text"],
                    expected_result="Assertion fails when badge text is wrong (verification).",
                    automation_suitability="high",
                    derivation="derived",
                )
            )
    return TestDesignAgentOutput(
        suites=[suite],
        scenarios=scenarios,
        test_cases=cases,
        analysis_notes=RULE_DESIGN_NOTES,
    )


def build_rule_test_data(data: TestDataAgentInput) -> TestDataAgentOutput:
    datasets: list[TestDatasetItem] = []
    for index, case in enumerate(data.test_cases, start=1):
        req_ids = case.requirement_stable_ids or ["REQ-001"]
        datasets.append(
            TestDatasetItem(
                stable_id=f"TD-{index:03d}",
                test_case_stable_id=case.stable_id,
                requirement_stable_ids=req_ids,
                dataset_kind="valid" if case.test_type == "positive" else "invalid",
                label=f"Rule data for {case.stable_id}",
                description=RULE_DATA_NOTES,
                values=[
                    TestDataValueItem(
                        field_name="target_path",
                        value="/ui",
                        declared_type="string",
                        is_synthetic=True,
                        is_inferred=False,
                    )
                ],
                deterministic_seed=case.stable_id,
            )
        )
    return TestDataAgentOutput(datasets=datasets, notes=RULE_DATA_NOTES)


def build_rule_automation(data: AutomationGeneratorInput) -> AutomationGeneratorOutput:
    artifacts: list[GeneratedArtifactItem] = []
    for case in data.approved_test_cases:
        is_negative = case.test_type == "negative" or "negative" in case.title.lower()
        content = PLAYWRIGHT_FAIL_SPEC if is_negative else PLAYWRIGHT_PASS_SPEC
        path = (
            f"playwright/{case.stable_id.replace('-', '_').lower()}.spec.ts"
            if is_negative
            else "playwright/pass.spec.ts"
        )
        artifacts.append(
            GeneratedArtifactItem(
                path=path,
                artifact_type="playwright_spec",
                language="typescript",
                content=content,
                test_case_stable_ids=[case.stable_id],
                notes=RULE_AUTOMATION_NOTES,
            )
        )
    if not artifacts:
        artifacts.append(
            GeneratedArtifactItem(
                path="playwright/pass.spec.ts",
                artifact_type="playwright_spec",
                language="typescript",
                content=PLAYWRIGHT_PASS_SPEC,
                test_case_stable_ids=[],
                notes=RULE_AUTOMATION_NOTES,
            )
        )
    return AutomationGeneratorOutput(
        strategy_summary=RULE_AUTOMATION_NOTES,
        target_frameworks=["playwright"],
        uncertainties=["Rule-based specs target the acceptance Playwright fixture application."],
        artifacts=artifacts,
    )