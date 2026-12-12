import subprocess
from typing import TYPE_CHECKING

import pytest

from conftest import GUELTIG, PLAN, SPEC, git, schreibe
from stand.modelle import Art, StandError
from stand.repo import kopf_commit, lade_dokumente

if TYPE_CHECKING:
    from pathlib import Path


def test_rekursiv_nur_getrackte_md(erstelle_repo):
    repo = erstelle_repo(
        GUELTIG
        | {
            "docs/superpowers/specs/alt/schuppen.md": SPEC,
            "docs/superpowers/specs/notiz.txt": "x",
            "docs/superpowers/other/fremd.md": SPEC,
            "README.md": "# x",
        }
    )
    schreibe(repo, {"docs/superpowers/specs/ungetrackt.md": SPEC})

    dokumente = lade_dokumente(repo)

    assert [(d.pfad, d.art) for d in dokumente] == [
        ("docs/superpowers/plans/beet.md", Art.PLAN),
        ("docs/superpowers/specs/alt/schuppen.md", Art.SPEC),
        ("docs/superpowers/specs/garten.md", Art.SPEC),
    ]


def test_pfade_sind_relativ_zum_uebergebenen_verzeichnis(erstelle_repo):
    repo = erstelle_repo({f"innen/{name}": inhalt for name, inhalt in GUELTIG.items()})

    pfade = [d.pfad for d in lade_dokumente(repo / "innen")]

    assert pfade == ["docs/superpowers/plans/beet.md", "docs/superpowers/specs/garten.md"]


def test_umlaute_und_leerzeichen_im_namen(erstelle_repo):
    repo = erstelle_repo({"docs/superpowers/specs/Gemüse Beet.md": "---\nstatus: fertig\n---\n"})

    (dokument,) = lade_dokumente(repo)

    assert dokument.pfad == "docs/superpowers/specs/Gemüse Beet.md"
    assert dokument.titel == "Gemüse Beet"
    assert dokument.fehler is None


def test_kein_utf8_ist_ungueltiges_dokument(erstelle_repo):
    repo = erstelle_repo({"docs/superpowers/specs/latin.md": "# Gemüse".encode("latin-1")})

    (dokument,) = lade_dokumente(repo)

    assert dokument.kopf is None
    assert dokument.fehler == "keine UTF-8-Datei"


def test_symlink_wird_nicht_gelesen(erstelle_repo, tmp_path):
    (tmp_path / "aussen.md").write_text("---\nstatus: freigegeben\n---\n# Geheim\n")
    repo = erstelle_repo(GUELTIG)
    (repo / "docs/superpowers/specs/link.md").symlink_to(tmp_path / "aussen.md")
    git(repo, "add", "docs/superpowers/specs/link.md")

    link = next(d for d in lade_dokumente(repo) if d.pfad.endswith("link.md"))

    assert link.kopf is None
    assert link.fehler == "symbolischer Link"
    assert link.titel == "link"


@pytest.mark.parametrize("dateien", [{}, {"README.md": "# x"}])
def test_keine_dokumente_ist_fehler(erstelle_repo, dateien):
    with pytest.raises(StandError, match="keine Dokumente"):
        lade_dokumente(erstelle_repo(dateien))


@pytest.mark.parametrize("name", ["leer", "fehlt"])
def test_kein_repo_ist_fehler(tmp_path, name):
    (tmp_path / "leer").mkdir()

    with pytest.raises(StandError, match="git"):
        lade_dokumente(tmp_path / name)


def test_geloeschte_getrackte_datei_ist_fehler(erstelle_repo):
    repo = erstelle_repo(GUELTIG)
    (repo / "docs/superpowers/plans/beet.md").unlink()

    with pytest.raises(StandError, match=r"beet\.md"):
        lade_dokumente(repo)


def test_kein_git_programm_ist_fehler(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))

    with pytest.raises(StandError, match="git"):
        lade_dokumente(tmp_path)


def test_git_nicht_startbar_ist_fehler(tmp_path, monkeypatch):
    def verweigert(*_argumente, **_optionen):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr("stand.repo.subprocess.run", verweigert)

    with pytest.raises(StandError, match="Permission denied"):
        lade_dokumente(tmp_path)


def test_kopf_commit(erstelle_repo):
    repo = erstelle_repo({"docs/superpowers/plans/beet.md": PLAN})
    erwartet = subprocess.run(
        ["git", "-C", str(repo), "rev-parse", "HEAD"], check=True, capture_output=True, text=True
    ).stdout.strip()

    assert kopf_commit(repo) == erwartet


def test_kopf_commit_ohne_commit_ist_fehler(tmp_path: Path):
    git(tmp_path, "init", "-q")

    with pytest.raises(StandError):
        kopf_commit(tmp_path)


def test_git_umgebung_aendert_nicht_welches_repo_gelesen_wird(erstelle_repo, tmp_path, monkeypatch):
    repo = erstelle_repo(GUELTIG)
    fremd = tmp_path / "fremd"
    fremd.mkdir()
    git(fremd, "init", "-q")
    monkeypatch.setenv("GIT_DIR", str(fremd / ".git"))
    monkeypatch.setenv("GIT_WORK_TREE", str(fremd))

    assert [d.pfad for d in lade_dokumente(repo)] == [
        "docs/superpowers/plans/beet.md",
        "docs/superpowers/specs/garten.md",
    ]


def test_git_pathspec_umgebung_wird_ignoriert(erstelle_repo, monkeypatch):
    # No lower-case sibling directory, or a case-insensitive file system merges them.
    repo = erstelle_repo({"docs/superpowers/plans/beet.md": PLAN, "docs/superpowers/Specs/g.md": SPEC})
    monkeypatch.setenv("GIT_ICASE_PATHSPECS", "1")

    assert [d.pfad for d in lade_dokumente(repo)] == ["docs/superpowers/plans/beet.md"]


def test_gross_geschriebenes_md_zaehlt_als_dokument(erstelle_repo):
    repo = erstelle_repo({"docs/superpowers/specs/laut.MD": "---\nstatus: fertig\n---\n# Laut\n"})

    (dokument,) = lade_dokumente(repo)

    assert dokument.pfad == "docs/superpowers/specs/laut.MD"
    assert dokument.kopf is not None


def test_dateiname_ohne_utf8_ist_ungueltiges_dokument(erstelle_repo, monkeypatch):
    repo = erstelle_repo(GUELTIG)
    # What `git ls-files -z` yields for the file name b"\xe4.md", decoded with surrogateescape.
    ausgabe = "docs/superpowers/specs/\udce4.md\0docs/superpowers/specs/garten.md\0"
    monkeypatch.setattr("stand.repo._git", lambda *_argumente: ausgabe)

    gut, kaputt = lade_dokumente(repo)

    assert kaputt.pfad == "docs/superpowers/specs/�.md"
    assert kaputt.kopf is None
    assert kaputt.fehler == "Dateiname ist kein UTF-8"
    assert gut.kopf is not None
    kaputt.model_dump_json().encode()
