"""What the action may do next, decided from the report alone: deterministic, no model, no I/O."""

from pathlib import PurePosixPath

from stand_agent.modelle import Kandidat, PlanEintrag, Report, Status

# A plan that was dropped or is only background material does not plan the spec.
_KEIN_PLAN = frozenset({Status.VERWORFEN, Status.REFERENZ})


def branch_name(kandidat: Kandidat) -> str:
    """`stand/plan-<spec>` or `stand/bau-<plan>`, each without the `.md`."""
    vorsatz = "plan" if kandidat.art == "planen" else "bau"
    return f"stand/{vorsatz}-{PurePosixPath(kandidat.pfad).stem}"


def kandidaten(report: Report, belegt: frozenset[str]) -> list[Kandidat]:
    """Approved plans are built, approved specs without a plan are planned, in the order of the report.

    `belegt` holds branch names (see `branch_name`) that exist or have an open PR; those items are skipped.
    Invalid documents are never candidates, whatever else the report says about them.
    """
    ungueltig = {befund.pfad for befund in report.ungueltig}
    gefunden: list[Kandidat] = []
    for spec in report.specs:
        if spec.pfad in ungueltig:
            continue
        gueltige_plaene = [plan for plan in spec.plaene if plan.pfad not in ungueltig]
        hat_plan = any(plan.status not in _KEIN_PLAN for plan in gueltige_plaene)
        if spec.status is Status.FREIGEGEBEN and not hat_plan:
            gefunden.append(Kandidat(art="planen", pfad=spec.pfad, titel=spec.titel))
        gefunden.extend(_zu_bauen(gueltige_plaene))
    gefunden.extend(_zu_bauen([plan for plan in report.ohne_spec if plan.pfad not in ungueltig]))
    return [kandidat for kandidat in gefunden if branch_name(kandidat) not in belegt]


def _zu_bauen(plaene: list[PlanEintrag]) -> list[Kandidat]:
    return [
        Kandidat(art="bauen", pfad=plan.pfad, titel=plan.titel) for plan in plaene if plan.status is Status.FREIGEGEBEN
    ]
