import subprocess
from collections.abc import Callable
from pathlib import Path

import pytest

ErstelleRepo = Callable[[dict[str, str | bytes]], Path]

SPEC = "---\nstatus: freigegeben\n---\n# Garten\n"
PLAN = "---\nstatus: fertig\nspec: docs/superpowers/specs/garten.md\n---\n# Beet\n"
GUELTIG: dict[str, str | bytes] = {
    "docs/superpowers/specs/garten.md": SPEC,
    "docs/superpowers/plans/beet.md": PLAN,
}


def git(repo: Path, *argumente: str) -> None:
    # CI runners have no identity, developer machines may sign: pin both.
    optionen = ["-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]
    subprocess.run(["git", "-C", str(repo), *optionen, *argumente], check=True, capture_output=True)


def schreibe(repo: Path, dateien: dict[str, str | bytes]) -> None:
    for name, inhalt in dateien.items():
        datei = repo / name
        datei.parent.mkdir(parents=True, exist_ok=True)
        datei.write_bytes(inhalt.encode() if isinstance(inhalt, str) else inhalt)


@pytest.fixture
def erstelle_repo(tmp_path: Path) -> ErstelleRepo:
    def erstelle(dateien: dict[str, str | bytes]) -> Path:
        repo = tmp_path / "beispiel"
        repo.mkdir()
        git(repo, "init", "-q")
        schreibe(repo, dateien)
        git(repo, "add", "-A")
        git(repo, "commit", "-q", "--allow-empty", "-m", "stand")
        return repo

    return erstelle
