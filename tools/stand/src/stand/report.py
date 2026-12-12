"""List the status of all documents as a report. No I/O."""

from pydantic import BaseModel, ConfigDict

from stand.modelle import Art, Dokument, Kopf, StandError, Status, Ungueltig
from stand.pruefung import KEINE_SPEC, befunde, einzeilig

_WURZEL = "docs/superpowers/"
_STATUS_BREITE = 12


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


def erstelle_report(name: str, commit: str, dokumente: list[Dokument]) -> Report:
    """Group the valid documents; the invalid ones are exactly the findings."""
    ungueltig = sorted(befunde(dokumente), key=lambda befund: befund.pfad)
    ungueltige_pfade = {befund.pfad for befund in ungueltig}
    gueltig = [dokument for dokument in dokumente if dokument.pfad not in ungueltige_pfade]
    specs = {dokument.pfad: dokument for dokument in gueltig if dokument.art is Art.SPEC}
    plaene = {dokument.pfad: dokument for dokument in gueltig if dokument.art is Art.PLAN}
    unter_spec: dict[str, list[PlanEintrag]] = {pfad: [] for pfad in specs}
    ohne_spec: list[PlanEintrag] = []
    for pfad in sorted(plaene):
        dokument = plaene[pfad]
        ziel = _kopf(dokument).spec
        if ziel == KEINE_SPEC:
            ohne_spec.append(_plan_eintrag(dokument))
        elif ziel in unter_spec:
            unter_spec[ziel].append(_plan_eintrag(dokument))
        else:
            # befunde() already rejects this; a report is never partial.
            raise StandError(f"{pfad}: spec: zeigt auf keine gültige Spec: {ziel}")
    return Report(
        repo=name,
        commit=commit,
        specs=[
            SpecEintrag(
                pfad=pfad,
                status=_kopf(specs[pfad]).status,
                titel=specs[pfad].titel,
                plaene=unter_spec[pfad],
            )
            for pfad in sorted(specs)
        ],
        ohne_spec=ohne_spec,
        ungueltig=ungueltig,
    )


def als_markdown(report: Report) -> str:
    """A text block with every value single-line and unable to start a line."""
    anzahl_plaene = sum(len(spec.plaene) for spec in report.specs) + len(report.ohne_spec)
    breite = max(
        (len(einzeilig(titel)) for titel in _titel(report)),
        default=1,
    )
    zeilen = [
        f"{einzeilig(report.repo)} @ {einzeilig(report.commit[:7])}"
        f" · {len(report.specs)} Specs, {anzahl_plaene} Pläne,"
        f" {len(report.ungueltig)} ungültig",
        "",
        "```text",
    ]
    for spec in report.specs:
        zeilen.append(_zeile(spec.status, spec.titel, spec.pfad, breite))
        zeilen.extend(
            "  " + _zeile(plan.status, plan.titel, plan.pfad, breite) for plan in spec.plaene
        )
    if report.ohne_spec:
        zeilen.append("Ohne Spec")
        zeilen.extend(
            "  " + _zeile(plan.status, plan.titel, plan.pfad, breite) for plan in report.ohne_spec
        )
    if report.ungueltig:
        zeilen.append("Ungültig")
        zeilen.extend(
            f"  {einzeilig(_relativ(befund.pfad))}  {einzeilig(befund.fehler)}"
            for befund in report.ungueltig
        )
    zeilen.append("```")
    return "\n".join(zeilen) + "\n"


def _titel(report: Report) -> list[str]:
    return [
        *(spec.titel for spec in report.specs),
        *(plan.titel for spec in report.specs for plan in spec.plaene),
        *(plan.titel for plan in report.ohne_spec),
    ]


def _zeile(status: Status, titel: str, pfad: str, breite: int) -> str:
    return f"{status:<{_STATUS_BREITE}}  {einzeilig(titel):<{breite}}  {einzeilig(_relativ(pfad))}"


def _relativ(pfad: str) -> str:
    return pfad.removeprefix(_WURZEL)


def _plan_eintrag(dokument: Dokument) -> PlanEintrag:
    kopf = _kopf(dokument)
    return PlanEintrag(pfad=dokument.pfad, status=kopf.status, titel=dokument.titel)


def _kopf(dokument: Dokument) -> Kopf:
    if dokument.kopf is None:
        raise StandError(f"{dokument.pfad}: gültiges Dokument ohne Kopf")
    return dokument.kopf
