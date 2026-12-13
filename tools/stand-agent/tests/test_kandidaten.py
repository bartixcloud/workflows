from stand_agent.kandidaten import branch_name, kandidaten
from stand_agent.modelle import Kandidat, PlanEintrag, Report, SpecEintrag, Status, Ungueltig

GARTEN = "docs/superpowers/specs/2026-01-01-garten.md"
BEET = "docs/superpowers/plans/2026-01-02-beet.md"
HECKE = "docs/superpowers/plans/2026-01-03-hecke.md"
ZAUN = "docs/superpowers/plans/2026-01-04-zaun.md"


def plan(pfad: str, status: Status) -> PlanEintrag:
    return PlanEintrag(pfad=pfad, status=status, titel=pfad.rsplit("/", 1)[-1])


def report_mit(status: Status, *plaene: PlanEintrag, ungueltig: list[Ungueltig] | None = None) -> Report:
    return Report(
        repo="beispiel",
        commit="0" * 40,
        specs=[SpecEintrag(pfad=GARTEN, status=status, titel="Garten", plaene=list(plaene))],
        ohne_spec=[],
        ungueltig=ungueltig or [],
    )


def test_freigegebene_spec_ohne_plan_ist_planen():
    ergebnis = kandidaten(report_mit(Status.FREIGEGEBEN), frozenset())

    assert ergebnis == [Kandidat(art="planen", pfad=GARTEN, titel="Garten")]


def test_freigegebener_plan_ist_bauen(beispiel_report):
    ergebnis = kandidaten(beispiel_report, frozenset())

    # Garten has a finished plan and an approved one; Zaun belongs to no spec and is finished.
    assert ergebnis == [Kandidat(art="bauen", pfad=HECKE, titel="Hecke")]


def test_freigegebener_plan_ohne_spec_ist_bauen(beispiel_report):
    bericht = beispiel_report.model_copy(update={"ohne_spec": [plan(ZAUN, Status.FREIGEGEBEN)]})

    ergebnis = kandidaten(bericht, frozenset())

    assert [(k.art, k.pfad) for k in ergebnis] == [("bauen", HECKE), ("bauen", ZAUN)]


def test_spec_mit_nur_entwurf_plan_ist_kein_bauen():
    ergebnis = kandidaten(report_mit(Status.FREIGEGEBEN, plan(BEET, Status.ENTWURF)), frozenset())

    # The draft plan is a plan: neither built nor planned again, the design dialog decides.
    assert ergebnis == []


def test_spec_mit_allen_plaenen_fertig_ist_kein_kandidat():
    ergebnis = kandidaten(
        report_mit(Status.FREIGEGEBEN, plan(BEET, Status.FERTIG), plan(HECKE, Status.FERTIG)), frozenset()
    )

    assert ergebnis == []


def test_verworfene_und_referenz_plaene_zaehlen_nicht_als_plan():
    nur_verworfen = report_mit(Status.FREIGEGEBEN, plan(BEET, Status.VERWORFEN), plan(HECKE, Status.REFERENZ))
    mit_entwurf = report_mit(Status.FREIGEGEBEN, plan(BEET, Status.VERWORFEN), plan(HECKE, Status.ENTWURF))

    assert [(k.art, k.pfad) for k in kandidaten(nur_verworfen, frozenset())] == [("planen", GARTEN)]
    assert kandidaten(mit_entwurf, frozenset()) == []


def test_nicht_freigegebene_spec_wird_nie_geplant():
    for status in (Status.ENTWURF, Status.FERTIG, Status.VERWORFEN, Status.REFERENZ):
        assert kandidaten(report_mit(status), frozenset()) == []


def test_belegtes_item_wird_uebersprungen(beispiel_report):
    belegt_bauen = frozenset({"stand/bau-2026-01-03-hecke"})
    belegt_planen = frozenset({"stand/plan-2026-01-01-garten"})

    assert kandidaten(beispiel_report, belegt_bauen) == []
    assert kandidaten(report_mit(Status.FREIGEGEBEN), belegt_planen) == []
    # Only the branch of that very item counts: a plan branch does not block the build of a plan.
    assert [k.pfad for k in kandidaten(beispiel_report, belegt_planen)] == [HECKE]


def test_branch_name_folgt_der_namensregel():
    assert branch_name(Kandidat(art="planen", pfad=GARTEN, titel="Garten")) == "stand/plan-2026-01-01-garten"
    assert branch_name(Kandidat(art="bauen", pfad=HECKE, titel="Hecke")) == "stand/bau-2026-01-03-hecke"


def test_ungueltige_dokumente_sind_nie_kandidat():
    # Next to an approved spec with an approved plan, the invalid documents stay out of the choice.
    ungueltig = [
        Ungueltig(pfad="docs/superpowers/specs/kaputt.md", fehler="kein Kopf"),
        Ungueltig(pfad="docs/superpowers/plans/kaputt.md", fehler="spec: fehlt"),
    ]
    bericht = report_mit(Status.FREIGEGEBEN, plan(HECKE, Status.FREIGEGEBEN), ungueltig=ungueltig)

    ergebnis = kandidaten(bericht, frozenset())

    assert [k.pfad for k in ergebnis] == [HECKE]
    assert not {k.pfad for k in ergebnis} & {befund.pfad for befund in ungueltig}
    # Only invalid documents: nothing to do.
    nur_ungueltig = bericht.model_copy(update={"specs": []})
    assert kandidaten(nur_ungueltig, frozenset()) == []


def test_ungueltiges_dokument_ist_auch_dann_kein_kandidat_wenn_der_report_es_doppelt_fuehrt():
    # A report lists every document once; if one ever appears as valid and as finding, the finding wins.
    bericht = report_mit(
        Status.FREIGEGEBEN,
        plan(HECKE, Status.FREIGEGEBEN),
        ungueltig=[Ungueltig(pfad=HECKE, fehler="kein Kopf"), Ungueltig(pfad=GARTEN, fehler="kein Kopf")],
    )

    assert kandidaten(bericht, frozenset()) == []


def test_ergebnis_ist_deterministisch_in_reihenfolge_des_reports():
    bericht = report_mit(Status.FREIGEGEBEN, plan(HECKE, Status.FREIGEGEBEN), plan(BEET, Status.FREIGEGEBEN))

    assert kandidaten(bericht, frozenset()) == kandidaten(bericht, frozenset())
    assert [k.pfad for k in kandidaten(bericht, frozenset())] == [HECKE, BEET]
