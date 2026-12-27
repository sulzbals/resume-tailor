"""The import rules in plan.md: facts and layout never depend on the LLM."""

import ast

import pytest

from tests.conftest import ROOT

PACKAGE = ROOT / "src" / "resume_tailor"
NON_DETERMINISTIC = ("resume_tailor.llm", "resume_tailor.workflow", "langgraph", "openai")


def imports(path) -> set[str]:
    found = set()
    for node in ast.walk(ast.parse(path.read_text("utf-8"))):
        if isinstance(node, ast.Import):
            found |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, f"{path}: use absolute imports"
            found |= {f"{node.module}.{alias.name}" for alias in node.names}
    return found


def matches(name: str, prefixes) -> bool:
    return any(name == p or name.startswith(p + ".") for p in prefixes)


def files(pattern):
    return [pytest.param(p, id=str(p.relative_to(PACKAGE))) for p in sorted(PACKAGE.glob(pattern))]


@pytest.mark.parametrize("path", files("domain/*.py"))
def test_domain_is_independent(path):
    for name in imports(path):
        assert not name.startswith("resume_tailor") or matches(name, ["resume_tailor.domain"])
        assert not matches(name, ["langgraph", "openai", "jinja2", "typer"])


@pytest.mark.parametrize(
    "path",
    [
        param
        for param in files("**/*.py")
        if param.values[0].relative_to(PACKAGE).parts[0] not in {"llm", "workflow.py", "cli.py"}
    ],
)
def test_deterministic_modules_never_import_the_llm(path):
    assert not [name for name in imports(path) if matches(name, NON_DETERMINISTIC)]
