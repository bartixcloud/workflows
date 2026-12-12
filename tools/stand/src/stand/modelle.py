"""Typed models shared by parsing, checking and reporting."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class StandError(Exception):
    """Operating failure: nothing was checked or reported."""


class Status(StrEnum):
    """Lifecycle state of a document."""

    ENTWURF = "entwurf"
    FREIGEGEBEN = "freigegeben"
    FERTIG = "fertig"
    VERWORFEN = "verworfen"
    REFERENZ = "referenz"


class Art(StrEnum):
    """Kind of document, given by the directory it lives in."""

    SPEC = "spec"
    PLAN = "plan"


class Kopf(BaseModel):
    """The status header between the two `---` lines."""

    model_config = ConfigDict(extra="forbid")

    status: Status
    spec: str | None = Field(default=None, min_length=1)


class Dokument(BaseModel):
    """One parsed document: a valid header or the reason there is none."""

    model_config = ConfigDict(extra="forbid")

    pfad: str
    art: Art
    titel: str
    kopf: Kopf | None = None
    fehler: str | None = None


class Ungueltig(BaseModel):
    """One finding: an invalid document and why."""

    model_config = ConfigDict(extra="forbid")

    pfad: str
    fehler: str
