"""Checks the rules and skills, the repository's documentation for Claude (see .claude/rules/instructions.md):

- every link in a rule, a skill or a `CLAUDE.md` resolves to a file or folder (inline and reference-style
  links; web links and #anchors aren't checked);
- every glob in a rule's `paths:` matches at least one file, each glob on its own;
- every rule has `paths:`, except the always-loaded ones at the root (constitution, workflow, sources);
- every skill's `SKILL.md` opens with frontmatter naming it as its folder does, and gives its `description`
  (and any `argument-hint`) as one double-quoted string, so no ` #` or `: ` inside can cut it short or
  break the YAML.

Rules are every `.md` under a `.claude/rules/` in the repository (the root's and each part's, such as `engine/`'s,
subfolders included), their `paths:` relative to the folder holding that `.claude/`; skills are every
`.md` under a `.claude/skills/`. Files are the ones git sees (tracked, or new and not ignored), so build
output and other worktrees don't count. Run by `uv run piano check`; on its own,
`uv run python -m grandpiano.rules_check`.
"""

import re
import subprocess
import sys
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[2]
ALWAYS_LOADED = {"constitution.md", "workflow.md", "sources.md"}
RULE = re.compile(r"^(?:(.+)/)?\.claude/rules/(.+\.md)$")
SKILL = re.compile(r"^(?:.+/)?\.claude/skills/.+\.md$")
SKILL_FILE = re.compile(r"^(?:.+/)?\.claude/skills/([^/]+)/SKILL\.md$")
QUOTED = re.compile(r'^"(?:[^"\\]|\\.)*"$')
SKILL_NAME = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
DESCRIPTION_MAX = 1536  # Claude Code's skill listing cuts description and when_to_use beyond this
INDEX = re.compile(r"^(?:.+/)?CLAUDE\.md$")
LINK = re.compile(r"!?\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REFERENCE = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?([^\s>]+)>?")
FENCE = re.compile(r"^\s*(```|~~~)")
INLINE_CODE = re.compile(r"`[^`]*`")
SCHEME = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.-]*:")


@dataclass(frozen=True)
class Problem:
    file: str
    line: int
    message: str

    def __str__(self) -> str:
        return f"{self.file}:{self.line}: {self.message}"


def git_files(root: Path) -> list[str]:
    """The files git sees under root: tracked, or untracked and not ignored, as POSIX paths."""
    done = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard", "-z"],
        cwd=root,
        capture_output=True,
        check=True,
    )
    names = done.stdout.decode("utf-8").split("\0")
    return sorted({n for n in names if n and (root / n).exists()})


def frontmatter_paths(text: str) -> tuple[list[tuple[str, int]] | None, int]:
    """The globs a rule's frontmatter gives in `paths:`, each with its line number, or None if it
    has no `paths:`; and the line the body starts on. Reads the simple YAML the rules use: a list of
    `- "glob"` items, a flow list `["a", "b"]`, or one glob."""
    lines = text.splitlines()
    if not lines or lines[0].strip() != "---":
        return None, 1
    try:
        end = next(i for i in range(1, len(lines)) if lines[i].strip() == "---")
    except StopIteration:
        return None, 1
    globs: list[tuple[str, int]] | None = None
    in_paths = False
    for i in range(1, end):
        line = lines[i]
        key = re.match(r"^([A-Za-z_-]+):\s*(.*)$", line)
        if key:
            in_paths = key[1] == "paths"
            if in_paths:
                globs = []
                value = key[2].strip()
                if value.startswith("["):
                    globs += [(unquote_yaml(v), i + 1) for v in split_flow(value.strip()[1:-1]) if v.strip()]
                elif value:
                    globs.append((unquote_yaml(value), i + 1))
            continue
        item = re.match(r"^\s*-\s+(.+)$", line)
        if in_paths and item and globs is not None:
            globs.append((unquote_yaml(item[1]), i + 1))
    return globs, end + 2


def split_flow(value: str) -> list[str]:
    """A YAML flow list's items, split on commas outside quotes and braces (`{ts,tsx}` stays whole)."""
    items: list[str] = []
    current = ""
    quote = ""
    depth = 0
    for c in value:
        if quote:
            quote = "" if c == quote else quote
        elif c in "\"'":
            quote = c
        elif c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
        elif c == "," and depth == 0:
            items.append(current)
            current = ""
            continue
        current += c
    return [*items, current]


