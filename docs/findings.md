# Findings about nono

Measured on 2026-12-31 on Ubuntu 26.04, Linux 7.0, x86-64. "Default profile" is what nono 0.84.0, as released, uses when no profile is named; `--profile default`
names the same one.

## The default profile grants the terminals of your other sessions

**What is granted.** Two groups of the default profile, `system_read_linux_core` and `system_write_linux`, grant reading and writing in `/dev/pts`. That
directory holds the terminals of all sessions of the same user, those outside the sandbox included.

**What a confined command can do** in a terminal that has nothing to do with it:

- **Open it**: yes, every one that was listed ([output](../evidence/terminals.txt)).
- **Read what is typed there**: yes. A line that it reads never reaches the program that it was meant for. While `cat` was reading in the same terminal, the
  confined command got 108 and 104 of 200 typed lines in two runs ([output](../evidence/terminals-race.txt)). A password prompt is read the same way; we did
  not try it with `sudo` or `ssh`.
- **Write on its screen**: yes, so it can show a false prompt or send escape sequences ([output](../evidence/terminals.txt)).
- **Type into it**: no. The kernel refuses this (`TIOCSTI`), also outside the sandbox, because `dev.tty.legacy_tiocsti` is 0, the setting of Ubuntu 26.04. With 1, we did not test.

**What it is not.** nono enforces its policy correctly: the policy grants too much. nono's
[security policy](https://github.com/nolabs-ai/nono/blob/main/SECURITY.md) does not count what a policy grants as an escape.

**Upstream**, on 2026-12-31:

- [#261](https://github.com/nolabs-ai/nono/issues/261), public since March 2026, lists `/dev/pts` as too broad. The risk it names is typing into other
  terminals. It does not mention reading.
- Our [#2494](https://github.com/nolabs-ai/nono/pull/2494), open since 2026-12-25, removes `/dev/pts` from both groups. It says that every terminal can be opened, not that typed
  text can be read.
- `main` still grants `/dev/pts`.

**What to do.** Exclude both groups and grant their other paths one by one, as [`chains-nono.py`](../chains-nono.py) does. It also gives each session a `/dev/pts` of its own
(`linux.isolate.pts`, our patch), so that programs can still create terminals: there, the other terminals do not exist, and 0 of 200 lines were read.

## The default profile leaves D-Bus, systemd and Docker open

It closes the files of the home, but not the sockets in `/run`: the session bus, systemd's, Docker's and Podman's accept a connection from the sandbox. So do the
sockets of tmux, GPG's agent, X11 and PipeWire, and the network is not restricted
([output](https://github.com/chains-project/sandbox-tech-comparison/blob/main/evidence/probe-nono-default.txt)). We only connected to them. By their
design, systemd and Docker start programs for whoever may connect, outside the sandbox.

This profile sets `linux.af_unix_mediation` to `pathname`, an option of the released nono: only the sockets that are granted accept a connection.

## `network.deny_loopback` alone leaves the network open

This concerns our own patch. The option is a rule of nono's proxy, and does not start the proxy. In a profile without any other rule on the network, a session connected directly
to a server on `127.0.0.1` and to `1.1.1.1`. With a rule on hosts beside it, both were refused ([output](../evidence/deny-loopback.txt)). `chains-nono.py`
always writes such a rule.

## Git settings written in a session run programs outside

Not specific to nono: it holds for every sandbox that lets a session write `.git`. After a session changed them, git outside ran the session's
program in the three ways that we tried ([output](../evidence/git-settings.txt)):

- `core.fsmonitor` in `.git/config`: at `git status`
- `filter.NAME.clean` in `.git/config`, with a `.gitattributes`: at `git diff`
- a hook in `.git/hooks`: at `git checkout`

[`probes/git-config-escape.sh`](../probes/git-config-escape.sh) tries the first one with any sandbox. After a session that you do not trust, do not run git in its directory.

## Python's process pools

Python 3.14 starts them with `forkserver` on Linux, which listens on a Unix socket. This profile closes that: `PermissionError`. `fork` and `spawn` work
([output](../evidence/process-pool.txt)): `multiprocessing.set_start_method("spawn")`.
