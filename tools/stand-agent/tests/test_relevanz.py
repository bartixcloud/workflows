import json

import httpx2
import pytest

from stand_agent.kandidaten import kandidaten
from stand_agent.modelle import AgentError, Eingabe, Kandidat, Report
from stand_agent.relevanz import Relevanz, frage_relevanz, gegenstand


def eingabe_mit(report: Report, **felder: str | None) -> Eingabe:
    return Eingabe(
        report=report, vorhaben=felder.get("vorhaben"), dm_url=felder.get("dm_url"), dm_modell=felder.get("dm_modell")
    )


async def test_ohne_vorhaben_oder_dm_url_wird_nichts_gefragt(beispiel_report: Report):
    zur_wahl = kandidaten(beispiel_report, frozenset())

    def nie(_: httpx2.Request) -> httpx2.Response:
        raise AssertionError

    transport = httpx2.MockTransport(nie)
    assert await frage_relevanz(eingabe_mit(beispiel_report, dm_url="http://dm.invalid"), zur_wahl, transport) is None
    assert await frage_relevanz(eingabe_mit(beispiel_report, vorhaben="Garten"), zur_wahl, transport) is None
    assert (
        await frage_relevanz(eingabe_mit(beispiel_report, vorhaben="Garten", dm_url="http://dm"), [], transport) is None
    )


async def test_eine_anfrage_mit_einem_noul_je_kandidat(beispiel_report: Report):
    zur_wahl = kandidaten(beispiel_report, frozenset())
    gesehen: list[httpx2.Request] = []

    def antwort(anfrage: httpx2.Request) -> httpx2.Response:
        gesehen.append(anfrage)
        return httpx2.Response(200, json={"model": "m", "answers": {"k0": {"type": "noul", "noul": 0.82}}})

    eingabe = eingabe_mit(
        beispiel_report, vorhaben="Hecke schneiden", dm_url="http://dm.invalid/", dm_modell="system-one"
    )
    ergebnis = await frage_relevanz(eingabe, zur_wahl, httpx2.MockTransport(antwort))

    assert ergebnis == [Relevanz(kandidat=zur_wahl[0], wahrscheinlichkeit=0.82)]
    assert ergebnis[0].relevant
    assert len(gesehen) == 1
    assert str(gesehen[0].url) == "http://dm.invalid/v1/systemone"
    koerper = json.loads(gesehen[0].content)
    assert koerper["model"] == "system-one"
    assert koerper["state"]["vorhaben"] == "Hecke schneiden"
    # The plan Hecke inherits the answer of its spec Garten.
    assert koerper["state"]["eintraege"] == {"k0": {"titel": "Garten"}}
    assert koerper["questions"]["k0"]["type"] == "noul"


async def test_grauzone_zaehlt_als_relevant(beispiel_report: Report):
    kandidat = Kandidat(art="planen", pfad="p", titel="t")

    assert Relevanz(kandidat=kandidat, wahrscheinlichkeit=0.3).relevant
    assert not Relevanz(kandidat=kandidat, wahrscheinlichkeit=0.29).relevant


@pytest.mark.parametrize(
    "antwort",
    [
        httpx2.Response(500, text="kaputt"),
        httpx2.Response(200, text="kein json"),
        httpx2.Response(200, json={"answers": {}}),
        httpx2.Response(200, json={"answers": {"k0": {"type": "noul", "noul": 1.5}}}),
    ],
)
async def test_fehler_des_dm_ist_ein_fehler_und_kein_nein(beispiel_report: Report, antwort: httpx2.Response):
    zur_wahl = kandidaten(beispiel_report, frozenset())
    eingabe = eingabe_mit(beispiel_report, vorhaben="Garten", dm_url="http://dm.invalid")

    with pytest.raises(AgentError, match="Decision Model"):
        await frage_relevanz(eingabe, zur_wahl, httpx2.MockTransport(lambda _: antwort))


async def test_nicht_erreichbares_dm_ist_ein_fehler(beispiel_report: Report):
    def nicht_erreichbar(anfrage: httpx2.Request) -> httpx2.Response:
        meldung = "weg"
        raise httpx2.ConnectError(meldung, request=anfrage)

    eingabe = eingabe_mit(beispiel_report, vorhaben="Garten", dm_url="http://dm.invalid")

    with pytest.raises(AgentError, match="Decision Model"):
        await frage_relevanz(eingabe, kandidaten(beispiel_report, frozenset()), httpx2.MockTransport(nicht_erreichbar))


def test_gegenstand_ist_titel_der_spec_oder_der_eigene(beispiel_report: Report):
    hecke = Kandidat(art="bauen", pfad="docs/superpowers/plans/2026-01-03-hecke.md", titel="Hecke")
    zaun = Kandidat(art="bauen", pfad="docs/superpowers/plans/2026-01-04-zaun.md", titel="Zaun")

    assert gegenstand(beispiel_report, hecke) == "Garten"
    assert gegenstand(beispiel_report, zaun) == "Zaun"
