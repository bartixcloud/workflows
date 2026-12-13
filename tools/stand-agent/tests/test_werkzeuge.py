from pathlib import Path

import pytest

from stand_agent.modelle import Eingabe, Report, SpecEintrag, Status
from stand_agent.werkzeuge import VerweigertError, lies_dokument, schreibe_plan

SPEC = "docs/superpowers/specs/2026-01-01-garten.md"
KOPF = f"---\nstatus: entwurf\nspec: {SPEC}\n---\n"


@pytest.fixture
def eingabe(tmp_path: Path) -> Eingabe:
    repo = tmp_path / "repo"
    (repo / "docs/superpowers/specs").mkdir(parents=True)
    (repo / SPEC).write_text("---\nstatus: freigegeben\n---\n# Garten\n", encoding="utf-8")
    standards = tmp_path / "standards"
    (standards / "python").mkdir(parents=True)
    (standards / "python/variants.md").write_text("# Varianten\n", encoding="utf-8")
    (tmp_path / "geheim.txt").write_text("nicht lesen", encoding="utf-8")
    report = Report(
        repo="beispiel",
        commit="0" * 40,
        specs=[SpecEintrag(pfad=SPEC, status=Status.FREIGEGEBEN, titel="Garten", plaene=[])],
        ohne_spec=[],
        ungueltig=[],
    )
    return Eingabe(report=report, repo=repo, standards=standards)


def test_lies_dokument_liest_unter_docs_und_standards(eingabe: Eingabe):
    assert lies_dokument(eingabe, SPEC).endswith("# Garten\n")
    assert lies_dokument(eingabe, "standards/python/variants.md") == "# Varianten\n"


def test_lies_dokument_verweigert_pfade_ausserhalb(eingabe: Eingabe):
    (eingabe.repo / "README.md").write_text("x", encoding="utf-8")
    (eingabe.repo / "docs/anderes.md").write_text("x", encoding="utf-8")
    for pfad in ("README.md", "docs/anderes.md", "docs/superpowers", "", f"/{SPEC}", "/etc/hostname", "standards"):
        with pytest.raises(VerweigertError, match=r"nicht erlaubt|nicht gefunden"):
            lies_dokument(eingabe, pfad)


def test_lies_dokument_ohne_standards_verweigert_standards(eingabe: Eingabe):
    ohne = eingabe.model_copy(update={"standards": None})

    with pytest.raises(VerweigertError, match="nicht erlaubt"):
        lies_dokument(ohne, "standards/python/variants.md")


def test_lies_dokument_verweigert_dotdot_und_symlink(eingabe: Eingabe):
    specs = eingabe.repo / "docs/superpowers/specs"
    (specs / "link.md").symlink_to(eingabe.repo.parent / "geheim.txt")
    (specs / "innen.md").symlink_to(specs / "2026-01-01-garten.md")
    (eingabe.repo / "docs/superpowers/ordner").symlink_to(eingabe.repo.parent, target_is_directory=True)
    (eingabe.repo.parent / "standards/python/link.md").symlink_to(eingabe.repo.parent / "geheim.txt")

    for pfad in (
        "docs/superpowers/../../../geheim.txt",
        "docs/superpowers/specs/../../../../geheim.txt",
        "standards/../geheim.txt",
        "standards/python/../../geheim.txt",
        "docs/superpowers/specs/link.md",
        "docs/superpowers/specs/innen.md",
        "docs/superpowers/ordner/geheim.txt",
        "standards/python/link.md",
    ):
        with pytest.raises(VerweigertError, match="nicht erlaubt"):
            lies_dokument(eingabe, pfad)


def test_lies_dokument_verweigert_zu_grosse_datei(eingabe: Eingabe):
    (eingabe.repo / "docs/superpowers/specs/gross.md").write_text("x" * 300_000, encoding="utf-8")

    with pytest.raises(VerweigertError, match="zu gross"):
        lies_dokument(eingabe, "docs/superpowers/specs/gross.md")


