from conftest import GUELTIG

from stand.cli import main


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
