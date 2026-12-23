import pytest
from pydantic import ValidationError

from softwaretestpilot_shared.agents.registry import AGENT_REGISTRY, AgentId
from softwaretestpilot_shared.agents.requirement_analyst import (
    RequirementAnalystInput,
    RequirementAnalystOutput,
    RequirementItem,
)


def test_registry_lists_eight_agents() -> None:
    assert len(AGENT_REGISTRY) == 8
    assert AgentId.requirement_analyst in AGENT_REGISTRY


def test_requirement_analyst_output_schema_validation() -> None:
    item = RequirementItem(
        stable_id="REQ-001",
        category="functional",
        description="The service exposes a health endpoint.",
        priority="high",
        source_reference="src/app/main.py",
        confidence="extracted",
        acceptance_criteria=["GET /health returns 200"],
    )
    output = RequirementAnalystOutput(requirements=[item], analysis_notes="ok")
    assert output.requirements[0].stable_id == "REQ-001"


def test_requirement_analyst_rejects_invalid_stable_id() -> None:
    with pytest.raises(ValidationError):
        RequirementItem(
            stable_id="bad",
            category="functional",
            description="Something long enough here.",
            priority="low",
            source_reference="file.py",
            confidence="inferred",
        )


def test_requirement_analyst_input_requires_findings_list() -> None:
    payload = RequirementAnalystInput(
        project_name="Demo",
        project_version_label="v1",
        discovery_findings=[],
    )
    assert payload.discovery_findings == []
