"""Parse one document: its status header and its title. No I/O."""

from collections.abc import Hashable
from pathlib import PurePosixPath

import yaml
from pydantic import ValidationError

from stand.modelle import Art, Dokument, Kopf

_GRENZE = "---"
_ZAEUNE = ("```", "~~~")


class _KopfError(Exception):
    pass


class _EindeutigLoader(yaml.SafeLoader):
    """SafeLoader that refuses repeated keys instead of keeping the last one."""

    def construct_mapping(
        self, node: yaml.MappingNode, deep: bool = False
    ) -> dict[Hashable, object]:
        gesehen: set[str] = set()
        for schluessel, _ in node.value:
            if not isinstance(schluessel, yaml.ScalarNode):
                continue
            if schluessel.value in gesehen:
                raise _KopfError(f"Schlüssel doppelt: {schluessel.value}")
            gesehen.add(schluessel.value)
        return super().construct_mapping(node, deep=deep)


def lies_dokument(pfad: str, art: Art, text: str) -> Dokument:
    """Never raises: exactly one of kopf and fehler is set on the result."""
    zeilen = text.removeprefix("﻿").splitlines()
    ende = _kopf_ende(zeilen)
    rumpf = zeilen if ende is None else zeilen[ende + 1 :]
    titel = _titel(rumpf) or PurePosixPath(pfad).stem
    try:
        if ende is None:
            raise _KopfError("kein Kopf")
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
        daten = yaml.load(quelle, Loader=_EindeutigLoader)
        kopf = Kopf.model_validate(daten)
    except ValidationError as fehler:
        raise _KopfError(_meldung(fehler)) from fehler
    except (yaml.YAMLError, ValueError, RecursionError) as fehler:
        raise _KopfError("Kopf ist kein gültiges YAML") from fehler
    if art is Art.PLAN and kopf.spec is None:
        raise _KopfError("spec: fehlt (Pfad ab Repo-Wurzel oder keine)")
    if art is Art.SPEC and "spec" in kopf.model_fields_set:
        raise _KopfError("spec: ist in Specs verboten")
    return kopf


def _meldung(fehler: ValidationError) -> str:
    teile = []
    for eintrag in fehler.errors():
        ort = ".".join(str(teil) for teil in eintrag["loc"]) or "Kopf"
        teile.append(f"{ort}: {eintrag['msg']}")
    return " ".join("; ".join(teile).split())
