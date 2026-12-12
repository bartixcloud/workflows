"""Read the tracked documents of a repository. All git and file access lives here."""

import os
import shutil
import subprocess  # ruff: ignore[suspicious-subprocess-import]
from pathlib import Path, PurePosixPath

from stand.dokumente import lies_dokument
from stand.modelle import Art, Dokument, StandError

WURZELN = {"docs/superpowers/specs": Art.SPEC, "docs/superpowers/plans": Art.PLAN}


def lade_dokumente(repo: Path) -> list[Dokument]:
    """All tracked .md files below the two roots, with paths relative to repo."""
    ausgabe = _git(repo, "ls-files", "-z", "--", *WURZELN)
    pfade = sorted({pfad for pfad in ausgabe.split("\0") if pfad.lower().endswith(".md")})
    if not pfade:
        meldung = f"keine Dokumente unter {' und '.join(WURZELN)} in {repo}"
        raise StandError(meldung)
    return [_lade(repo, pfad) for pfad in pfade]


def kopf_commit(repo: Path) -> str:
    """The commit HEAD points to."""
    return _git(repo, "rev-parse", "--verify", "HEAD").strip()


def _git(repo: Path, *argumente: str) -> str:
    git = shutil.which("git")
    if git is None:
        meldung = f"git {argumente[0]} in {repo}: git nicht gefunden"
        raise StandError(meldung)
    try:
        # suspicious-subprocess-import (import above) and subprocess-without-shell-equals-true: git is the
        # only way to list the tracked documents; fixed argv, no shell; the caller supplies only the
        # repository path and the git subcommand.
        ergebnis = subprocess.run(  # ruff: ignore[subprocess-without-shell-equals-true]
            [git, "-C", str(repo), *argumente],
            check=True,
            capture_output=True,
            env=_git_umgebung(),
        )
        return ergebnis.stdout.decode(errors="surrogateescape")
    except subprocess.CalledProcessError as fehler:
        meldung = f"git {argumente[0]} in {repo}: {fehler.stderr.decode(errors='replace').strip()}"
        raise StandError(meldung) from fehler
    except OSError as fehler:
        meldung = f"git {argumente[0]} in {repo}: {fehler}"
        raise StandError(meldung) from fehler


# Variables that redirect git to another repository or change how pathspecs match:
# the repository is whatever -C says, and the roots match literally.
_UMLEITEND = {
    "GIT_DIR",
    "GIT_WORK_TREE",
    "GIT_INDEX_FILE",
    "GIT_COMMON_DIR",
    "GIT_OBJECT_DIRECTORY",
    "GIT_ALTERNATE_OBJECT_DIRECTORIES",
    "GIT_NAMESPACE",
    "GIT_PREFIX",
}


def _git_umgebung() -> dict[str, str]:
    return {
        name: wert for name, wert in os.environ.items() if name not in _UMLEITEND and not name.endswith("_PATHSPECS")
    }


def _lade(repo: Path, pfad: str) -> Dokument:
    art = next((art for wurzel, art in WURZELN.items() if pfad.startswith(f"{wurzel}/")), None)
    if art is None:
        meldung = f"{pfad}: liegt unter keiner Wurzel"
        raise StandError(meldung)
    if _ist_kein_utf8(pfad):
        # Not even printable: list it under a lossy name instead of reading it.
        sichtbar = pfad.encode(errors="surrogateescape").decode(errors="replace")
        return _unlesbar(sichtbar, art, "Dateiname ist kein UTF-8")
    datei = repo / pfad
    # A symlink may point anywhere on the runner, so it is never followed.
    if datei.is_symlink():
        return _unlesbar(pfad, art, "symbolischer Link")
    try:
        text = datei.read_bytes().decode()
    except UnicodeDecodeError:
        return _unlesbar(pfad, art, "keine UTF-8-Datei")
    except OSError as fehler:
        meldung = f"{pfad}: nicht lesbar: {fehler.strerror}"
        raise StandError(meldung) from fehler
    return lies_dokument(pfad, art, text)


def _unlesbar(pfad: str, art: Art, fehler: str) -> Dokument:
    return Dokument(pfad=pfad, art=art, titel=PurePosixPath(pfad).stem, fehler=fehler)


def _ist_kein_utf8(text: str) -> bool:
    try:
        text.encode()
    except UnicodeEncodeError:
        return True
    return False
