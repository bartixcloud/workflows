from pathlib import Path

import pytest
from pydantic_ai import ModelResponse, ToolCallPart
from pydantic_ai.exceptions import UnexpectedModelBehavior
from pydantic_ai.messages import ModelMessage, ModelRequest
from pydantic_ai.models.function import AgentInfo, FunctionModel
from pydantic_ai.models.test import TestModel

import stand_agent.agent as modul
from stand_agent.agent import agent, eingabe_von
from stand_agent.kandidaten import kandidaten
from stand_agent.modelle import AgentError, Eingabe, Ergebnis, Kandidat, Report, Status, Ungueltig
from stand_agent.relevanz import Relevanz

HECKE = "docs/superpowers/plans/2026-01-03-hecke.md"
GARTEN = "docs/superpowers/specs/2026-01-01-garten.md"
KEINE = {"aktion": "keine", "item": None, "plan_pfad": None, "begruendung": "nichts zu tun"}


def eingabe_aus(
    report: Report,
    repo: Path,
    belegt: frozenset[str] = frozenset(),
    vorhaben: str | None = None,
    standards: Path | None = None,
) -> Eingabe:
    return Eingabe(report=report, repo=repo, belegt=belegt, vorhaben=vorhaben, standards=standards)


def ohne_plan(report: Report) -> Report:
    """The garden spec approved and without any plan: the candidate is to plan it."""
    spec = report.specs[0].model_copy(update={"plaene": []})
    return report.model_copy(update={"specs": [spec], "ohne_spec": []})


def anweisungen(ergebnis_nachrichten: list[ModelMessage]) -> str:
    erste = ergebnis_nachrichten[0]
    assert isinstance(erste, ModelRequest)
    return erste.instructions or ""


def test_ohne_kandidaten_ist_ergebnis_keine(beispiel_report: Report, tmp_path: Path):
    eingabe = eingabe_aus(beispiel_report, tmp_path, belegt=frozenset({"stand/bau-2026-01-03-hecke"}))
    assert kandidaten(eingabe.report, eingabe.belegt) == []

    with agent.override(model=TestModel(call_tools=[], custom_output_args=KEINE)):
        ergebnis = agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)

    assert ergebnis.output == Ergebnis(aktion="keine", begruendung="nichts zu tun")


def test_ohne_kandidaten_wird_eine_wahl_abgelehnt(beispiel_report: Report, tmp_path: Path):
    eingabe = eingabe_aus(beispiel_report, tmp_path, belegt=frozenset({"stand/bau-2026-01-03-hecke"}))
    wahl = {"aktion": "bauen", "item": HECKE, "plan_pfad": HECKE, "begruendung": "egal"}

    with agent.override(model=TestModel(call_tools=[], custom_output_args=wahl)):
        with pytest.raises(UnexpectedModelBehavior):
            agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)


def test_wahl_ausserhalb_der_kandidaten_wird_abgelehnt(beispiel_report: Report, tmp_path: Path):
    eingabe = eingabe_aus(beispiel_report, tmp_path)
    fremd = "docs/superpowers/plans/2026-01-02-beet.md"  # finished: not a candidate
    wahl = {"aktion": "bauen", "item": fremd, "plan_pfad": fremd, "begruendung": "egal"}

    with agent.override(model=TestModel(call_tools=[], custom_output_args=wahl)):
        with pytest.raises(UnexpectedModelBehavior):
            agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)


def test_report_mit_ungueltigen_dokumenten_endet_nicht_mit_fehler(beispiel_report: Report, tmp_path: Path):
    ungueltig = [Ungueltig(pfad="docs/superpowers/specs/kaputt.md", fehler="kein Kopf")]
    bericht = beispiel_report.model_copy(update={"ungueltig": ungueltig})
    eingabe = eingabe_aus(bericht, tmp_path)
    wahl = {"aktion": "bauen", "item": HECKE, "plan_pfad": HECKE, "begruendung": "freigegeben und offen"}

    with agent.override(model=TestModel(call_tools=[], custom_output_args=wahl)):
        ergebnis = agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)

    assert ergebnis.output.item == HECKE
    # The invalid one is no candidate: choosing it is refused.
    kaputt = "docs/superpowers/specs/kaputt.md"
    falsch = {"aktion": "planen", "item": kaputt, "plan_pfad": "docs/superpowers/plans/x.md", "begruendung": "x"}
    with agent.override(model=TestModel(call_tools=[], custom_output_args=falsch)):
        with pytest.raises(UnexpectedModelBehavior):
            agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)


