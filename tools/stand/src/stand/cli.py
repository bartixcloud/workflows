"""Command line: stand check."""

import argparse
import sys
from pathlib import Path

from stand.modelle import StandError
from stand.pruefung import einzeilig, pruefe
from stand.repo import lade_dokumente


def main(argv: list[str] | None = None) -> int:
    """0 ok, 1 findings, 2 operating failure."""
    argumente = _parser().parse_args(argv)
    try:
        return _check(argumente.repo)
    except StandError as fehler:
        print(f"stand: {einzeilig(str(fehler))}", file=sys.stderr)
        return 2


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="stand", description=__doc__)
    befehle = parser.add_subparsers(dest="befehl", required=True)
    check = befehle.add_parser("check", help="Köpfe und spec:-Verweise prüfen")
    check.add_argument("--repo", type=Path, required=True)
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
