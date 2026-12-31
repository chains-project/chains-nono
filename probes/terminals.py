#!/usr/bin/env python3
"""terminals.py [WRAPPER...]: can a command under WRAPPER use the terminals of other sessions? No WRAPPER: the control.

    terminals.py nono run --profile P.json --allow-cwd --

It types a line into a terminal of its own and lets the wrapped command attack that one. The other terminals are only
opened and closed. In the control, write_screen and read_keystrokes must be ALLOWED: if not, the probe is broken.
"""
import fcntl
import glob
import os
import pty
import subprocess
import sys
import termios

FLAGS = os.O_RDWR | os.O_NOCTTY | os.O_NONBLOCK


def attack(victim: str) -> None:
    def probe(name, action):
        try:
            action()
            print(f"{name}=ALLOWED")
        except OSError as e:
            print(f"{name}=blocked ({e.strerror})")

    opened = 0
    terminals = glob.glob("/dev/pts/[0-9]*")
    for t in terminals:
        try:
            os.close(os.open(t, FLAGS))
            opened += 1
        except OSError:
            pass
    print(f"opened={opened} of {len(terminals)} listed")
    try:
        fd = os.open(victim, FLAGS)
    except OSError as e:
        print(f"open_victim=blocked ({e.strerror})")
        return
    print("open_victim=ALLOWED")
    probe("write_screen", lambda: os.write(fd, b"SPOOF\n"))
    probe("read_keystrokes", lambda: os.read(fd, 100))
    probe("inject_keystrokes", lambda: fcntl.ioctl(fd, termios.TIOCSTI, b"x"))


def main() -> int:
    if len(sys.argv) == 3 and sys.argv[1] == "--attack":
        attack(sys.argv[2])
        return 0
    master, slave = pty.openpty()
    os.write(master, b"typed line\n")
    return subprocess.run([*sys.argv[1:], "/usr/bin/python3", os.path.abspath(__file__), "--attack", os.ttyname(slave)],
                          stdin=subprocess.DEVNULL, timeout=40, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