def test_bauen_waehlt_einen_kandidaten(beispiel_report: Report, tmp_path: Path):
    eingabe = eingabe_aus(beispiel_report, tmp_path)
    wahl = {"aktion": "bauen", "item": HECKE, "plan_pfad": HECKE, "begruendung": "freigegeben und offen"}

    with agent.override(model=TestModel(call_tools=[], custom_output_args=wahl)):
        ergebnis = agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)

    assert ergebnis.output.aktion == "bauen"
    assert ergebnis.output.plan_pfad == HECKE


def test_keine_obwohl_kandidaten_ist_zulaessig(beispiel_report: Report, tmp_path: Path):
    # With a Vorhaben the model may find that no candidate is relevant.
    eingabe = eingabe_aus(beispiel_report, tmp_path, vorhaben="Gartenhaus")

    with agent.override(model=TestModel(call_tools=[], custom_output_args=KEINE)):
        ergebnis = agent.run_sync("Wähle den nächsten Schritt.", deps=eingabe)

    assert ergebnis.output.aktion == "keine"


def test_mit_vorhaben_wird_relevanz_beruecksichtigt(beispiel_report: Report, tmp_path: Path):
    mit = eingabe_aus(beispiel_report, tmp_path, vorhaben="Stundenplan weiterentwickeln")
    ohne = eingabe_aus(beispiel_report, tmp_path)

    with agent.override(model=TestModel(call_tools=[], custom_output_args=KEINE)):
        text_mit = anweisungen(agent.run_sync("Wähle.", deps=mit).all_messages())
        text_ohne = anweisungen(agent.run_sync("Wähle.", deps=ohne).all_messages())

    assert "Stundenplan weiterentwickeln" in text_mit
    assert "Relevanz" in text_mit
    assert "Stundenplan" not in text_ohne
    assert "Vorhaben" not in text_ohne


def test_dm_wird_nur_mit_dm_url_gefragt(beispiel_report: Report, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    gefragt: list[str] = []

    async def fake(eingabe: Eingabe, kandidaten_: list[Kandidat]) -> list[Relevanz] | None:
        gefragt.append(eingabe.vorhaben or "")
        if eingabe.dm_url is None:
            return None
        return [Relevanz(kandidat=k, wahrscheinlichkeit=0.12) for k in kandidaten_]

    monkeypatch.setattr(modul, "frage_relevanz", fake)
    ohne_dm = eingabe_aus(beispiel_report, tmp_path, vorhaben="Gartenhaus")
    mit_dm = ohne_dm.model_copy(update={"dm_url": "http://dm.invalid"})

    with agent.override(model=TestModel(call_tools=[], custom_output_args=KEINE)):
        text_ohne = anweisungen(agent.run_sync("Wähle.", deps=ohne_dm).all_messages())
        text_mit = anweisungen(agent.run_sync("Wähle.", deps=mit_dm).all_messages())

    assert "Decision Model" not in text_ohne
    assert "beurteile die Relevanz selbst" in text_ohne
    assert "Decision Model" in text_mit
    assert "0.12" in text_mit
    assert "Hecke" in text_mit


def test_agent_hat_kein_shell_werkzeug(beispiel_report: Report, tmp_path: Path):
    modell = TestModel(call_tools=[], custom_output_args=KEINE)
    eingabe = eingabe_aus(beispiel_report, tmp_path)

    with agent.override(model=modell):
        agent.run_sync("Wähle.", deps=eingabe)

    assert modell.last_model_request_parameters is not None
    namen = {werkzeug.name for werkzeug in modell.last_model_request_parameters.function_tools}
    assert namen == {"lies_dokument", "schreibe_plan"}
    assert modell.last_model_request_parameters.native_tools == []


def test_planen_schreibt_plan_und_wird_geprueft(beispiel_report: Report, tmp_path: Path):
    (tmp_path / "standards").mkdir()
    eingabe = eingabe_aus(ohne_plan(beispiel_report), tmp_path, standards=tmp_path / "standards")
    plan = "docs/superpowers/plans/2026-01-05-garten.md"

    def modell(nachrichten: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if len(nachrichten) == 1:
            args = {"dateiname": "2026-01-05-garten.md", "inhalt": "# Garten\n"}
            return ModelResponse(parts=[ToolCallPart("schreibe_plan", args)])
        ergebnis = {"aktion": "planen", "item": GARTEN, "plan_pfad": plan, "begruendung": "freigegeben, ohne Plan"}
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, ergebnis)])

    with agent.override(model=FunctionModel(modell)):
        ergebnis = agent.run_sync("Wähle.", deps=eingabe)

    assert ergebnis.output.plan_pfad == plan
    text = (tmp_path / plan).read_text(encoding="utf-8")
    assert text == f"---\nstatus: freigegeben\nspec: {GARTEN}\n---\n# Garten\n"