def unquote_yaml(value: str) -> str:
    """A YAML scalar without its quotes, or without a trailing comment if it's unquoted."""
    value = value.strip()
    if value[:1] not in "\"'":
        value = re.sub(r"\s+#.*$", "", value)
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def check_skill_frontmatter(file: str, folder: str, text: str) -> list[Problem]:
    """A problem for each way a skill's frontmatter could fail to load whole: none at all, a `name`
    other than its folder's, no `description`, or a `description` or `argument-hint` that isn't one
    double-quoted string (unquoted, a ` #` starts a YAML comment and a `: ` breaks the YAML)."""
    lines = text.splitlines()
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if not lines or lines[0].strip() != "---" or end is None:
        return [Problem(file, 1, "no frontmatter (--- name, description ---)")]
    values: dict[str, tuple[str, int]] = {}
    for i in range(1, end):
        entry = re.match(r"^([A-Za-z_-]+):\s*(.*)$", lines[i])
        if entry:
            values[entry[1]] = (entry[2].strip(), i + 1)
    problems: list[Problem] = []
    name, line = values.get("name", ("", 1))
    if unquote_yaml(name) != folder or not SKILL_NAME.match(folder):
        problems.append(Problem(file, line, f"name: must be the folder's, {folder} (lower case, hyphens)"))
    if "description" not in values:
        problems.append(Problem(file, 1, "no description: (the skill can't be matched without one)"))
    for key in ("description", "argument-hint"):
        if key not in values:
            continue
        value, line = values[key]
        if not QUOTED.match(value):
            problems.append(Problem(file, line, f'{key}: must be one double-quoted string, "..." on its line'))
        elif key == "description" and len(value) - 2 > DESCRIPTION_MAX:
            problems.append(Problem(file, line, f"description: over {DESCRIPTION_MAX} characters, cut in the listing"))
    return problems


def expand_braces(glob: str) -> list[str]:
    """`a/*.{h,cpp}` as `a/*.h` and `a/*.cpp`, nested braces included."""
    match = re.search(r"\{([^{}]*)\}", glob)
    if not match:
        return [glob]
    head, tail = glob[: match.start()], glob[match.end() :]
    return [g for option in match[1].split(",") for g in expand_braces(head + option + tail)]


def glob_regex(glob: str) -> re.Pattern[str]:
    """A glob as a regex over POSIX paths: `**` any number of folders (none included), `*` and `?`
    within one name."""
    out = ""
    i = 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif glob.startswith("**", i):
            out += ".*"
            i += 2
        elif glob[i] == "*":
            out += "[^/]*"
            i += 1
        elif glob[i] == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(glob[i])
            i += 1
    return re.compile(out + "$")


def glob_matches(glob: str, files: Iterable[str]) -> bool:
    """Whether a glob, braces expanded, matches any of the files (POSIX paths relative to its base)."""
    patterns = [glob_regex(g) for g in expand_braces(glob.removeprefix("./"))]
    return any(p.match(f) for f in files for p in patterns)


def links(text: str, first_line: int = 1) -> list[tuple[str, int]]:
    """The link targets in markdown, with their line numbers, outside code blocks and inline code."""
    found: list[tuple[str, int]] = []
    fence = ""  # the marker of the open code block, if any
    for number, line in enumerate(text.splitlines()[first_line - 1 :], start=first_line):
        marker = FENCE.match(line)
        if marker and (not fence or marker[1] == fence):
            fence = "" if fence else marker[1]
            continue
        if fence:
            continue
        reference = REFERENCE.match(line)
        if reference:
            found.append((reference[1], number))
            continue
        found += [(m[1], number) for m in LINK.finditer(INLINE_CODE.sub("", line))]
    return found


def check_links(root: Path, file: str, text: str, body_line: int) -> list[Problem]:
    """A problem for each relative link in the file that doesn't resolve."""
    problems: list[Problem] = []
    base = (root / file).parent
    for target, line in links(text, body_line):
        if SCHEME.match(target) or target.startswith("#"):
            continue
        path = unquote(target.split("#", 1)[0].split("?", 1)[0])
        resolved = (root / path.lstrip("/")) if path.startswith("/") else (base / path)
        if not resolved.exists():
            problems.append(Problem(file, line, f"dead link: {target}"))
    return problems


def check(root: Path, files: list[str]) -> list[Problem]:
    """Every problem with the rules and skills among the files (POSIX paths relative to root)."""
    problems: list[Problem] = []
    for file in files:
        rule = RULE.match(file)
        if not rule and not SKILL.match(file) and not INDEX.match(file):
            continue
        text = (root / file).read_text(encoding="utf-8")
        globs, body_line = frontmatter_paths(text)
        problems += check_links(root, file, text, body_line)
        skill = SKILL_FILE.match(file)
        if skill:
            problems += check_skill_frontmatter(file, skill[1], text)
        if not rule:
            continue
        part = rule[1] or ""
        if globs is None:
            if not (part == "" and rule[2] in ALWAYS_LOADED):
                problems.append(Problem(file, 1, "no paths: (only constitution, workflow and sources load always)"))
            continue
        if not globs:
            problems.append(Problem(file, 1, "paths: is empty"))
        prefix = f"{part}/" if part else ""
        under_part = [f.removeprefix(prefix) for f in files if f.startswith(prefix)]
        for glob, line in globs:
            if not glob_matches(glob, under_part):
                where = f" (relative to {part}/)" if part else ""
                problems.append(Problem(file, line, f"paths: glob matches no file{where}: {glob}"))
    return problems


def main() -> None:
    problems = check(ROOT, git_files(ROOT))
    for problem in problems:
        print(problem)
    if problems:
        print(f"{len(problems)} problem(s) in the rules and skills.", file=sys.stderr)
        sys.exit(1)
    print(
        "Rules and skills: links resolve, every paths: glob matches, every rule is scoped, "
        "every skill's frontmatter is whole."
    )


if __name__ == "__main__":
    main()
