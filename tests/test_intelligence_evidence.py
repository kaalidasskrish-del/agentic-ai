from softwaretestpilot_shared.agents.failure_analysis import FailedTestContext, FailureEvidenceRef
from softwaretestpilot_workers.activities.intelligence import _structured_evidence_refs


def test_structured_evidence_refs_include_artifact_keys() -> None:
    test = FailedTestContext(
        test_result_id="tr-1",
        test_name="demo::fail",
        nodeid="demo::fail",
        failure_message="Timed out",
        evidence=[
            FailureEvidenceRef(
                artifact_id="a1",
                evidence_type="screenshot",
                silo_key="workspaces/ws/executions/e/tasks/t/x.png",
            )
        ],
    )
    refs = _structured_evidence_refs(test, ["screenshot"])
    assert any(r.get("silo_key") and r.get("artifact_id") == "a1" for r in refs)