def test_schreibe_plan_schreibt_nur_in_plans_und_setzt_kopf(eingabe: Eingabe):
    pfad = schreibe_plan(eingabe, "2026-01-02-garten.md", KOPF + "# Garten Plan\n\nText\n")

    assert pfad == "docs/superpowers/plans/2026-01-02-garten.md"
    assert (eingabe.repo / pfad).read_text(
        encoding="utf-8"
    ) == f"---\nstatus: freigegeben\nspec: {SPEC}\n---\n# Garten Plan\n\nText\n"
    geschrieben = sorted(p.relative_to(eingabe.repo).as_posix() for p in eingabe.repo.rglob("*") if p.is_file())
    assert geschrieben == [pfad, SPEC]


def test_schreibe_plan_ohne_kopf_nimmt_die_einzige_spec(eingabe: Eingabe):
    pfad = schreibe_plan(eingabe, "plan.md", "# Plan\n")

    assert (eingabe.repo / pfad).read_text(encoding="utf-8") == f"---\nstatus: freigegeben\nspec: {SPEC}\n---\n# Plan\n"


def test_schreibe_plan_verweigert_unbekannte_spec(eingabe: Eingabe):
    fremd = "---\nstatus: freigegeben\nspec: docs/superpowers/specs/anders.md\n---\n# Plan\n"
    keine = "---\nstatus: freigegeben\nspec: keine\n---\n# Plan\n"

    for inhalt in (fremd, keine):
        with pytest.raises(VerweigertError, match="spec"):
            schreibe_plan(eingabe, "plan.md", inhalt)
    assert not (eingabe.repo / "docs/superpowers/plans").exists()


def test_schreibe_plan_verweigert_pfadtrenner_im_dateinamen(eingabe: Eingabe):
    for name in (
        "../x.md",
        "a/b.md",
        "a\\b.md",
        "/abs.md",
        "..",
        ".versteckt.md",
        "plan.txt",
        "",
        "a..b.md",
        "plan.md\n",
        ".md",
    ):
        with pytest.raises(VerweigertError, match="Dateiname"):
            schreibe_plan(eingabe, name, "# Plan\n")
    assert not (eingabe.repo / "docs/superpowers/plans").exists()


def test_schreibe_plan_verweigert_ueberschreiben(eingabe: Eingabe):
    plaene = eingabe.repo / "docs/superpowers/plans"
    plaene.mkdir()
    (plaene / "alt.md").write_text("alt", encoding="utf-8")
    (plaene / "link.md").symlink_to(eingabe.repo.parent / "geheim.txt")

    for name in ("alt.md", "link.md"):
        with pytest.raises(VerweigertError, match="existiert"):
            schreibe_plan(eingabe, name, "# Plan\n")
    assert (plaene / "alt.md").read_text(encoding="utf-8") == "alt"
    assert (eingabe.repo.parent / "geheim.txt").read_text(encoding="utf-8") == "nicht lesen"


def test_schreibe_plan_schreibt_nicht_durch_symlink_verzeichnis(eingabe: Eingabe):
    aussen = eingabe.repo.parent / "aussen"
    aussen.mkdir()
    (eingabe.repo / "docs/superpowers/plans").symlink_to(aussen, target_is_directory=True)

    with pytest.raises(VerweigertError, match="nicht erlaubt"):
        schreibe_plan(eingabe, "plan.md", "# Plan\n")
    assert list(aussen.iterdir()) == []


def test_schreibe_plan_schreibt_einen_plan_je_lauf(eingabe: Eingabe):
    schreibe_plan(eingabe, "eins.md", "# Eins\n")

    with pytest.raises(VerweigertError, match="ein Plan je Lauf"):
        schreibe_plan(eingabe, "zwei.md", "# Zwei\n")
    assert not (eingabe.repo / "docs/superpowers/plans/zwei.md").exists()


def test_schreibe_plan_verweigert_belegte_spec(eingabe: Eingabe):
    belegt = eingabe.model_copy(update={"belegt": frozenset({"stand/plan-2026-01-01-garten"})})

    with pytest.raises(VerweigertError, match="spec"):
        schreibe_plan(belegt, "plan.md", "# Plan\n")
