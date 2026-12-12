from stand.modelle import Status, Ungueltig
from stand.repo import lade_dokumente
from stand.report import PlanEintrag, Report, SpecEintrag, als_markdown, erstelle_report

COMMIT = "0123456789abcdef0123456789abcdef01234567"
SPEC = "docs/superpowers/specs/garten.md"
WALD = "docs/superpowers/specs/wald.md"
PLAN = "docs/superpowers/plans/beet.md"


def spec(status: str = "freigegeben", titel: str = "Garten") -> str:
    return f"---\nstatus: {status}\n---\n# {titel}\n"


def plan(ziel: str = SPEC, status: str = "fertig", titel: str = "Beet") -> str:
    return f"---\nstatus: {status}\nspec: {ziel}\n---\n# {titel}\n"


def bericht(erstelle_repo, dateien: dict[str, str]) -> Report:
    repo = erstelle_repo(dateien)
    return erstelle_report("beispiel", COMMIT, lade_dokumente(repo))


def alle_pfade(report: Report) -> list[str]:
    return [
        *(spec.pfad for spec in report.specs),
        *(plan.pfad for spec in report.specs for plan in spec.plaene),
        *(plan.pfad for plan in report.ohne_spec),
        *(befund.pfad for befund in report.ungueltig),
    ]


def test_plaene_unter_ihrer_spec_sortiert_nach_pfad(erstelle_repo):
    garten = "docs/superpowers/specs/garten.md"
    report = bericht(
        erstelle_repo,
        {
            WALD: spec(titel="Wald"),
            garten: spec(),
            "docs/superpowers/plans/z-beet.md": plan(garten),
            "docs/superpowers/plans/a-beet.md": plan(garten),
            "docs/superpowers/plans/wald.md": plan(WALD, titel="Wald"),
        },
    )

    assert [spec.pfad for spec in report.specs] == [garten, WALD]
    assert [plan.pfad for plan in report.specs[0].plaene] == [
        "docs/superpowers/plans/a-beet.md",
        "docs/superpowers/plans/z-beet.md",
    ]
    assert [plan.pfad for plan in report.specs[1].plaene] == ["docs/superpowers/plans/wald.md"]


def test_spec_keine_landet_in_ohne_spec(erstelle_repo):
    report = bericht(
        erstelle_repo,
        {
            SPEC: spec(),
            "docs/superpowers/plans/zaun.md": plan("keine", titel="Zaun"),
        },
    )

    assert report.specs[0].plaene == []
    assert [plan.pfad for plan in report.ohne_spec] == ["docs/superpowers/plans/zaun.md"]
    assert report.ungueltig == []


def test_befunde_aus_pruefe_landen_in_ungueltig(erstelle_repo):
    report = bericht(
        erstelle_repo,
        {
            SPEC: spec(),
            "docs/superpowers/specs/kaputt.md": spec(status="offen"),
            "docs/superpowers/plans/fehlt.md": plan("docs/superpowers/specs/fehlt.md"),
        },
    )

    assert [spec.pfad for spec in report.specs] == [SPEC]
    assert report.specs[0].plaene == []
    assert report.ohne_spec == []
    assert [befund.pfad for befund in report.ungueltig] == [
        "docs/superpowers/plans/fehlt.md",
        "docs/superpowers/specs/kaputt.md",
    ]
    assert report.ungueltig[0].fehler.startswith("spec: ")


def test_jedes_dokument_genau_einmal(erstelle_repo):
    repo = erstelle_repo(
        {
            SPEC: spec(),
            "docs/superpowers/specs/kaputt.md": spec(status="offen"),
            "docs/superpowers/plans/unter-kaputt.md": plan("docs/superpowers/specs/kaputt.md"),
            "docs/superpowers/plans/beet.md": plan(),
            "docs/superpowers/plans/zaun.md": plan("keine"),
        },
    )
    dokumente = lade_dokumente(repo)
    report = erstelle_report("beispiel", COMMIT, dokumente)

    assert sorted(alle_pfade(report)) == sorted(dokument.pfad for dokument in dokumente)
    assert len(alle_pfade(report)) == len(set(alle_pfade(report)))


def test_verworfen_und_referenz_werden_mitgelistet(erstelle_repo):
    report = bericht(
        erstelle_repo,
        {
            SPEC: spec(status="referenz"),
            "docs/superpowers/plans/alt.md": plan(status="verworfen"),
        },
    )

    assert report.specs[0].status is Status.REFERENZ
    assert report.specs[0].plaene[0].status is Status.VERWORFEN


def test_markdown_kopfzeile(erstelle_repo):
    report = bericht(
        erstelle_repo,
        {
            SPEC: spec(),
            "docs/superpowers/plans/beet.md": plan(),
            "docs/superpowers/plans/zaun.md": plan("keine"),
            "docs/superpowers/specs/kaputt.md": spec(status="offen"),
        },
    )

    markdown = als_markdown(report)

    assert markdown.splitlines()[0] == "beispiel @ 0123456 · 1 Specs, 2 Pläne, 1 ungültig"
    assert "```text" in markdown
    assert "Ungültig" in markdown
    assert "specs/garten.md" in markdown
    assert "docs/superpowers/" not in markdown


def test_markdown_werte_beginnen_keine_zeile():
    boese = "Beet\n```\n# nicht schließen"
    report = Report(
        repo="r\n```",
        commit=COMMIT,
        specs=[
            SpecEintrag(
                pfad=SPEC,
                status=Status.FREIGEGEBEN,
                titel=boese,
                plaene=[PlanEintrag(pfad=PLAN, status=Status.FERTIG, titel=boese)],
            )
        ],
        ohne_spec=[],
        ungueltig=[Ungueltig(pfad=f"{PLAN}\n```", fehler=boese)],
    )

    zeilen = als_markdown(report).splitlines()

    assert zeilen[-1] == "```"
    assert zeilen.count("```") == 1
