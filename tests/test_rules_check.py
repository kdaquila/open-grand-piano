"""The rules-and-skills check (src/grandpiano/rules_check.py): the three broken cases it must catch,
and the things it must let through."""

from pathlib import Path

from grandpiano.rules_check import ROOT, check, expand_braces, frontmatter_paths, git_files, glob_matches, links


def make(root: Path, files: dict[str, str]) -> list[str]:
    """Writes the files under root and returns their paths, as git would list them."""
    for name, text in files.items():
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    return sorted(files)


def rule(paths: list[str], body: str = "# A rule\n") -> str:
    return "---\npaths:\n" + "".join(f'  - "{p}"\n' for p in paths) + "---\n\n" + body


def skill(body: str, frontmatter: str = 'name: guide\ndescription: "Use when: asked #n."\n') -> str:
    return "---\n" + frontmatter + "---\n\n" + body


GOOD = {
    ".claude/rules/constitution.md": "# How we work\n\nSee [workflow](workflow.md).\n",
    ".claude/rules/workflow.md": "# Workflow\n",
    ".claude/rules/strings.md": rule(["model/strings.py"], "See [the research](../../docs/research/strings.md#top).\n"),
    ".claude/skills/guide/SKILL.md": skill("Run [it](../../../model/strings.py).\n"),
    "engine/.claude/rules/cpp.md": rule(["sound-engine/**/*.{hpp,cpp}"]),
    "engine/sound-engine/a/b.cpp": "",
    "model/strings.py": "",
    "docs/research/strings.md": "",
}


def test_a_good_tree_passes(tmp_path: Path) -> None:
    assert check(tmp_path, make(tmp_path, GOOD)) == []


def test_the_repository_passes() -> None:
    assert [str(p) for p in check(ROOT, git_files(ROOT))] == []


# The three broken cases.


def test_a_dead_link_fails(tmp_path: Path) -> None:
    files = make(
        tmp_path, {**GOOD, ".claude/rules/strings.md": rule(["model/strings.py"], "See [x](../../gone.md).\n")}
    )
    problems = check(tmp_path, files)
    assert [(p.file, p.line) for p in problems] == [(".claude/rules/strings.md", 6)]
    assert "dead link: ../../gone.md" in problems[0].message


def test_a_dead_link_in_a_skill_fails(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, ".claude/skills/guide/SKILL.md": skill("[x](nowhere.md)\n")})
    assert [p.file for p in check(tmp_path, files)] == [".claude/skills/guide/SKILL.md"]


def test_a_stale_paths_glob_fails(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, ".claude/rules/strings.md": rule(["model/strings.py", "docs/old-plan.md"])})
    problems = check(tmp_path, files)
    assert [(p.file, p.line) for p in problems] == [(".claude/rules/strings.md", 4)]
    assert "docs/old-plan.md" in problems[0].message


def test_a_part_glob_is_relative_to_its_part(tmp_path: Path) -> None:
    # engine/'s globs are relative to engine/: "engine/sound-engine/**" matches nothing there.
    files = make(tmp_path, {**GOOD, "engine/.claude/rules/cpp.md": rule(["engine/sound-engine/**"])})
    problems = check(tmp_path, files)
    assert [p.file for p in problems] == ["engine/.claude/rules/cpp.md"]
    assert "relative to engine/" in problems[0].message


def test_a_rule_without_paths_fails(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, ".claude/rules/strings.md": "# Strings, for every session\n"})
    problems = check(tmp_path, files)
    assert [(p.file, p.message.split(" (")[0]) for p in problems] == [(".claude/rules/strings.md", "no paths:")]


def test_only_the_roots_always_loaded_rules_may_skip_paths(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, "engine/.claude/rules/workflow.md": "# The engine's own workflow\n"})
    assert [p.file for p in check(tmp_path, files)] == ["engine/.claude/rules/workflow.md"]


# What it must let through.


def test_code_web_links_and_anchors_are_not_checked(tmp_path: Path) -> None:
    body = (
        "[web](https://example.com/x) [mail](mailto:a@b.c) [here](#why)\n"
        "`[not a link](gone.md)`\n"
        "```markdown\n[in a template](gone.md)\n```\n"
    )
    files = make(tmp_path, {**GOOD, ".claude/rules/strings.md": rule(["model/strings.py"], body)})
    assert check(tmp_path, files) == []


def test_links_reports_line_numbers_from_the_body() -> None:
    assert links("---\na: b\n---\n[x](y.md)\n", first_line=4) == [("y.md", 4)]


def test_frontmatter_forms() -> None:
    assert frontmatter_paths(rule(["a/**", "b.md"]))[0] == [("a/**", 3), ("b.md", 4)]
    assert frontmatter_paths('---\npaths: ["a/**", "b.md"]\n---\n')[0] == [("a/**", 2), ("b.md", 2)]
    assert frontmatter_paths("---\npaths: a/**\n---\n")[0] == [("a/**", 2)]
    assert frontmatter_paths("---\nname: x\n---\n")[0] is None
    assert frontmatter_paths("# No frontmatter\n")[0] is None


