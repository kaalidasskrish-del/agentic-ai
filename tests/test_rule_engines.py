from softwaretestpilot_shared.agents.requirement_analyst import (
    DiscoveryContextItem,
    RequirementAnalystInput,
)
from softwaretestpilot_shared.agents.rule_engines import (
    build_rule_requirements,
    build_rule_test_design,
)
from softwaretestpilot_shared.agents.test_design import RequirementContextItem, TestDesignAgentInput


def test_rule_requirements_from_discovery() -> None:
    inp = RequirementAnalystInput(
        project_name="Demo",
        project_version_label="v1",
        discovery_findings=[
            DiscoveryContextItem(
                category="language",
                title="Python",
                value="3.12",
                source_file="README.md",
                confidence="high",
                evidence="readme",
            )
        ],
    )
    out = build_rule_requirements(inp)
    assert len(out.requirements) == 1
    assert out.requirements[0].stable_id == "REQ-001"
    assert out.requirements[0].confidence == "extracted"


def test_rule_test_design_creates_pass_and_fail_case() -> None:
    inp = TestDesignAgentInput(
        project_name="Demo",
        project_version_label="v1",
        requirements=[
            RequirementContextItem(
                stable_id="REQ-001",
                category="functional",
                description="Status badge visible",
                priority="high",
                source_reference="README.md",
            )
        ],
    )
    out = build_rule_test_design(inp)
    assert len(out.test_cases) >= 2
    types = {c.test_type for c in out.test_cases}
    assert "positive" in types and "negative" in types