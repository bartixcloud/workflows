import os
import subprocess
from pathlib import Path

import pytest

from stand_agent.modelle import Report

STAND = Path(__file__).resolve().parents[2] / "stand"
BEISPIEL = STAND / "tests" / "fixtures" / "beispiel"


@pytest.fixture(scope="session")
def beispiel_report(tmp_path_factory: pytest.TempPathFactory) -> Report:
    """The real `stand report --json` of the garden fixture: the contract, not a hand-written copy."""
    ziel = tmp_path_factory.mktemp("report") / "report.json"
    # uv would warn about, and could reuse, the virtualenv of this very test run.
    umgebung = {name: wert for name, wert in os.environ.items() if name != "VIRTUAL_ENV"}
    subprocess.run(
        [
            "uv",
            "run",
            "--frozen",
            "--project",
            str(STAND),
            "stand",
            "report",
            "--repo",
            str(BEISPIEL),
            "--json",
            str(ziel),
        ],
        check=True,
        capture_output=True,
        env=umgebung,
    )
    return Report.model_validate_json(ziel.read_text(encoding="utf-8"))
