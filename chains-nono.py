#!/usr/bin/env python3
"""Run a coding agent inside nono with the `secure` profile: docs/closed.md says what it closes, docs/open.md what it leaves open.

    chains-nono.py [OPTIONS] -- COMMAND...     run COMMAND, confined; it writes the current directory
    chains-nono.py [OPTIONS] --print           print the nono profile, as JSON

    --write DIR      another directory that it may write
    --read DIR       another directory that it may read
    --host HOST      contact only the hosts named this way; without this option, any host

The profile lists what exists on this machine, because nono starts nothing when a path is missing. nono: the build of docs/build.md, at
/usr/local/lib/chains-nono/nono or $NONO.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

HOME = Path.home()
NONO = os.environ.get("NONO", "/usr/local/lib/chains-nono/nono")
CACHE = HOME / ".cache" / "chains-nono"
# The state that an agent writes, and in it what decides what later sessions run or are told: that is read only. A missing directory is
# created, because the session could create it
AGENTS = {
    ".claude": (("hooks", "skills", "plugins", "commands", "agents", "rules", "output-styles", "workflows", "routines"),
                ("settings.json", "CLAUDE.md")),
    ".codex": (("hooks", "rules", "skills", "plugins", "packages"), ("config.toml", "hooks.json", "AGENTS.md")),
}
# Read only for two reasons. Programs run from some of them outside the sandbox. And Landlock does not stop chmod, utime and setxattr on files
# that it closes; a read-only mount does
READ_ONLY = (".ssh", ".gnupg", ".password-store", ".local/share/keyrings", ".local/share/kwalletd", ".config/systemd/user", "bin", ".local/bin", ".local/lib",
             ".local/share/uv/tools", ".local/share/uv/python", ".cargo/bin", ".cache/uv", ".cache/pre-commit", ".cache/ms-playwright")
# So a session has caches of its own
OWN_CACHES = {"UV_CACHE_DIR": "uv", "UV_TOOL_DIR": "uv-tools", "PRE_COMMIT_HOME": "pre-commit", "npm_config_cache": "npm", "CARGO_HOME": "cargo"}
DEVICES = ("/dev/null", "/dev/zero", "/dev/full", "/dev/tty")


def existing(*paths: str | Path) -> list[str]:
    return [str(p) for p in paths if Path(p).exists()]


def run_dirs() -> list[str]:
    """The directories of /run but `user`, where programs keep private files of the user. Sockets need a grant of their own."""
    return sorted(str(p) for p in Path("/run").iterdir()
                  if p.name != "user" and p.is_dir() and not p.is_symlink() and os.access(p, os.R_OK | os.X_OK))


def protected() -> list[str]:
    paths = [HOME / d for d in READ_ONLY]
    for state, (dirs, files) in AGENTS.items():
        if (HOME / state).is_dir():
            for d in dirs:
                (HOME / state / d).mkdir(mode=0o700, exist_ok=True)
            paths += [HOME / state / name for name in (*dirs, *files)]
    return [p for p in existing(*paths) if not Path(p).is_symlink()]  # nono refuses a link, which the session could replace


def profile(read: list[Path], write: list[Path], hosts: list[str]) -> dict[str, Any]:
    # nono's proxy runs outside: without deny_loopback it would connect a session to the servers of this machine. That option starts no proxy by itself,
    # and without a proxy the whole network is open, directly: a rule on hosts starts it. The one refused here gives a cloud machine its credentials
    network: dict[str, Any] = {"deny_loopback": True, **({"allow_domain": hosts} if hosts else {"deny_domain": ["169.254.169.254"]})}
    return {
        "meta": {"name": "chains-nono-secure"},
        "groups": {
            "include": ["linux_sysfs_read", "linux_temp_read", "user_caches_linux", "user_tools", "node_runtime", "python_runtime", "rust_runtime",
                        "go_runtime", "git_config"],
            # the last two grant the terminals of every other session; what a session needs of them is below
            "exclude": ["dangerous_commands", "dangerous_commands_linux", "system_read_linux_core", "system_write_linux"]},
        "workdir": {"access": "readwrite"},
        "filesystem": {
            "read": [*existing("/usr", "/etc", "/proc", "/opt", "/bin", "/sbin", "/lib", "/lib64", "/var/cache/man", "/var/lib/texmf"),
                     *run_dirs(), *existing(HOME / "bin"), *map(str, read)],
            "read_file": existing(*DEVICES, "/dev/random", "/dev/urandom"),
            "write": existing("/tmp"),
            "write_file": existing(*DEVICES),
            # /dev/pts and /dev/shm are the session's own: linux.isolate below
            "allow": existing("/dev/pts", "/dev/shm", *(HOME / state for state in AGENTS), *write),
            "allow_file": existing("/dev/ptmx")},
        "linux": {"af_unix_mediation": "pathname", "isolate": {"read_only": protected(), "pts": True, "shm": True}},
        "network": network,
    }


def main() -> int:
    argv, command = sys.argv[1:], []
    if "--" in argv:
        at = argv.index("--")
        argv, command = argv[:at], argv[at + 1:]
    parser = argparse.ArgumentParser(description=(__doc__ or "").partition("\n")[0], usage="chains-nono.py [OPTIONS] (-- COMMAND... | --print)")
    parser.add_argument("--print", action="store_true", dest="show", help="print the nono profile, as JSON")
    parser.add_argument("--read", type=Path, action="append", default=[], metavar="DIR", help="another directory that it may read")
    parser.add_argument("--write", type=Path, action="append", default=[], metavar="DIR", help="another directory that it may write")
    parser.add_argument("--host", action="append", default=[], help="contact only the hosts named this way")
    args = parser.parse_args(argv)
    if not command and not args.show:
        parser.error("no COMMAND after --")
    for d in (*args.read, *args.write):
        if not d.is_dir():
            parser.error(f"{d} is not a directory")
    if HOME.is_relative_to(Path.cwd()):
        parser.error(f"the session could write all of {Path.cwd()}: start it in a project's directory")
    text = json.dumps(profile([d.resolve() for d in args.read], [d.resolve() for d in args.write], args.host), indent=1)
    if args.show:
        print(text)
        return 0
    if not os.access(NONO, os.X_OK):
        parser.error(f"no nono at {NONO}: docs/build.md")
    state = HOME / ".local" / "state" / "chains-nono"  # closed to sessions
    state.mkdir(mode=0o700, parents=True, exist_ok=True)
    for name in OWN_CACHES.values():
        (CACHE / name).mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", dir=state, suffix=".json") as f:
        f.write(text)
        f.flush()
        env = os.environ | {k: str(CACHE / name) for k, name in OWN_CACHES.items()}
        return subprocess.run([NONO, "run", "--silent", "--profile", f.name, "--allow-cwd", "--no-rollback", "--", *command], env=env, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
