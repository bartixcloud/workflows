"""Typed models shared by parsing, checking and reporting."""

from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field


class StandError(Exception):
    """Operating failure: nothing was checked or reported."""


class Status(StrEnum):
    ENTWURF = "entwurf"
    FREIGEGEBEN = "freigegeben"
    FERTIG = "fertig"
    VERWORFEN = "verworfen"
    REFERENZ = "referenz"


class Art(StrEnum):
    SPEC = "spec"
    PLAN = "plan"


class Kopf(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: Status
    spec: str | None = Field(default=None, min_length=1)


class Dokument(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pfad: str
    art: Art
    titel: str
    kopf: Kopf | None = None
    fehler: str | None = None


class Ungueltig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pfad: str
    fehler: str