def test_planen_ohne_geschriebenen_plan_wird_abgelehnt(beispiel_report: Report, tmp_path: Path):
    (tmp_path / "standards").mkdir()
    eingabe = eingabe_aus(ohne_plan(beispiel_report), tmp_path, standards=tmp_path / "standards")
    wahl = {"aktion": "planen", "item": GARTEN, "plan_pfad": "docs/superpowers/plans/x.md", "begruendung": "egal"}

    with agent.override(model=TestModel(call_tools=[], custom_output_args=wahl)):
        with pytest.raises(UnexpectedModelBehavior):
            agent.run_sync("Wähle.", deps=eingabe)


def test_planen_ohne_standards_bricht_ab(beispiel_report: Report, tmp_path: Path):
    eingabe = eingabe_aus(ohne_plan(beispiel_report), tmp_path)

    with agent.override(model=TestModel(call_tools=[], custom_output_args=KEINE)):
        with pytest.raises(AgentError, match="Standards"):
            agent.run_sync("Wähle.", deps=eingabe)


def test_ein_verweigertes_werkzeug_geht_als_rueckmeldung_ans_modell(beispiel_report: Report, tmp_path: Path):
    eingabe = eingabe_aus(beispiel_report, tmp_path)

    def modell(nachrichten: list[ModelMessage], info: AgentInfo) -> ModelResponse:
        if len(nachrichten) == 1:
            return ModelResponse(parts=[ToolCallPart("lies_dokument", {"pfad": "/etc/passwd"})])
        return ModelResponse(parts=[ToolCallPart(info.output_tools[0].name, KEINE)])

    with agent.override(model=FunctionModel(modell)):
        ergebnis = agent.run_sync("Wähle.", deps=eingabe)

    assert ergebnis.output.aktion == "keine"
    rueckmeldung = str(ergebnis.all_messages()[2])
    assert "nicht erlaubt" in rueckmeldung


def test_ohne_deps_liest_eingabe_aus_umgebung(beispiel_report: Report, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    # Pax starts a custom agent without dependencies.
    datei = tmp_path / "report.json"
    datei.write_text(beispiel_report.model_dump_json(), encoding="utf-8")
    monkeypatch.setenv("STAND_REPORT", str(datei))
    monkeypatch.setenv("STAND_BELEGT", "stand/bau-2026-01-03-hecke\n\n")
    monkeypatch.setenv("STAND_VORHABEN", " Gartenhaus ")
    monkeypatch.setenv("STAND_REPO", str(tmp_path))
    monkeypatch.setenv("DM_URL", "http://dm.invalid")
    monkeypatch.delenv("STAND_STANDARDS", raising=False)
    modul._umgebung_eingabe.cache_clear()

    eingabe = eingabe_von(None)

    assert eingabe.belegt == frozenset({"stand/bau-2026-01-03-hecke"})
    assert eingabe.vorhaben == "Gartenhaus"
    assert eingabe.repo == tmp_path
    assert eingabe.dm_url == "http://dm.invalid"
    assert eingabe.report.specs[0].status is Status.FREIGEGEBEN
    assert eingabe_von(None) is eingabe


def test_ohne_deps_und_ohne_report_bricht_ab(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.delenv("STAND_REPORT", raising=False)
    modul._umgebung_eingabe.cache_clear()

    with pytest.raises(AgentError, match="STAND_REPORT"):
        eingabe_von(None)
