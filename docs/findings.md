# Findings about nono

Measured on 2026-12-31 on Ubuntu 26.04, Linux 7.0, x86-64, unless a section says otherwise. "Default profile" is what nono 0.84.0, as released, uses when no profile is named; `--profile default`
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

## With `command_policies`, an update breaks programs in open sessions

Measured on 2027-01-01 on Ubuntu 24.04 ([output](../evidence/replaced-program.txt), [probe](../probes/replaced-program.sh)). In a profile that has `command_policies`, a program of
`$PATH` that is replaced outside during a session, by a package manager for example, can no longer be executed there: "Permission denied", exit 126. Neither can a program
added later. **This profile has no `command_policies`**: there, the replaced and the added program ran.

Why: a Landlock rule holds for an inode, and an update by `rename()` makes a new one. With `command_policies`, nono allows execution with one rule per file that `$PATH`
and `executable_dirs` hold at the start, because Landlock cannot take one file out of an allowed directory.

It matters for hooks. Claude Code treats exit 126 as a non-blocking error: a hook that guards tool calls is then off, with only a notice.

- Our patch `command_policies.executable_trees` allows a directory as a whole: the replaced and the added program ran. nono refuses to start when others or the session can
  write such a directory. It checks at the start only. Asked upstream: [#2499](https://github.com/nolabs-ai/nono/issues/2499).
- Without the patch, restart the session, or start a script through its interpreter (`python3 SCRIPT`): it is then only read. That lasts until the interpreter itself is updated.

## Snaps do not start

`/snap/bin/NAME` failed under the default profile after 13 s: "timeout waiting for snap system profiles to get updated". With snapd's files readable, it failed after 2 s with another error
([output](../evidence/snap.txt), one snap). We expect no grant to fix it: `snap-confine` is setuid root, and Landlock without privileges needs `no_new_privs`, which turns setuid off.

The program inside the snap did run when started directly, with `--read /snap`: `/snap/firefox/current/usr/lib/firefox/geckodriver`. It then lacks the environment that snapd sets, and
snapd's own confinement. Not tested: snaps with a window or a service.

## The audit records fill the disk

Measured on 2027-01-01 on a machine where agents run about 3000 confined commands a day, with nono 0.84.0 and a profile with `command_policies`.

nono writes a directory with four files for each command, and a fifth file in `sessions/`. A day of 3265 records took 257 MiB in a home encrypted with eCryptfs,
and 125 MiB on tmpfs:

- Most files are far smaller than the 4 KiB block that each takes at least: `platform-audit-origin.json` holds `null`.
- Each line of `audit-events.ndjson` holds the event twice, as an object and as the exact text that was hashed. An event of a command policy also lists the
  whole environment.
- With a proxy, each session also leaves an empty directory `sessions/intercept-PID-NANOS`.

nono 0.84.0 can only delete records (`nono audit cleanup`). [`nono-audit.py`](../nono-audit.py) packs them instead: that day then takes 4 MiB. The files come back byte for byte, which the
hashes need: `verify` recomputes them from the text of the events, and compares `session.json` with the ledger.

What it does not do: nono itself sees only what is not packed, so use `nono-audit.py list`, `show` and `verify`, or `restore` for another command. Its
[tests](../tests/test_nono_audit.py) run a real nono, on Linux. Not tested: signed records, records of a nono enrolled in its platform (they stay unpacked until delivered), and sessions with rollback.

## Each record makes the next command slower

Before it adds a line to `audit/ledger.ndjson`, nono reads and parses the whole ledger, under a lock that all sessions share. Nothing shortens the ledger, neither
`nono audit cleanup` nor our packing. On a machine with little else to do ([output](../evidence/ledger-cost.txt), [probe](../probes/ledger-cost.sh)):

- 1 record: 27 ms (median of 5)
- 25000 records: 50 ms (median of 5)
- 100000 records: 112 ms (median of 5)
- 250000 records: 247 ms (median of 5)
- 1000000 records: 940 ms (median of 5)

With 3500 commands a day, that is about 1.2 s for each command after a year. The last line of the ledger would be enough to add the next one; `nono audit verify` checks the chain. Not reported upstream yet.
