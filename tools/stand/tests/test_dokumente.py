import pytest

from stand.dokumente import lies_dokument
from stand.modelle import Art, Status

PFAD = "docs/superpowers/specs/2026-01-01-garten.md"


def spec(text: str):
    return lies_dokument(PFAD, Art.SPEC, text)


def plan(text: str):
    return lies_dokument("docs/superpowers/plans/2026-01-02-beet.md", Art.PLAN, text)


def test_gueltige_spec_mit_titel():
    dokument = spec("---\nstatus: freigegeben\n---\n# Titel\n")

    assert dokument.fehler is None
    assert dokument.kopf is not None
    assert dokument.kopf.status is Status.FREIGEGEBEN
    assert dokument.titel == "Titel"
    assert dokument.pfad == PFAD
    assert dokument.art is Art.SPEC


def test_titel_faellt_auf_dateinamen():
    assert spec("---\nstatus: fertig\n---\nText\n## Unterpunkt\n").titel == "2026-01-01-garten"


def test_titel_ignoriert_code_bloecke():
    text = "---\nstatus: fertig\n---\n```bash\n# kein Titel\n```\n\n# Echter Titel\n"

    assert spec(text).titel == "Echter Titel"


def test_plan_braucht_spec():
    ohne = plan("---\nstatus: entwurf\n---\n")
    keine = plan("---\nstatus: entwurf\nspec: keine\n---\n")

    assert ohne.kopf is None
    assert ohne.fehler is not None and "spec" in ohne.fehler
    assert keine.kopf is not None
    assert keine.kopf.spec == "keine"


@pytest.mark.parametrize("zeile", ["spec: keine", "spec:"])
def test_spec_darf_kein_spec_haben(zeile):
    dokument = spec(f"---\nstatus: fertig\n{zeile}\n---\n")

    assert dokument.kopf is None
    assert dokument.fehler is not None and "spec" in dokument.fehler


@pytest.mark.parametrize(
    "zeile",
    ["stauts: entwurf", "status: Freigegeben", "status: offen", "status:", "wartet: x"],
)
def test_ungueltiger_kopf(zeile):
    dokument = spec(f"---\n{zeile}\n---\n# Titel\n")

    assert dokument.kopf is None
    assert dokument.fehler
    assert "\n" not in dokument.fehler


def test_doppelter_schluessel_ist_ungueltig():
    dokument = spec("---\nstatus: entwurf\nstatus: freigegeben\n---\n")

    assert dokument.kopf is None
    assert dokument.fehler is not None and "status" in dokument.fehler


@pytest.mark.parametrize(
    "text",
    ["# Titel", "\n---\nstatus: fertig\n---", "---\nstatus: fertig\n", ""],
)
def test_kein_oder_offener_frontmatter(text):
    dokument = spec(text)

    assert dokument.kopf is None
    assert dokument.fehler == "kein Kopf"


@pytest.mark.parametrize(
    "kopf",
    ["status: [", "- status", "nur text", "", "status: 2026-13-45", "? [a]\n: b"],
)
def test_kaputtes_yaml(kopf):
    dokument = spec(f"---\n{kopf}\n---\n")

    assert dokument.kopf is None
    assert dokument.fehler
    assert "\n" not in dokument.fehler


def test_bom_und_crlf():
    dokument = spec("﻿---\r\nstatus: fertig\r\n---\r\n# Titel\r\n")

    assert dokument.kopf is not None
    assert dokument.kopf.status is Status.FERTIG
    assert dokument.titel == "Titel"
