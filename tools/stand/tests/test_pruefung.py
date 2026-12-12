import pytest

from stand.dokumente import lies_dokument
from stand.modelle import Art, Dokument
from stand.pruefung import befunde, pruefe

SPEC_PFAD = "docs/superpowers/specs/garten.md"
PLAN_PFAD = "docs/superpowers/plans/beet.md"


def spec(pfad: str = SPEC_PFAD, kopf: str = "status: freigegeben") -> Dokument:
    return lies_dokument(pfad, Art.SPEC, f"---\n{kopf}\n---\n")


def plan(ziel: str = SPEC_PFAD, pfad: str = PLAN_PFAD) -> Dokument:
    return lies_dokument(pfad, Art.PLAN, f"---\nstatus: fertig\nspec: {ziel}\n---\n")


def test_alles_gueltig_keine_befunde():
    assert pruefe([spec(), plan(), plan("keine", "docs/superpowers/plans/zaun.md")]) == []


def test_ungueltiger_kopf_ist_befund():
    assert pruefe([spec(kopf="status: offen")])[0].startswith(f"{SPEC_PFAD}: status: ")


@pytest.mark.parametrize(
    "ziel",
    ["docs/superpowers/specs/fehlt.md", "docs/superpowers/plans/zaun.md", PLAN_PFAD],
)
def test_spec_verweis_muss_auf_spec_zeigen(ziel):
    meldungen = pruefe([spec(), plan(ziel), plan("keine", "docs/superpowers/plans/zaun.md")])

    assert meldungen == [f"{PLAN_PFAD}: spec: zeigt nicht auf eine Spec: {ziel}"]


def test_verweis_auf_spec_mit_ungueltigem_kopf_ist_befund():
    meldungen = [b.pfad for b in befunde([spec(kopf="status: offen"), plan()])]

    assert meldungen == [SPEC_PFAD, PLAN_PFAD]


def test_meldungen_sind_einzeilig():
    pfad = "docs/superpowers/plans/a\n::error::b.md"

    (meldung,) = pruefe([plan("keine\t", pfad), spec()])

    assert "\n" not in meldung
