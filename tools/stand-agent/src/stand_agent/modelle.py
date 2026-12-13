"""Typed models: the `stand report --json` contract (mirrored) and the agent's input and output."""

from collections.abc import Mapping
from enum import StrEnum
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class AgentError(Exception):
    """The agent cannot run: its input is missing or unusable."""


# --- Mirror of tools/stand (src/stand/modelle.py, report.py) ---------------------------------------------------
# `stand` needs Python 3.14 and this tool runs on the runners' 3.13, so it cannot be imported. The mirror
# keeps `extra="forbid"`: a field added to the report fails loudly in test_report_modell_passt_zu_stand_report.


class Status(StrEnum):
    """Lifecycle state of a document."""

    ENTWURF = "entwurf"
    FREIGEGEBEN = "freigegeben"
    FERTIG = "fertig"
    VERWORFEN = "verworfen"
    REFERENZ = "referenz"


class Ungueltig(BaseModel):
    """One finding: an invalid document and why."""

    model_config = ConfigDict(extra="forbid")

    pfad: str
    fehler: str


class PlanEintrag(BaseModel):
    """One valid plan in the report."""

    model_config = ConfigDict(extra="forbid")

    pfad: str
    status: Status
    titel: str


class SpecEintrag(BaseModel):
    """One valid spec with the valid plans that point at it."""

    model_config = ConfigDict(extra="forbid")

    pfad: str
    status: Status
    titel: str
    plaene: list[PlanEintrag]


class Report(BaseModel):
    """Every document exactly once: a finding or a place under a spec or ohne_spec."""

    model_config = ConfigDict(extra="forbid")

    repo: str
    commit: str
    specs: list[SpecEintrag]
    ohne_spec: list[PlanEintrag]
    ungueltig: list[Ungueltig]


# --- Agent ----------------------------------------------------------------------------------------------------


class Kandidat(BaseModel):
    """One thing the action could do next."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    art: Literal["planen", "bauen"]
    pfad: str
    titel: str


class Eingabe(BaseModel):
    """Everything one run needs. Pax starts the agent without dependencies, so `aus_umgebung` is the way in."""

    model_config = ConfigDict(extra="forbid")

    report: Report
    belegt: frozenset[str] = frozenset()
    vorhaben: str | None = None
    repo: Path = Path()
    standards: Path | None = None
    standards_sha: str | None = None
    # Decision model (System One) for the relevance of a Vorhaben; unset: the language model judges itself.
    dm_url: str | None = None
    dm_modell: str | None = None
    # Paths of plans written in this run: the tool writes one plan per run.
    geschrieben: list[str] = Field(default_factory=list)

    @classmethod
    def aus_umgebung(cls, umgebung: Mapping[str, str]) -> "Eingabe":
        """Read the input from environment variables.

        STAND_REPORT (file, required), STAND_BELEGT (branch names, one per line), STAND_VORHABEN, STAND_REPO,
        STAND_STANDARDS (checkout of astrojones/standards), STAND_STANDARDS_SHA, DM_URL, DM_MODEL.
        """
        quelle = umgebung.get("STAND_REPORT")
        if not quelle:
            meldung = "STAND_REPORT fehlt: Pfad zur Datei von `stand report --json`"
            raise AgentError(meldung)
        report = Report.model_validate_json(Path(quelle).read_text(encoding="utf-8"))
        belegt = frozenset(zeile.strip() for zeile in umgebung.get("STAND_BELEGT", "").splitlines() if zeile.strip())
        standards = umgebung.get("STAND_STANDARDS")
        return cls(
            report=report,
            belegt=belegt,
            vorhaben=umgebung.get("STAND_VORHABEN", "").strip() or None,
            repo=Path(umgebung.get("STAND_REPO") or "."),
            standards=Path(standards) if standards else None,
            standards_sha=umgebung.get("STAND_STANDARDS_SHA") or None,
            dm_url=umgebung.get("DM_URL") or None,
            dm_modell=umgebung.get("DM_MODEL") or None,
        )


class Ergebnis(BaseModel):
    """The choice. `item` is the spec to plan or the plan to build; `plan_pfad` the plan written or to build."""

    model_config = ConfigDict(extra="forbid")

    aktion: Literal["planen", "bauen", "keine"]
    item: str | None = None
    plan_pfad: str | None = None
    begruendung: str = Field(min_length=1)
