import subprocess
from pathlib import Path

from beartype import beartype
from jaxtyping import jaxtyped


@jaxtyped(typechecker=beartype)
def git_commit(folder: Path) -> str:
    """The commit the repository at folder is on, with "+changes" if its tree is dirty.

    A typed wrapper around `git rev-parse HEAD` and `git status --porcelain`; "unknown" if
    git isn't there or folder isn't in a repository.
    """
    try:
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=folder, capture_output=True, text=True, check=True
        ).stdout.strip()
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=folder, capture_output=True, text=True, check=True
        ).stdout.strip()
    except OSError, subprocess.CalledProcessError:
        return "unknown"
    return head + ("+changes" if status else "")
