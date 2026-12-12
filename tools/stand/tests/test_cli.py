from conftest import GUELTIG
from stand.cli import main
from stand.repo import kopf_commit
from stand.report import Report

SPEC = "docs/superpowers/specs/garten.md"


def spec(status: str = "freigegeben") -> str:
    return f"---\nstatus: {status}\n---\n# Garten\n"


def test_cli_check_ohne_befunde(erstelle_repo, capsys):
    assert main(["check", "--repo", str(erstelle_repo(GUELTIG))]) == 0
    assert capsys.readouterr().out == "stand: 2 Dokumente, alle gültig\n"


def test_cli_check_mit_befunden(erstelle_repo, capsys):
    repo = erstelle_repo({"docs/superpowers/specs/garten.md": "# ohne Kopf\n"})

    assert main(["check", "--repo", str(repo)]) == 1
    assert capsys.readouterr().out == "docs/superpowers/specs/garten.md: kein Kopf\n"


def test_cli_check_betriebsfehler(tmp_path, capsys):
    assert main(["check", "--repo", str(tmp_path)]) == 2
    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert ausgabe.err.startswith("stand: ")


def test_cli_report_json_validiert_als_report_und_exit_0_trotz_ungueltiger(erstelle_repo, tmp_path, capsys):
    repo = erstelle_repo(
        {
            SPEC: spec(),
            "docs/superpowers/specs/kaputt.md": spec(status="offen"),
        },
    )
    ziel = tmp_path / "stand.json"

    assert main(["report", "--repo", str(repo), "--json", str(ziel)]) == 0

    report = Report.model_validate_json(ziel.read_text())
    assert report.repo == "beispiel"
    assert report.commit == kopf_commit(repo)
    assert capsys.readouterr().out == ""


def test_cli_report_unschreibbarer_pfad_ist_betriebsfehler(erstelle_repo, tmp_path, capsys):
    repo = erstelle_repo({SPEC: spec()})

    assert main(["report", "--repo", str(repo), "--json", str(tmp_path)]) == 2

    ausgabe = capsys.readouterr()
    assert ausgabe.out == ""
    assert ausgabe.err.startswith("stand: ")


def test_cli_report_markdown_nach_stdout(erstelle_repo, capsys):
    repo = erstelle_repo({SPEC: spec()})

    assert main(["report", "--repo", str(repo), "--name", "garten"]) == 0

    assert capsys.readouterr().out.startswith("garten @ ")


def test_cli_unerwartete_ausnahme_ist_exit_2_nicht_1(erstelle_repo, capsys, monkeypatch):
    def kaputt(_repo):
        meldung = "unerwartet"
        raise RuntimeError(meldung)

    monkeypatch.setattr("stand.cli.lade_dokumente", kaputt)

    assert main(["check", "--repo", str(erstelle_repo(GUELTIG))]) == 2
    assert "unerwartet" in capsys.readouterr().err
