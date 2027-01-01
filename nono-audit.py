#!/usr/bin/env python3
"""Keep every audit record of nono, in a fraction of the disk space.

nono writes a directory of small files for each command it confines, and never removes one. `pack` moves the files of finished records, unchanged, to
compressed archives, one per day, in the directory `packed` beside `audit`. Nothing is lost: nono lists, shows and verifies packed records through this program.

    nono-audit.py pack [--min-age HOURS] [--dry-run]   pack the records unchanged for HOURS (default 1); silent when there are none
    nono-audit.py list [OPTIONS OF nono audit list]    all records, packed or not; `disk_size` counts only the metadata of a packed one
    nono-audit.py show ID [OPTIONS]                    like nono audit show
    nono-audit.py verify ID [OPTIONS]                  like nono audit verify, with the ledger
    nono-audit.py restore DIRECTORY [ID...]            copy packed records (default: all) and the ledger to a new directory, for any other command:
                                                       XDG_STATE_HOME=DIRECTORY nono ...

`pack` removes a file only after it has read the archive back, compared the file with its copy, and had nono verify the copy. A record that nono does not
verify is packed too, if the original fails as well, and named in the output. Records of sessions that may still run stay as they are, and so do those that wait
for delivery to nono's platform. The ledger stays as it is. Exit status of `pack`: 1 when a record could not be packed; its files are then still in place.

An archive is an ordinary tar: `tar -xJf DAY.tar.xz` gives the files back without this program. nono: the one in the path, or $NONO.
"""
from __future__ import annotations

import argparse
import contextlib
import fcntl
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import time
from collections import defaultdict
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

NONO = os.environ.get("NONO", "nono")
STATE = Path(os.environ.get("XDG_STATE_HOME") or Path.home() / ".local/state") / "nono"
PACKED = STATE / "packed"
SUFFIX = ".tar.xz"
# The only names that an archive may hold, so that unpacking writes nowhere else
MEMBER = re.compile(r"(audit|sessions)/(?!\.\.?(/|$))[^/]+(/(?!\.\.?(/|$))[^/]+)*")
INTERCEPT = re.compile(r"intercept-(\d+)-\d+")  # a directory that nono creates for each session with a proxy, and leaves behind empty


def die(message: str) -> SystemExit:
    print(f"nono-audit: {message}", file=sys.stderr)
    return SystemExit(1)


def record_of(member: str) -> str:
    """The record that a file belongs to: audit/ID/..., sessions/ID.json, sessions/ID.events.ndjson or sessions/intercept-..."""
    top, name = member.split("/")[:2]
    return name if top == "audit" else name.split(".")[0]


# --- archives ---

def archives() -> list[Path]:
    return sorted(PACKED.glob("*" + SUFFIX))


def ids_in(archive: Path) -> set[str]:
    """The records of an archive, from the list beside it, which is written again when it is missing."""
    index = archive.with_name(archive.name.removesuffix(SUFFIX) + ".ids")
    if not index.exists():
        with tarfile.open(archive) as tar:
            write_private(index, "".join(f"{i}\n" for i in sorted({record_of(m.name) for m in tar})))
    return set(index.read_text().split())


def write_private(path: Path, text: str) -> None:
    partial = path.with_name(path.name + ".partial")
    partial.write_text(text)
    partial.replace(path)


def unpack(archive: Path, root: Path, wanted: Callable[[str], bool], only_metadata: bool = False) -> None:
    with tarfile.open(archive, "r|xz") as tar:
        for m in tar:
            if not MEMBER.fullmatch(m.name) or not (m.isreg() or m.isdir()):
                raise die(f"{archive}: unexpected member {m.name!r}")
            if only_metadata and not m.name.endswith("/session.json"):
                return  # build() puts these first
            if wanted(record_of(m.name)):
                (root / m.name).parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                tar.extract(m, root, filter="fully_trusted")


