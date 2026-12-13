"""The two things the agent may do to the file system: read a document, write one plan. No shell, no other path."""

import os
import re
from pathlib import Path, PurePosixPath

from stand_agent.kandidaten import kandidaten
from stand_agent.modelle import Eingabe

STANDARDS_VORSATZ = "standards"
_DOKUMENTE = ("docs", "superpowers")
_PLAENE = (*_DOKUMENTE, "plans")
_MAX_BYTES = 200_000
_DATEINAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*\.md")
_SPEC_ZEILE = re.compile(r"spec:\s*(\S+)\s*")
_GRENZE = "---"


class VerweigertError(Exception):
    """A tool call that is not allowed; the message goes back to the model."""


def lies_dokument(eingabe: Eingabe, pfad: str) -> str:
    """Read a document below `docs/superpowers/` of the repository or below `standards/` (the standards checkout).

    No `..`, no absolute path, no symlink anywhere on the way.
    """
    datei = _lesepfad(eingabe, pfad)
    if not datei.is_file():
        meldung = f"{pfad!r}: nicht gefunden"
        raise VerweigertError(meldung)
    if datei.stat().st_size > _MAX_BYTES:
        meldung = f"{pfad!r}: zu gross (mehr als {_MAX_BYTES} Bytes)"
        raise VerweigertError(meldung)
    try:
        return datei.read_text(encoding="utf-8")
    except UnicodeDecodeError as fehler:
        meldung = f"{pfad!r}: kein UTF-8-Text"
        raise VerweigertError(meldung) from fehler


def schreibe_plan(eingabe: Eingabe, dateiname: str, inhalt: str) -> str:
    """Write exactly one new file `docs/superpowers/plans/<dateiname>` and return its path.

    The header is set here: `status: freigegeben` and `spec:`. `inhalt` may start with a header that names the
    spec (one of the specs to plan); without a header the single spec to plan is used. One plan per run.
    """
    if not _DATEINAME.fullmatch(dateiname) or ".." in dateiname:
        meldung = f"Dateiname {dateiname!r}: nur Buchstaben, Ziffern, '.', '_' und '-', endet auf .md, kein Pfad"
        raise VerweigertError(meldung)
    if eingabe.geschrieben:
        meldung = "ein Plan je Lauf: es wurde schon ein Plan geschrieben"
        raise VerweigertError(meldung)
    spec, rumpf = _spec_und_rumpf(eingabe, inhalt)
    if len(inhalt.encode()) > _MAX_BYTES:
        meldung = f"Inhalt zu gross (mehr als {_MAX_BYTES} Bytes)"
        raise VerweigertError(meldung)
    ziel = _plan_verzeichnis(eingabe.repo) / dateiname
    text = f"{_GRENZE}\nstatus: freigegeben\nspec: {spec}\n{_GRENZE}\n{rumpf}"
    # O_EXCL: never overwrite; O_NOFOLLOW: a symlink in the way is not followed.
    try:
        deskriptor = os.open(ziel, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o644)
    except FileExistsError as fehler:
        meldung = f"{dateiname}: existiert bereits, wird nicht überschrieben"
        raise VerweigertError(meldung) from fehler
    with os.fdopen(deskriptor, "w", encoding="utf-8") as datei:
        datei.write(text)
    pfad = PurePosixPath(*_PLAENE, dateiname).as_posix()
    eingabe.geschrieben.append(pfad)
    return pfad


def _lesepfad(eingabe: Eingabe, pfad: str) -> Path:
    teile = _teile(pfad)
    if teile[0] == STANDARDS_VORSATZ and eingabe.standards is not None and len(teile) > 1:
        return _ohne_symlink(eingabe.standards, teile[1:], pfad)
    if teile[:2] == _DOKUMENTE and len(teile) > len(_DOKUMENTE):
        return _ohne_symlink(eingabe.repo, teile, pfad)
    meldung = f"{pfad!r}: nicht erlaubt; nur docs/superpowers/... und standards/..."
    raise VerweigertError(meldung)


def _teile(pfad: str) -> tuple[str, ...]:
    pure = PurePosixPath(pfad)
    if not pfad or "\x00" in pfad or "\\" in pfad or pure.is_absolute() or ".." in pure.parts:
        meldung = f"{pfad!r}: nicht erlaubt; relativer Pfad ohne '..'"
        raise VerweigertError(meldung)
    return pure.parts or ("",)


def _ohne_symlink(wurzel: Path, teile: tuple[str, ...], pfad: str) -> Path:
    """Below `wurzel`, no component may be a symlink: it could point anywhere."""
    aktuell = wurzel.resolve()
    for teil in teile:
        aktuell /= teil
        if aktuell.is_symlink():
            meldung = f"{pfad!r}: nicht erlaubt; Symlink im Pfad"
            raise VerweigertError(meldung)
    return aktuell


def _plan_verzeichnis(repo: Path) -> Path:
    ziel = _ohne_symlink(repo, _PLAENE, "docs/superpowers/plans")
    ziel.mkdir(parents=True, exist_ok=True)
    return ziel


def _spec_und_rumpf(eingabe: Eingabe, inhalt: str) -> tuple[str, str]:
    zu_planen = [k.pfad for k in kandidaten(eingabe.report, eingabe.belegt) if k.art == "planen"]
    genannt, rumpf = _kopf_und_rumpf(inhalt)
    spec = genannt if genannt is not None else (zu_planen[0] if len(zu_planen) == 1 else None)
    if spec is None or spec not in zu_planen:
        meldung = f"spec: {spec!r} ist keine zu planende Spec; erlaubt: {zu_planen}. Kopf mit `spec: <Pfad>` setzen."
        raise VerweigertError(meldung)
    return spec, rumpf


def _kopf_und_rumpf(inhalt: str) -> tuple[str | None, str]:
    """The `spec:` of a leading header (if any) and the text after it."""
    zeilen = inhalt.splitlines(keepends=True)
    if not zeilen or zeilen[0].strip() != _GRENZE:
        return None, inhalt if inhalt.endswith("\n") else inhalt + "\n"
    ende = next((i for i in range(1, len(zeilen)) if zeilen[i].strip() == _GRENZE), None)
    if ende is None:
        meldung = "Kopf nicht geschlossen: zweite '---'-Zeile fehlt"
        raise VerweigertError(meldung)
    treffer = [m.group(1) for zeile in zeilen[1:ende] if (m := _SPEC_ZEILE.fullmatch(zeile.strip()))]
    return (treffer[0] if treffer else None), "".join(zeilen[ende + 1 :])
