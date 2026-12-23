from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class AgentId(StrEnum):
    project_understanding = "project_understanding"
    requirement_analyst = "requirement_analyst"
    test_design = "test_design"
    test_data = "test_data"
    api_automation = "api_automation"
    ui_automation = "ui_automation"
    failure_analysis = "failure_analysis"
    quality_assessment = "quality_assessment"


@dataclass(frozen=True, slots=True)
class AgentDefinition:
    agent_id: AgentId
    name: str
    version: str
    responsibility: str
    timeout_seconds: int
    max_retries: int


AGENT_REGISTRY: dict[AgentId, AgentDefinition] = {
    AgentId.project_understanding: AgentDefinition(
        agent_id=AgentId.project_understanding,
        name="Project Understanding Agent",
        version="1.0.0",
        responsibility="Static and structured project intelligence.",
        timeout_seconds=600,
        max_retries=1,
    ),
    AgentId.requirement_analyst: AgentDefinition(
        agent_id=AgentId.requirement_analyst,
        name="Requirement Analyst Agent",
        version="1.0.0",
        responsibility="Extract and analyze requirements from project evidence.",
        timeout_seconds=300,
        max_retries=2,
    ),
    AgentId.test_design: AgentDefinition(
        agent_id=AgentId.test_design,
        name="Test Design Agent",
        version="1.0.0",
        responsibility="Convert persisted requirements into structured test artifacts.",
        timeout_seconds=600,
        max_retries=2,
    ),
    AgentId.test_data: AgentDefinition(
        agent_id=AgentId.test_data,
        name="Test Data Agent",
        version="1.0.0",
        responsibility="Generate synthetic, constraint-aware datasets for test cases.",
        timeout_seconds=600,
        max_retries=2,
    ),
    AgentId.api_automation: AgentDefinition(
        agent_id=AgentId.api_automation,
        name="Automation Generator Agent",
        version="1.0.0",
        responsibility="Generate validated Playwright and API automation from approved tests.",
        timeout_seconds=900,
        max_retries=2,
    ),
    AgentId.ui_automation: AgentDefinition(
        agent_id=AgentId.ui_automation,
        name="UI Automation Agent",
        version="1.0.0",
        responsibility="Playwright spec generation (via automation generation activity).",
        timeout_seconds=900,
        max_retries=2,
    ),
    AgentId.failure_analysis: AgentDefinition(
        agent_id=AgentId.failure_analysis,
        name="Failure Analysis Agent",
        version="1.0.0",
        responsibility="Investigate execution failures using persisted evidence.",
        timeout_seconds=600,
        max_retries=2,
    ),
    AgentId.quality_assessment: AgentDefinition(
        agent_id=AgentId.quality_assessment,
        name="Quality Intelligence Agent",
        version="1.0.0",
        responsibility="Compute quality metrics and assessments from persisted project data.",
        timeout_seconds=600,
        max_retries=2,
    ),
}
