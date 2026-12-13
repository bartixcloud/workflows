"""Ask the decision model whether a Vorhaben touches a spec (one Noul per candidate, one request)."""

import httpx2
from pydantic import BaseModel, ConfigDict, Field

from stand_agent.modelle import AgentError, Eingabe, Kandidat, Report

# Grey area counts as relevant: only a clear no (below the lower threshold) excludes a candidate.
SCHWELLE = 0.3
_TIMEOUT_SEKUNDEN = 30.0


class Relevanz(BaseModel):
    """The decision model's answer for one candidate."""

    model_config = ConfigDict(frozen=True)

    kandidat: Kandidat
    wahrscheinlichkeit: float = Field(ge=0, le=1)

    @property
    def relevant(self) -> bool:
        """Grey area counts as relevant."""
        return self.wahrscheinlichkeit >= SCHWELLE


class _Noul(BaseModel):
    model_config = ConfigDict(extra="ignore")

    noul: float = Field(ge=0, le=1)


class _Antwort(BaseModel):
    model_config = ConfigDict(extra="ignore")

    answers: dict[str, _Noul]


def gegenstand(report: Report, kandidat: Kandidat) -> str:
    """Plans inherit the answer of their spec: ask about the spec's title; plans without a spec ask for their own."""
    for spec in report.specs:
        if any(plan.pfad == kandidat.pfad for plan in spec.plaene):
            return spec.titel
    return kandidat.titel


async def frage_relevanz(
    eingabe: Eingabe,
    kandidaten: list[Kandidat],
    transport: httpx2.AsyncBaseTransport | None = None,
) -> list[Relevanz] | None:
    """Ask the decision model; None when there is nothing to ask (no Vorhaben, no DM_URL, no candidates).

    An unreachable or malformed answer is an error, never a quiet "no".
    """
    if eingabe.vorhaben is None or eingabe.dm_url is None or not kandidaten:
        return None
    schluessel = {f"k{nummer}": kandidat for nummer, kandidat in enumerate(kandidaten)}
    anfrage: dict[str, object] = {
        "state": {
            "vorhaben": eingabe.vorhaben,
            "eintraege": {name: {"titel": gegenstand(eingabe.report, k)} for name, k in schluessel.items()},
        },
        "questions": {
            name: {"type": "noul", "instructions": f"Berührt `eintraege.{name}` das `vorhaben`?"} for name in schluessel
        },
    }
    if eingabe.dm_modell is not None:
        anfrage["model"] = eingabe.dm_modell
    url = eingabe.dm_url.rstrip("/") + "/v1/systemone"
    try:
        async with httpx2.AsyncClient(transport=transport, timeout=_TIMEOUT_SEKUNDEN) as client:
            antwort = await client.post(url, json=anfrage)
            antwort.raise_for_status()
        ergebnis = _Antwort.model_validate_json(antwort.content)
        return [Relevanz(kandidat=k, wahrscheinlichkeit=ergebnis.answers[name].noul) for name, k in schluessel.items()]
    except (httpx2.HTTPError, ValueError, KeyError) as fehler:
        meldung = f"Decision Model nicht nutzbar: {type(fehler).__name__}"
        raise AgentError(meldung) from fehler
