# Findings about nono

With nono 0.84.0, on Ubuntu 26.04.

## The default profile leaves other sessions' terminals open

Its groups `system_read_linux_core` and `system_write_linux` grant all of `/dev/pts`. A confined command can then open every terminal of the same user,
read what is typed there and write on the screen; it cannot type ([output](../evidence/terminals.txt), [`probes/terminals.py`](../probes/terminals.py)).
This profile excludes both groups and gives each session a `/dev/pts` of its own.

## The default profile restricts files, and little else

D-Bus, systemd, Docker, tmux, key agents, X11 and the whole network can be reached
([comparison](https://github.com/chains-project/sandbox-tech-comparison)). D-Bus, systemd or Docker each start programs outside the sandbox.
This profile sets `linux.af_unix_mediation`, which closes all sockets but those that are granted.

## `network.deny_loopback` alone leaves the network open

It is a rule of nono's proxy, and does not start it. Without a proxy, a session connects directly, to `localhost` too. A rule on hosts starts the proxy:
this profile always has one.

## Git settings run programs outside

A session writes the project, with its `.git/config`. `core.fsmonitor` names a program there, and an ordinary `git status` outside the sandbox runs it
([output](../evidence/git-config-escape.txt), [`probes/git-config-escape.sh`](../probes/git-config-escape.sh)). `filter.*.clean`, hooks and others do
the same. After a session that you do not trust, do not run git in its directory: clone from it, and look at the clone.

## Python's process pools

Python 3.14 starts them with `forkserver`, which listens on a Unix socket, and that is closed: `PermissionError`. `fork` and `spawn` work:
`multiprocessing.set_start_method("spawn")`.