def build(archive: Path, members: list[str]) -> None:
    """Like files follow each other, which compresses best, and the metadata comes first, for `list`."""
    def order(member: str) -> tuple[bool, bool, str, float, str]:
        name = member.split("/")[-1]
        return (not member.endswith("/session.json"), member.startswith("sessions/"), name if member.startswith("audit/") else "",
                (STATE / member).lstat().st_mtime, member)

    partial = archive.with_name(archive.name + ".partial")
    with partial.open("wb") as f:
        with tarfile.open(fileobj=f, mode="w:xz", format=tarfile.PAX_FORMAT) as tar:
            # Directories last: writing a file in one would change its time
            dirs = [m for m in members if (STATE / m).is_dir()]
            for m in sorted(set(members) - set(dirs), key=order) + sorted(dirs, reverse=True):
                tar.add(STATE / m, arcname=m, recursive=False)
        f.flush()
        os.fsync(f.fileno())
    partial.replace(archive)
    fd = os.open(archive.parent, os.O_RDONLY)
    os.fsync(fd)
    os.close(fd)


# --- what nono reads ---

@contextlib.contextmanager
def view() -> Iterator[Path]:
    """A state directory of our own for nono, in memory: records quote environments, which should reach no other disk."""
    shm = Path("/dev/shm")
    parent = shm if os.access(shm, os.W_OK) else STATE
    base = Path(tempfile.mkdtemp(prefix="nono-audit-", dir=parent))
    try:
        new_state(base / "nono")
        yield base
    finally:
        shutil.rmtree(base)


def new_state(root: Path) -> None:
    for d in (root, root / "audit", root / "sessions"):
        d.mkdir(mode=0o700)
    ledger = STATE / "audit/ledger.ndjson"
    if ledger.exists():
        with (STATE / "audit/ledger.lock").open("a") as lock:  # nono appends under this lock
            fcntl.flock(lock, fcntl.LOCK_SH)
            shutil.copyfile(ledger, root / "audit/ledger.ndjson")


def nono_audit(args: list[str], base: Path | None, **options: Any) -> subprocess.CompletedProcess[str]:
    env = dict(os.environ) if base is None else {**os.environ, "XDG_STATE_HOME": str(base)}
    try:
        return subprocess.run([NONO, "audit", *args], env=env, text=True, **options)
    except FileNotFoundError:
        raise die(f"no nono at {NONO}: set $NONO") from None


def ledger_digests(root: Path) -> dict[str, str]:
    ledger = root / "audit/ledger.ndjson"
    if not ledger.exists():
        return {}
    return {line["session_id"]: line["session_digest"] for line in map(json.loads, ledger.read_text().splitlines()) if line}


def problem(record: str, base: Path | None, digests: dict[str, str]) -> str | None:
    """Why nono does not verify a record, or None. nono computes all hashes. Its digest of the metadata is compared here with the line of the ledger, because
    nono would check the chain of the whole ledger again for each record."""
    if not ((base / "nono" if base else STATE) / "audit" / record / "session.json").exists():
        return "it has no session.json, as its session was killed"
    r = nono_audit(["verify", record, "--json"], base, capture_output=True)
    try:
        v = json.loads(r.stdout)
        signed = v["attestation"]
        if not v["session"]["records_verified"]:
            return "its events do not match their hashes"
        if signed["verification_error"] or signed["present"] and not (signed["signature_verified"] and signed["merkle_root_matches"]):
            return "its signature is not valid"
        if record not in digests:
            return "it has no line in the ledger"
        return None if v["ledger"]["session_digest"] == digests[record] else "its metadata differs from its line in the ledger"
    except (ValueError, KeyError):
        return r.stderr.strip() or f"nono audit verify: exit status {r.returncode}"


def chain_holds(record: str, base: Path) -> bool:
    r = nono_audit(["verify", record, "--json"], base, capture_output=True)
    try:
        return bool(json.loads(r.stdout)["ledger"]["ledger_chain_verified"])
    except (ValueError, KeyError):
        return False


# --- pack ---

def records() -> dict[str, list[str]]:
    """The files and directories of each record, as paths below STATE, each directory after what it holds."""
    found: dict[str, list[str]] = defaultdict(list)
    for top in ("audit", "sessions"):
        if not (STATE / top).is_dir():
            continue
        for e in os.scandir(STATE / top):
            if e.is_dir(follow_symlinks=False):
                for directory, _, files in os.walk(e.path, topdown=False):
                    found[e.name] += [os.path.relpath(p, STATE) for p in (*(os.path.join(directory, f) for f in files), directory)]
            elif top == "sessions":
                found[record_of(f"sessions/{e.name}")].append(f"sessions/{e.name}")
    return found


