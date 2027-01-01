"""nono-audit.py against a real nono ($NONO), which writes the records. Run outside any sandbox: NONO=/path/to/nono pytest tests"""
from __future__ import annotations

import json
import lzma
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

TOOL = Path(__file__).parent.parent / "nono-audit.py"
NONO = os.environ.get("NONO") or shutil.which("nono")
pytestmark = pytest.mark.skipif(not NONO, reason="no nono: set $NONO")


class State:
    def __init__(self, home: Path) -> None:
        self.root = home / "nono"
        self.env = {**os.environ, "XDG_STATE_HOME": str(home), "NONO": str(NONO)}

    def nono(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([str(NONO), *args], env=self.env, capture_output=True, text=True, stdin=subprocess.DEVNULL)

    def tool(self, *args: str) -> subprocess.CompletedProcess[str]:
        return subprocess.run([sys.executable, str(TOOL), *args], env=self.env, capture_output=True, text=True)

    def files(self) -> dict[str, tuple[int, int, bytes]]:
        return {str(p.relative_to(self.root)): (p.stat().st_mode, p.stat().st_mtime_ns // 10**6, p.read_bytes() if p.is_file() else b"")
                for top in ("audit", "sessions") for p in (self.root / top).rglob("*") if not p.name.startswith("ledger.")}

    def ids(self) -> list[str]:
        return sorted(p.name for p in (self.root / "audit").iterdir() if p.is_dir())

    def forge(self, record: str) -> None:
        log = self.root / "audit" / record / "audit-events.ndjson"
        log.write_bytes(log.read_bytes().replace(b"/bin/echo", b"/bin/true"))


@pytest.fixture
def tmp_path() -> Iterator[Path]:
    """Not in /tmp, which nono's default profile grants: nono refuses a state directory in what it grants."""
    with tempfile.TemporaryDirectory(dir="/dev/shm") as directory:
        yield Path(directory)


@pytest.fixture
def state(tmp_path: Path) -> State:
    s = State(tmp_path / "state")
    (tmp_path / "state").mkdir()
    (tmp_path / "work").mkdir()
    for word in ("one", "two", "three"):
        r = s.nono("run", "--allow", str(tmp_path / "work"), "--", "/bin/echo", word)
        assert r.returncode == 0, r.stderr
    assert len(s.ids()) == 3
    return s


def test_pack_keeps_what_nono_says(state: State) -> None:
    def answers() -> list[tuple[int, str]]:
        out = []
        for record in ids:
            for args in (("verify", record, "--json"), ("show", record, "--json"), ("show", record)):
                r = state.tool(*args)
                out.append((r.returncode, r.stdout + r.stderr))
        listed = json.loads(state.tool("list", "--json").stdout)
        return [*out, (0, json.dumps([{k: v for k, v in e.items() if k != "disk_size"} for e in listed]))]

    ids = state.ids()
    before, files = answers(), state.files()
    assert json.loads(before[0][1])["session"]["records_verified"]
    r = state.tool("pack", "--min-age", "0")
    assert r.returncode == 0 and "packed as it is" not in r.stdout and "chain" not in r.stdout, r.stdout + r.stderr
    assert state.ids() == [] and not list((state.root / "sessions").glob("*.json"))
    assert answers() == before
    home = state.root.parent / "restored"
    assert state.tool("restore", str(home)).returncode == 0
    state.root = home / "nono"
    assert state.files() == files


def test_new_records_after_a_pack(state: State, tmp_path: Path) -> None:
    state.tool("pack", "--min-age", "0")
    assert state.nono("run", "--allow", str(tmp_path / "work"), "--", "/bin/echo", "four").returncode == 0
    [new] = state.ids()
    assert json.loads(state.tool("verify", new, "--json").stdout)["ledger"]["entry_count"] == 4
    assert len(json.loads(state.tool("list", "--json").stdout)) == 4
    assert len(json.loads(state.tool("list", "--json", "--today").stdout)) == 4
    assert json.loads(state.tool("list", "--json", "--until", "2001-01-01").stdout or "[]") == []
    assert state.tool("pack", "--min-age", "0").returncode == 0
    assert len(list((state.root / "packed").glob("*.tar.xz"))) == 2
    assert len(json.loads(state.tool("list", "--json").stdout)) == 4


def test_nothing_to_do_is_silent(state: State) -> None:
    files = state.files()
    r = state.tool("pack")  # all younger than an hour
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")
    assert state.files() == files
    assert "3 records to pack" in state.tool("pack", "--min-age", "0", "--dry-run").stdout
    assert state.files() == files


def test_a_running_session_stays(state: State) -> None:
    running, undelivered, killed = state.ids()
    registry = state.root / "sessions" / f"{running}.json"
    registry.write_text(json.dumps({**json.loads(registry.read_text()), "status": "running", "supervisor_pid": os.getpid()}))
    (state.root / "audit" / undelivered / "platform-audit-origin.json").write_text('{"url": "x"}')
    registry = state.root / "sessions" / f"{killed}.json"
    registry.write_text(json.dumps({**json.loads(registry.read_text()), "status": "running", "supervisor_pid": 2**22 + 1}))
    (state.root / "audit" / killed / "session.json").unlink()
    r = state.tool("pack", "--min-age", "0")
    assert r.returncode == 0, r.stdout
    assert state.ids() == sorted((running, undelivered))
    assert f"{killed}: packed as it is, nono does not verify it: it has no session.json" in r.stdout


def test_a_forged_record_is_kept_and_still_fails(state: State) -> None:
    forged = state.ids()[0]
    state.forge(forged)
    assert state.nono("audit", "verify", forged).returncode != 0
    r = state.tool("pack", "--min-age", "0")
    assert r.returncode == 0 and f"{forged}: packed as it is" in r.stdout
    assert state.ids() == []
    assert state.tool("verify", forged).returncode != 0


def test_says_what_is_wrong(state: State) -> None:
    """Forged metadata, and a record missing from the ledger."""
    forged, unlisted, _ = state.ids()
    metadata = state.root / "audit" / forged / "session.json"
    metadata.write_text(metadata.read_text().replace('"exit_code": 0', '"exit_code": 1'))
    ledger = state.root / "audit/ledger.ndjson"
    ledger.write_text("".join(line for line in ledger.read_text().splitlines(keepends=True) if unlisted not in line))
    r = state.tool("pack", "--min-age", "0")
    assert r.returncode == 0
    assert f"{forged}: packed as it is, nono does not verify it: its metadata differs" in r.stdout
    assert f"{unlisted}: packed as it is, nono does not verify it: it has no line in the ledger" in r.stdout
    assert r.stdout.count("packed as it is") == 2


def test_a_bad_archive_removes_nothing(state: State) -> None:
    """An archive that differs from the files in place, as after a fault of the disk or an interrupted run."""
    ids, good = state.ids(), state.files()
    home = state.root.parent
    shutil.copytree(home, home.with_name("saved"))
    state.forge(ids[0])
    assert state.tool("pack", "--min-age", "0").returncode == 0
    for top in ("audit", "sessions"):
        shutil.copytree(home.with_name("saved") / "nono" / top, state.root / top, dirs_exist_ok=True)
    r = state.tool("pack", "--min-age", "0")
    assert r.returncode == 1 and f"{ids[0]}: NOT packed" in r.stdout
    assert state.ids() == ids[:1]  # the two others were proven, and removed
    assert {k: v for k, v in good.items() if ids[0] in k and v[2]}.items() <= state.files().items()


def test_a_damaged_archive_removes_nothing(state: State) -> None:
    home = state.root.parent
    shutil.copytree(home, home.with_name("saved"))
    assert state.tool("pack", "--min-age", "0").returncode == 0
    [archive] = (state.root / "packed").glob("*.tar.xz")
    data = bytearray(archive.read_bytes())
    data[len(data) // 2] ^= 1
    archive.write_bytes(data)
    with pytest.raises(lzma.LZMAError):
        lzma.decompress(bytes(data))
    for top in ("audit", "sessions"):
        shutil.copytree(home.with_name("saved") / "nono" / top, state.root / top, dirs_exist_ok=True)
    files = state.files()
    assert state.tool("pack", "--min-age", "0").returncode != 0
    assert state.files() == files


def test_an_interrupted_pack_is_finished(state: State) -> None:
    home, ids = state.root.parent, state.ids()
    shutil.copytree(home, home.with_name("saved"))
    assert state.tool("pack", "--min-age", "0").returncode == 0
    for index in (state.root / "packed").glob("*.ids"):
        index.unlink()
    for top in ("audit", "sessions"):
        shutil.copytree(home.with_name("saved") / "nono" / top, state.root / top, dirs_exist_ok=True)
    assert state.tool("pack", "--min-age", "0").returncode == 0
    assert state.ids() == [] and len(list((state.root / "packed").glob("*.tar.xz"))) == 1
    assert sorted(e["session_id"] for e in json.loads(state.tool("list", "--json").stdout)) == ids
