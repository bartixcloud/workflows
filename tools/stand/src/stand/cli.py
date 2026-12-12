"""Command line: stand check and stand report."""

import argparse
import sys
from pathlib import Path

from stand.modelle import StandError
from stand.pruefung import einzeilig, pruefe
from stand.repo import kopf_commit, lade_dokumente
from stand.report import als_markdown, erstelle_report


def main(argv: list[str] | None = None) -> int:
    """0 ok, 1 findings, 2 operating failure."""
    argumente = _parser().parse_args(argv)
    try:
        if argumente.befehl == "report":
            return _report(argumente.repo, argumente.name, argumente.json, argumente.markdown)
        return _check(argumente.repo)
    except StandError as fehler:
        print(f"stand: {einzeilig(str(fehler))}", file=sys.stderr)
        return 2
    # catch-exception-or-base-exception: an uncaught exception would exit 1, which means "findings"; every
    # failure to operate must exit 2, so the catch-all is the contract here.
    except Exception as fehler:  # ruff: ignore[catch-exception-or-base-exception]
        print(f"stand: interner Fehler: {einzeilig(repr(fehler))}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stand", description=__doc__)
    befehle = parser.add_subparsers(dest="befehl", required=True)
    check = befehle.add_parser("check", help="Köpfe und spec:-Verweise prüfen")
    check.add_argument("--repo", type=Path, required=True)
    report = befehle.add_parser("report", help="Status aller Dokumente auflisten")
    report.add_argument("--repo", type=Path, required=True)
    report.add_argument("--name", help="Name in der Kopfzeile (Standard: Verzeichnisname)")
    report.add_argument("--json", type=Path, help="Report als JSON in diese Datei schreiben")
    report.add_argument("--markdown", type=Path, help="Report als Markdown in diese Datei schreiben")
    return parser


def _check(repo: Path) -> int:
    dokumente = lade_dokumente(repo)
    meldungen = pruefe(dokumente)
    for meldung in meldungen:
        print(meldung)
    if meldungen:
        return 1
    print(f"stand: {len(dokumente)} Dokumente, alle gültig")
    return 0


def _report(repo: Path, name: str | None, json_pfad: Path | None, markdown_pfad: Path | None) -> int:
    """Report exits 0 even when documents are invalid; only operating failures exit 2."""
    aufgeloest = repo.expanduser().resolve()
    dokumente = lade_dokumente(aufgeloest)
    report = erstelle_report(
        name if name is not None else aufgeloest.name,
        kopf_commit(aufgeloest),
        dokumente,
    )
    markdown = als_markdown(report)
    if json_pfad is not None:
        _schreibe(json_pfad, report.model_dump_json())
    if markdown_pfad is not None:
        _schreibe(markdown_pfad, markdown)
    if json_pfad is None and markdown_pfad is None:
        sys.stdout.write(markdown)
    return 0


def _schreibe(pfad: Path, inhalt: str) -> None:
    try:
        pfad.write_text(inhalt, encoding="utf-8")
    except OSError as fehler:
        meldung = f"{pfad}: nicht schreibbar: {fehler.strerror}"
        raise StandError(meldung) from fehler
