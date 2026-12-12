"""Judge parsed documents. No I/O."""

from stand.modelle import Art, Dokument, Ungueltig

KEINE_SPEC = "keine"


def einzeilig(text: str) -> str:
    """File names may contain newlines; output lines must not."""
    return "".join(zeichen if zeichen.isprintable() else " " for zeichen in text)


def befunde(dokumente: list[Dokument]) -> list[Ungueltig]:
    """At most one finding per document, in the order of the documents."""
    specs = {d.pfad: d for d in dokumente if d.art is Art.SPEC}
    ergebnis = []
    for dokument in dokumente:
        fehler = _fehler(dokument, specs)
        if fehler is not None:
            ergebnis.append(Ungueltig(pfad=dokument.pfad, fehler=fehler))
    return ergebnis


def pruefe(dokumente: list[Dokument]) -> list[str]:
    """One single-line message per finding."""
    return [einzeilig(f"{befund.pfad}: {befund.fehler}") for befund in befunde(dokumente)]


def _fehler(dokument: Dokument, specs: dict[str, Dokument]) -> str | None:
    if dokument.kopf is None:
        return dokument.fehler
    ziel = dokument.kopf.spec
    if ziel is None or ziel == KEINE_SPEC:
        return None
    if ziel not in specs:
        return f"spec: zeigt nicht auf eine Spec: {ziel}"
    if specs[ziel].kopf is None:
        return f"spec: zeigt auf eine Spec mit ungültigem Kopf: {ziel}"
    return None
