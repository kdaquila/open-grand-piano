import pytest

from fem_study.felt_gate.viewer_record_text import viewer_record_text


@pytest.mark.parametrize(
    "name",
    [
        "../pyproject.toml",
        "results/../../pyproject.toml",
        "results/..\\..\\pyproject.toml",
        "tests/conftest.py",
        "results/notes.txt",
        "records/",
        "",
    ],
)
def test_names_outside_the_two_folders_are_refused(name: str) -> None:
    """The viewer reads .jsonl records in results/ and records/ only, never a climbing path."""
    assert viewer_record_text(name) is None
