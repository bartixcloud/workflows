import pytest
from pydantic import ValidationError

from stand_agent.modelle import AgentError, Eingabe, Ergebnis, Report, Status


def test_report_modell_passt_zu_stand_report(beispiel_report: Report):
    # conftest runs the real `stand report --json`; extra="forbid" fails on every field this mirror lacks.
    assert [spec.status for spec in beispiel_report.specs] == [Status.FREIGEGEBEN]
    assert [(plan.pfad.rsplit("/", 1)[-1], plan.status) for plan in beispiel_report.specs[0].plaene] == [
        ("2026-01-02-beet.md", Status.FERTIG),
        ("2026-01-03-hecke.md", Status.FREIGEGEBEN),
    ]
    assert [plan.titel for plan in beispiel_report.ohne_spec] == ["Zaun"]
    assert beispiel_report.ungueltig == []


def test_report_mit_unbekanntem_feld_wird_abgelehnt(beispiel_report: Report):
    daten = beispiel_report.model_dump(mode="json") | {"neu": 1}

    with pytest.raises(ValidationError, match="neu"):
        Report.model_validate(daten)


def test_ergebnis_kennt_nur_drei_aktionen():
    with pytest.raises(ValidationError, match="aktion"):
        Ergebnis.model_validate({"aktion": "loeschen", "begruendung": "x"})


def test_eingabe_ohne_report_datei_bricht_ab():
    with pytest.raises(AgentError, match="STAND_REPORT"):
        Eingabe.aus_umgebung({"STAND_REPO": "."})
