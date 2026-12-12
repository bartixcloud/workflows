"""Parse one document: its status header and its title. No I/O."""

from pathlib import PurePosixPath
from typing import TYPE_CHECKING

import yaml
from pydantic import ValidationError

from stand.modelle import Art, Dokument, Kopf

if TYPE_CHECKING:
    from collections.abc import Hashable

_GRENZE = "---"
_ZAEUNE = ("```", "~~~")

_KEIN_KOPF = "kein Kopf"
_KEIN_YAML = "Kopf ist kein gültiges YAML"
_SPEC_FEHLT = "spec: fehlt (Pfad ab Repo-Wurzel oder keine)"
_SPEC_VERBOTEN = "spec: ist in Specs verboten"


class _KopfError(Exception):
    """The header of one document is missing or invalid."""


class _EindeutigLoader(yaml.SafeLoader):
    """SafeLoader that refuses repeated keys instead of keeping the last one."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Hashable, object]:
        gesehen: set[str] = set()
        for schluessel, _ in node.value:
            if not isinstance(schluessel, yaml.ScalarNode):
                continue
            if schluessel.value in gesehen:
                meldung = f"Schlüssel doppelt: {schluessel.value}"
                raise _KopfError(meldung)
            gesehen.add(schluessel.value)
        return super().construct_mapping(node, deep=deep)


def lies_dokument(pfad: str, art: Art, text: str) -> Dokument:
    """Never raises: exactly one of kopf and fehler is set on the result."""
    zeilen = text.removeprefix("﻿").splitlines()
    ende = _kopf_ende(zeilen)
    rumpf = zeilen if ende is None else zeilen[ende + 1 :]
    titel = _titel(rumpf) or PurePosixPath(pfad).stem
    if ende is None:
        return Dokument(pfad=pfad, art=art, titel=titel, fehler=_KEIN_KOPF)
    try:
        kopf = _lies_kopf("\n".join(zeilen[1:ende]), art)
    except _KopfError as fehler:
        return Dokument(pfad=pfad, art=art, titel=titel, fehler=str(fehler))
    return Dokument(pfad=pfad, art=art, titel=titel, kopf=kopf)


def _kopf_ende(zeilen: list[str]) -> int | None:
    if not zeilen or zeilen[0].rstrip() != _GRENZE:
        return None
    return next((i for i in range(1, len(zeilen)) if zeilen[i].rstrip() == _GRENZE), None)


def _titel(zeilen: list[str]) -> str | None:
    zaun: str | None = None
    for zeile in zeilen:
        anfang = zeile.lstrip()[:3]
        if zaun is None and anfang in _ZAEUNE:
            zaun = anfang
        elif anfang == zaun:
            zaun = None
        elif zaun is None and zeile.startswith("# "):
            return zeile[2:].strip() or None
    return None


def _lies_kopf(quelle: str, art: Art) -> Kopf:
    try:
        # unsafe-yaml-load: _EindeutigLoader is a SafeLoader subclass, so no arbitrary objects are built.
        daten = yaml.load(quelle, Loader=_EindeutigLoader)  # ruff: ignore[unsafe-yaml-load]
        kopf = Kopf.model_validate(daten)
    except ValidationError as fehler:
        raise _KopfError(_meldung(fehler)) from fehler
    except (yaml.YAMLError, ValueError, RecursionError) as fehler:
        raise _KopfError(_KEIN_YAML) from fehler
    if art is Art.PLAN and kopf.spec is None:
        raise _KopfError(_SPEC_FEHLT)
    if art is Art.SPEC and "spec" in kopf.model_fields_set:
        raise _KopfError(_SPEC_VERBOTEN)
    return kopf


def _meldung(fehler: ValidationError) -> str:
    teile = []
    for eintrag in fehler.errors():
        ort = ".".join(str(teil) for teil in eintrag["loc"]) or "Kopf"
        teile.append(f"{ort}: {eintrag['msg']}")
    return " ".join("; ".join(teile).split())
