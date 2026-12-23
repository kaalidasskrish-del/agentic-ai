from softwaretestpilot_shared.agents.registry import AGENT_REGISTRY, AgentId
from softwaretestpilot_shared.agents.test_data import (
    TestDataAgentOutput,
    TestDatasetItem,
    TestDataValueItem,
)
from softwaretestpilot_shared.agents.test_design import (
    TestCaseItem,
    TestDesignAgentOutput,
    TestScenarioItem,
    TestSuiteItem,
)


def test_test_design_and_data_agents_are_versioned() -> None:
    assert AGENT_REGISTRY[AgentId.test_design].version == "1.0.0"
    assert AGENT_REGISTRY[AgentId.test_data].version == "1.0.0"


def test_test_design_output_traceability_fields() -> None:
    output = TestDesignAgentOutput(
        suites=[TestSuiteItem(stable_id="TSU-001", name="Auth suite", description="")],
        scenarios=[
            TestScenarioItem(
                stable_id="TSC-001",
                suite_stable_id="TSU-001",
                title="Login",
                requirement_stable_ids=["REQ-001"],
            )
        ],
        test_cases=[
            TestCaseItem(
                stable_id="TC-001",
                scenario_stable_id="TSC-001",
                requirement_stable_ids=["REQ-001"],
                title="Valid login",
                test_type="positive",
                priority="high",
                risk_level="medium",
                steps=["Submit valid credentials"],
                expected_result="User is authenticated.",
                derivation="derived",
            )
        ],
    )
    assert output.test_cases[0].requirement_stable_ids == ["REQ-001"]


def test_test_data_output_links_case_and_requirements() -> None:
    output = TestDataAgentOutput(
        datasets=[
            TestDatasetItem(
                stable_id="TD-001",
                test_case_stable_id="TC-001",
                requirement_stable_ids=["REQ-001"],
                dataset_kind="valid",
                label="Valid user",
                values=[
                    TestDataValueItem(
                        field_name="email",
                        value="synthetic-user@example.test",
                        declared_type="string",
                    )
                ],
            )
        ]
    )
    assert output.datasets[0].test_case_stable_id == "TC-001"