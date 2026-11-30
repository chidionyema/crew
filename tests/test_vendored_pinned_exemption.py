"""Falsifier: a vendored file is exempt from 12-mature-platform and 15-code-standard only while
its bytes equal its pin; one edited byte and both gates grade it again.

Measured 2026-11-14, crew-qa run 43604571450 on lane/vendor-estate-guards-20261114: the lane
vendored three estate-guards files byte-for-byte at a pinned commit (the private repo cannot be
checked out by crew's public CI), and both gates graded those copies as code crew wrote:
12-mature-platform refused `.estate-auditor/drills/audit.py` and `.estate-auditor/vendor-lock-guard.py`
for a missing `Rejected:` header, and 15-code-standard found 9 ruff findings in them. Editing the
copies would break the pin. On main neither gate reads the pin, so the exempt arms here fail there.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
_SPEC = importlib.util.spec_from_file_location(
    "pinned_vendored", ROOT / "scripts" / "pinned_vendored.py"
)
assert _SPEC and _SPEC.loader
pinned_vendored = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(pinned_vendored)

VENDORED = ".estate-auditor/guard.py"
# E741 (ambiguous name) is a finding under crew's ruff rules, and the file has no header marker.
BODY = "l = 1\nprint(l)\n"


def _git(repo: Path, *args: str) -> None:
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def _repo(tmp_path: Path, body: str, pinned_body: str) -> Path:
    """A main with crew's gates, then a branch that vendors one file and pins `pinned_body`."""
    repo = tmp_path / "repo"
    (repo / "scripts" / "verify.d").mkdir(parents=True)
    for rel in (
        "scripts/pinned_vendored.py",
        "scripts/verify.d/12-mature-platform.sh",
        "scripts/verify.d/15-code-standard.sh",
        "pyproject.toml",
    ):
        shutil.copy(ROOT / rel, repo / rel)
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    _git(repo, "checkout", "-q", "-b", "lane")
    (repo / ".estate-auditor").mkdir()
    (repo / VENDORED).write_text(body)
    digest = hashlib.sha256(pinned_body.encode()).hexdigest()
    pin = {"source": "x/y", "commit": "0" * 40, "sha256": {VENDORED: digest}}
    (repo / ".estate-guards-pin.json").write_text(json.dumps(pin))
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "vendor")
    return repo


def _gate(repo: Path, name: str) -> subprocess.CompletedProcess:
    env = {**os.environ, "CREW_ROOT": str(repo), "CREW_VENV": str(ROOT / ".venv")}
    return subprocess.run(
        ["bash", f"scripts/verify.d/{name}"],
        cwd=repo,
        env=env,
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )


def test_helper_lists_only_byte_identical_files(tmp_path):
    (tmp_path / "a.py").write_text("x = 1\n")
    (tmp_path / "b.py").write_text("x = 2\n")
    pin = {
        "sha256": {
            "a.py": hashlib.sha256(b"x = 1\n").hexdigest(),
            "b.py": hashlib.sha256(b"x = 3\n").hexdigest(),
            "gone.py": hashlib.sha256(b"").hexdigest(),
        }
    }
    (tmp_path / pinned_vendored.PIN).write_text(json.dumps(pin))
    assert pinned_vendored.pinned(tmp_path) == ["a.py"]


def test_helper_exempts_nothing_when_the_pin_is_unreadable(tmp_path):
    (tmp_path / pinned_vendored.PIN).write_text("{not json")
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "pinned_vendored.py"), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 2 and run.stdout == "", run


def test_mature_platform_exempts_a_pinned_copy(tmp_path):
    run = _gate(_repo(tmp_path, BODY, BODY), "12-mature-platform.sh")
    assert run.returncode == 0, run.stdout + run.stderr
    assert f"not graded here: {VENDORED}" in run.stdout


def test_code_standard_exempts_a_pinned_copy(tmp_path):
    run = _gate(_repo(tmp_path, BODY, BODY), "15-code-standard.sh")
    assert run.returncode == 0, run.stdout + run.stderr
    assert f"not graded here: {VENDORED}" in run.stdout