def test_globs() -> None:
    assert expand_braces("a/*.{h,cpp}") == ["a/*.h", "a/*.cpp"]
    assert glob_matches("**/CMakeLists.txt", ["CMakeLists.txt"])
    assert glob_matches("**/CMakeLists.txt", ["a/b/CMakeLists.txt"])
    assert glob_matches("web-ui/**", ["web-ui/src/app.tsx"])
    assert not glob_matches("web-ui/*", ["web-ui/src/app.tsx"])
    assert glob_matches("sound-engine/**/*.{hpp,cpp,h}", ["sound-engine/x.h"])
    assert not glob_matches("model/*.py", ["model.py"])


# Found by code review: the shapes a rule may take, and the links an index holds.


def test_a_rule_in_a_subfolder_is_checked(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, ".claude/rules/model/strings.md": rule(["model/gone.py"], "[x](nowhere.md)\n")})
    problems = check(tmp_path, files)
    assert sorted(p.message.split(":")[0] for p in problems) == ["dead link", "paths"]
    # The always-loaded names are exempt only at the root of the root's rules.
    files = make(tmp_path, {**GOOD, ".claude/rules/model/workflow.md": "# Not the workflow\n"})
    assert [p.file for p in check(tmp_path, files)] == [".claude/rules/model/workflow.md"]


def test_a_dead_link_in_a_claude_md_fails(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, "engine/CLAUDE.md": "# Engine\n\n- [plan](docs/plan/README.md)\n"})
    assert [(p.file, p.line) for p in check(tmp_path, files)] == [("engine/CLAUDE.md", 3)]


def test_reference_links_and_mixed_fences() -> None:
    text = "[Igrec][1]\n\n[1]: ../gone.md\n~~~\n```\n[in code](x.md)\n~~~\n[after](y.md)\n"
    assert links(text) == [("../gone.md", 3), ("y.md", 8)]


def test_more_frontmatter_forms() -> None:
    assert frontmatter_paths("---\npaths: [\"web-ui/**/*.{ts,tsx}\", 'b, c.md']\n---\n")[0] == [
        ("web-ui/**/*.{ts,tsx}", 2),
        ("b, c.md", 2),
    ]
    assert frontmatter_paths('---\npaths:\n- "model/**"\n- model/x.py  # the x\n---\n')[0] == [
        ("model/**", 3),
        ("model/x.py", 4),
    ]


# A skill's frontmatter, which Claude Code must parse whole to list the skill.


def skill_problems(tmp_path: Path, frontmatter: str) -> list[tuple[int, str]]:
    files = make(tmp_path, {**GOOD, ".claude/skills/guide/SKILL.md": skill("# Guide\n", frontmatter)})
    return [(p.line, p.message.split(":")[0]) for p in check(tmp_path, files)]


def test_an_unquoted_description_fails(tmp_path: Path) -> None:
    # Unquoted, " #" starts a YAML comment and cuts the description at "PR with".
    assert skill_problems(tmp_path, "name: guide\ndescription: Opens the PR with `Closes #n`.\n") == [
        (3, "description")
    ]


def test_an_unquoted_argument_hint_fails(tmp_path: Path) -> None:
    frontmatter = 'name: guide\ndescription: "d"\nargument-hint: [open | apply <changeset>]\n'
    assert skill_problems(tmp_path, frontmatter) == [(4, "argument-hint")]


def test_a_stray_quote_inside_fails(tmp_path: Path) -> None:
    assert skill_problems(tmp_path, 'name: guide\ndescription: "asked to "open it", or"\n') == [(3, "description")]


def test_an_escaped_quote_passes(tmp_path: Path) -> None:
    assert skill_problems(tmp_path, 'name: guide\ndescription: "asked to \\"open it\\""\n') == []


def test_a_skill_named_unlike_its_folder_fails(tmp_path: Path) -> None:
    assert skill_problems(tmp_path, 'name: guides\ndescription: "d"\n') == [(2, "name")]


def test_a_skill_without_description_or_frontmatter_fails(tmp_path: Path) -> None:
    assert skill_problems(tmp_path, "name: guide\n") == [(1, "no description")]
    files = make(tmp_path, {**GOOD, ".claude/skills/guide/SKILL.md": "# Guide\n"})
    assert [p.message.split(" (")[0] for p in check(tmp_path, files)] == ["no frontmatter"]


def test_a_too_long_description_fails(tmp_path: Path) -> None:
    long = "x" * 1537
    assert skill_problems(tmp_path, f'name: guide\ndescription: "{long}"\n') == [(3, "description")]


def test_a_skills_reference_file_is_not_a_skill(tmp_path: Path) -> None:
    files = make(tmp_path, {**GOOD, ".claude/skills/guide/views.md": "# Every view\n"})
    assert check(tmp_path, files) == []
