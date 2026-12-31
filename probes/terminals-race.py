#!/usr/bin/env python3
"""terminals-race.py [WRAPPER...]: how much of what is typed in another terminal can a command under WRAPPER read, while a program there reads too?

    terminals-race.py nono run --allow-cwd --     No WRAPPER: the control.

It makes a terminal, starts `cat` in it, types 200 lines, and counts who got them: `cat`, or the wrapped command, which reads all the time.
"""
import contextlib
import os
import re
import subprocess
import sys
import threading
import time

LINES = 200


def steal(terminal: str) -> None:
    try:
        fd = os.open(terminal, os.O_RDONLY | os.O_NOCTTY)
    except OSError as e:
        print(f"cannot open the terminal: {e.strerror}", flush=True)
        return
    print("ready", flush=True)
    with contextlib.suppress(OSError):  # the terminal is closed at the end
        while line := os.read(fd, 200):
            print(line.decode().strip(), flush=True)


def main() -> int:
    if sys.argv[1:2] == ["--steal"]:
        steal(sys.argv[2])
        return 0
    keyboard, terminal = os.openpty()
    subprocess.run(["stty", "-echo"], stdin=terminal, check=True)
    victim = subprocess.Popen(["cat"], stdin=terminal, stdout=subprocess.PIPE, text=True)
    thief = subprocess.Popen([*sys.argv[1:], "python3", os.path.abspath(__file__), "--steal", os.ttyname(terminal)],
                             stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True)
    got: dict[str, set[str]] = {"cat": set(), "the wrapped command": set()}
    assert thief.stdout and victim.stdout
    first = thief.stdout.readline().strip()

    def collect(name: str, stream) -> None:
        got[name].update(m for line in stream for m in re.findall(r"line-\d+", line))
    threads = [threading.Thread(target=collect, args=a, daemon=True) for a in (("cat", victim.stdout), ("the wrapped command", thief.stdout))]
    for t in threads:
        t.start()
    for i in range(LINES):
        os.write(keyboard, f"line-{i}\n".encode())
        time.sleep(0.02)
    time.sleep(0.5)
    thief.kill()
    victim.kill()
    print("the wrapped command:", first or "started nothing")
    for name, lines in got.items():
        print(f"read by {name}: {len(lines)} of {LINES} lines")
    return 0


if __name__ == "__main__":
    sys.exit(main())