# Every failure point the two gates and the helper can stop on is named FM:<id> on its line and
# registered in catalog/failure-modes.json; each test below is the falsifier that names its id.


def _bare(tmp_path: Path, branch: str, with_pyproject: bool = True) -> Path:
    """A one-commit repository holding the gates, on `branch` only."""
    repo = tmp_path / "bare"
    (repo / "scripts" / "verify.d").mkdir(parents=True)
    rels = ["scripts/pinned_vendored.py", *(f"scripts/verify.d/{g}" for g in GATES)]
    for rel in rels + (["pyproject.toml"] if with_pyproject else []):
        shutil.copy(ROOT / rel, repo / rel)
    _git(repo, "init", "-q", "-b", branch)
    _git(repo, "config", "user.email", "t@example.invalid")
    _git(repo, "config", "user.name", "t")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", "base")
    return repo


GATES = ("12-mature-platform.sh", "15-code-standard.sh")


def test_vendored_pin_unreadable_exempts_nothing(tmp_path):
    # FM:crew.vendored-pin-unreadable -- an unreadable pin is exit 2 with nothing printed, so
    # the gates grade every vendored file; the unit arm is
    # test_helper_exempts_nothing_when_the_pin_is_unreadable above.
    (tmp_path / pinned_vendored.PIN).write_text('{"sha256": ["not", "a", "map"]}')
    run = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "pinned_vendored.py"), str(tmp_path)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert run.returncode == 2 and run.stdout == "", run


def test_mature_platform_undeclared_is_refused(tmp_path):
    # FM:crew.mature-platform-undeclared -- exit 1, so verify.sh counts FAIL and crew-qa is red.
    run = _gate(_repo(tmp_path, BODY + "# edited\n", BODY), "12-mature-platform.sh")
    assert run.returncode == 1 and "REFUSED" in run.stdout, run.stdout + run.stderr


def test_code_standard_broken_is_refused(tmp_path):
    # FM:crew.code-standard-broken -- exit "$rc" is 1 on a finding; needs ruff, else BLIND (2).
    run = _gate(_repo(tmp_path, BODY + "# edited\n", BODY), "15-code-standard.sh")
    assert run.returncode == 1 and "E741" in run.stdout, run.stdout + run.stderr


def test_gates_cannot_run_without_their_root(tmp_path):
    # FM:crew.verify-root-unreachable -- cd fails, the gate exits 2: CANNOT RUN, never a pass.
    env = {**os.environ, "CREW_ROOT": str(tmp_path / "absent")}
    for gate in GATES:
        run = subprocess.run(
            ["bash", str(ROOT / "scripts" / "verify.d" / gate)],
            cwd=tmp_path,
            env=env,
            capture_output=True,
            text=True,
            timeout=60,
            check=False,
        )
        assert run.returncode == 2, (gate, run.stdout, run.stderr)


def test_gates_cannot_run_without_a_merge_base(tmp_path):
    # FM:crew.verify-no-merge-base -- no main to measure from: exit 2, the gate never guesses.
    repo = _bare(tmp_path, "lane")
    for gate in GATES:
        run = _gate(repo, gate)
        assert run.returncode == 2, (gate, run.stdout, run.stderr)


def test_code_standard_cannot_run_without_pyproject(tmp_path):
    # FM:crew.verify-no-pyproject -- no Python standard to grade against: exit 2, BLIND.
    run = _gate(_bare(tmp_path, "main", with_pyproject=False), "15-code-standard.sh")
    assert run.returncode == 2 and "no pyproject.toml" in run.stdout, run.stdout + run.stderr


def test_mature_platform_selftest_holds():
    # FM:crew.verify-selftest-failed -- a failing arm exits non-zero; every arm holds today.
    run = subprocess.run(
        ["bash", str(ROOT / "scripts" / "verify.d" / "12-mature-platform.sh"), "--selftest"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert run.returncode == 0 and "0 failures" in run.stdout, run.stdout + run.stderr
