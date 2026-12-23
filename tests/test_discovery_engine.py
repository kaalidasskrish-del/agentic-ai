from pathlib import Path

from softwaretestpilot_shared.discovery.engine import discover_project_tree


def test_discovers_python_fastapi_fixture() -> None:
    root = Path(__file__).parent / "fixtures" / "acceptance" / "python-fastapi"
    findings = discover_project_tree(root)
    keys = {item.finding_key for item in findings}
    assert "fastapi" in keys or "python_pyproject" in keys


def test_discovers_node_express_fixture() -> None:
    root = Path(__file__).parent / "fixtures" / "acceptance" / "node-rest-api"
    findings = discover_project_tree(root)
    assert any(item.finding_key == "express" for item in findings)


def test_discovers_react_fixture() -> None:
    root = Path(__file__).parent / "fixtures" / "acceptance" / "react-frontend"
    findings = discover_project_tree(root)
    assert any(item.finding_key == "react" for item in findings)


def test_discovers_minimal_readme_fixture() -> None:
    root = Path(__file__).parent / "fixtures" / "acceptance" / "minimal-readme"
    findings = discover_project_tree(root)
    assert any(item.finding_key == "readme" for item in findings)


def test_discovers_docker_fixture() -> None:
    root = Path(__file__).parent / "fixtures" / "acceptance" / "fullstack-docker"
    findings = discover_project_tree(root)
    categories = {item.category for item in findings}
    assert "docker" in categories