def count_records(names: Iterable[str]) -> int:
    return sum(not INTERCEPT.fullmatch(n) for n in names)


def process_exists(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


def finished(record: str, members: list[str], before: float) -> bool:
    try:
        stats = [(STATE / m).lstat() for m in members]
        if any(s.st_mtime > before or not (stat.S_ISREG(s.st_mode) or stat.S_ISDIR(s.st_mode)) for s in stats):
            return False
        if m := INTERCEPT.fullmatch(record):
            return not process_exists(int(m[1]))
        registry, origin = STATE / f"sessions/{record}.json", STATE / f"audit/{record}/platform-audit-origin.json"
        if registry.exists():
            r = json.loads(registry.read_bytes())
            # A pid used again by another process only delays the packing
            if r["status"] != "exited" and process_exists(r["supervisor_pid"]):
                return False
        elif not (STATE / f"audit/{record}/session.json").exists():
            return False  # nothing says whether it runs
        return not origin.exists() or json.loads(origin.read_bytes()) is None
    except (FileNotFoundError, ValueError, KeyError):
        return False


def day_of(record: str, members: list[str]) -> str:
    for path in (STATE / f"audit/{record}/session.json", STATE / f"sessions/{record}.json"):
        with contextlib.suppress(FileNotFoundError, ValueError, KeyError):
            return datetime.fromisoformat(json.loads(path.read_bytes())["started"]).astimezone(UTC).strftime("%Y-%m-%d")
    return datetime.fromtimestamp((STATE / members[-1]).lstat().st_mtime, UTC).strftime("%Y-%m-%d")


def same(original: Path, copy: Path) -> bool:
    a, b = original.lstat(), copy.lstat()
    if a.st_mode != b.st_mode or abs(a.st_mtime - b.st_mtime) > 0.001:
        return False
    return stat.S_ISDIR(a.st_mode) or original.read_bytes() == copy.read_bytes()


def remove_originals(archive: Path, found: dict[str, list[str]]) -> tuple[int, list[str]]:
    """Remove the files of the records that the archive holds. Returns the bytes freed on disk, and what to tell."""
    todo = sorted(ids_in(archive) & set(found))
    freed, notes = 0, []
    with view() as base:
        copies = base / "nono"
        unpack(archive, copies, set(todo).__contains__)
        digests = ledger_digests(copies)
        # Any record with metadata makes nono check the chain of the ledger, once; without a ledger, it then checks a record alone
        if (one := next((r for r in todo if r in digests), None)) and not chain_holds(one, base):
            notes.append("the chain of the ledger does not verify: see nono-audit.py verify")
        (copies / "audit/ledger.ndjson").unlink(missing_ok=True)

        def proven(record: str) -> str | None:
            """None when the originals can go, else why not."""
            for m in found[record]:
                if not (copies / m).exists() or not same(STATE / m, copies / m):
                    return f"{m} differs from its copy in {archive}"
            if (STATE / "audit" / record).is_dir():
                reason = problem(record, base, digests)
                if reason:
                    if problem(record, None, digests) is None:
                        return f"nono verifies the original but not its copy in {archive}: {reason}"
                    notes.append(f"{record}: packed as it is, nono does not verify it: {reason}")
            return None

        with ThreadPoolExecutor(os.cpu_count()) as pool:
            reasons = list(pool.map(proven, todo))
        for record, reason in zip(todo, reasons, strict=True):
            if reason:
                notes.append(f"{record}: NOT packed, files left in place: {reason}")
                continue
            try:
                for m in found[record]:
                    size = (STATE / m).lstat().st_blocks * 512
                    if (STATE / m).is_dir():
                        (STATE / m).rmdir()
                    else:
                        (STATE / m).unlink()
                    freed += size
            except OSError as e:
                notes.append(f"{record}: NOT removed entirely, its copy is in {archive}: {e}")
    return freed, notes


def pack(min_age: float, dry_run: bool) -> int:
    if not (STATE / "audit").is_dir():
        return 0
    if not dry_run:
        PACKED.mkdir(mode=0o700, exist_ok=True)
    lock = os.open(STATE / "audit" if dry_run else PACKED, os.O_RDONLY)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        raise die("another pack is running") from None
    found, failed = records(), False

    def settle(archive: Path) -> None:
        nonlocal failed
        count = count_records(ids_in(archive) & set(found))
        freed, notes = remove_originals(archive, found)
        failed |= any("NOT" in n for n in notes)
        print(f"{archive.name}: {count} records, {freed / 2**20:.1f} MiB on disk now take {archive.stat().st_size / 2**20:.1f} MiB", flush=True)
        for n in notes:
            print(f"  {n}", flush=True)

    # What an interrupted run has packed but not removed
    already: set[str] = set()
    for archive in archives():
        if again := ids_in(archive) & set(found):
            already |= again
            if dry_run:
                print(f"{archive.name}: {count_records(again)} records to remove, already packed")
            else:
                settle(archive)
    days: dict[str, list[str]] = defaultdict(list)
    for record, members in found.items():
        if record not in already and finished(record, members, time.time() - min_age * 3600):
            days[day_of(record, members)].append(record)
    for day, chosen in sorted(days.items()):
        if dry_run:
            print(f"{day}: {count_records(chosen)} records to pack")
            continue
        n = 1
        while (archive := PACKED / f"{day}{f'.{n}' if n > 1 else ''}{SUFFIX}").exists():
            n += 1
        build(archive, [m for r in chosen for m in found[r]])
        settle(archive)
    return int(failed)


# --- list, show, verify, restore ---

def list_all(args: list[str]) -> int:
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--today", action="store_true")
    parser.add_argument("--since")
    parser.add_argument("--until")
    dates, _ = parser.parse_known_args(args)
    since = max(dates.since or "", time.strftime("%Y-%m-%d", time.gmtime()) if dates.today else "")
    with view() as base:
        for archive in archives():
            if since <= archive.name[:10] <= (dates.until or "9999"):
                unpack(archive, base / "nono", lambda _: True, only_metadata=True)
        for e in os.scandir(STATE / "audit") if (STATE / "audit").is_dir() else ():
            if e.is_dir() and not (base / "nono/audit" / e.name).exists():
                (base / "nono/audit" / e.name).symlink_to(e.path)
        return nono_audit(["list", *args], base).returncode


def one(command: str, args: list[str]) -> int:
    packed = [(a, r) for r in args if not r.startswith("-") and not (STATE / "audit" / r).exists() for a in archives() if r in ids_in(a)]
    if not packed:
        return nono_audit([command, *args], None).returncode
    with view() as base:
        for archive, record in packed:
            unpack(archive, base / "nono", record.__eq__)
        return nono_audit([command, *args], base).returncode


def restore(directory: Path, wanted: list[str]) -> int:
    missing = set(wanted).difference(*(ids_in(a) for a in archives()))
    if missing:
        raise die(f"not packed: {', '.join(sorted(missing))}")
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    new_state(directory / "nono")
    for archive in archives():
        if not wanted or ids_in(archive) & set(wanted):
            unpack(archive, directory / "nono", lambda r: not wanted or r in wanted)
    return 0


def main() -> int:
    os.umask(0o077)
    if len(sys.argv) > 1 and sys.argv[1] in ("list", "show", "verify"):  # their options are nono's
        command, args = sys.argv[1], sys.argv[2:]
        if {"-h", "--help"} & set(args):
            return nono_audit([command, *args], None).returncode
        return list_all(args) if command == "list" else one(command, args)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter, usage=argparse.SUPPRESS)
    sub = parser.add_subparsers(dest="command", required=True, metavar="COMMAND", help=argparse.SUPPRESS)
    p = sub.add_parser("pack")
    p.add_argument("--min-age", type=float, default=1, metavar="HOURS")
    p.add_argument("--dry-run", action="store_true")
    r = sub.add_parser("restore")
    r.add_argument("directory", type=Path)
    r.add_argument("ids", nargs="*", metavar="ID")
    a = parser.parse_args()
    return pack(a.min_age, a.dry_run) if a.command == "pack" else restore(a.directory.absolute(), a.ids)


if __name__ == "__main__":
    sys.exit(main())
