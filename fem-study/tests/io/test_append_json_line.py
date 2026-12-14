import json
from pathlib import Path

from fem_study.io.append_json_line import append_json_line


def test_lines_are_appended_in_order_and_readable(tmp_path: Path) -> None:
    """Each call adds one complete JSON line after the ones before it."""
    path = tmp_path / "record.jsonl"
    append_json_line(path, {"kind": "header", "law": {"exponent": 3.8}})
    append_json_line(path, {"kind": "step", "force_n": 1.5})
    lines = path.read_text(encoding="utf-8").splitlines()
    assert [json.loads(line)["kind"] for line in lines] == ["header", "step"]
    assert json.loads(lines[1])["force_n"] == 1.5
