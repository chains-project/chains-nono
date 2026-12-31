# What the profile leaves open

It prevents accidents; it does not contain a hostile session. The first eight are surfaces of the [probe](../evidence/probe.txt).

- `any-host`: every website, through nono's proxy, so a session can send out what it reads. `--host` limits it to the hosts that you name
- `agent-logins`: the logins and transcripts of Claude Code and Codex: they need them
- `git-settings`: `.git/config` and the hooks of the project. They name programs that run when you use git there outside the sandbox, even
  `git status`
- `process-arguments`: the arguments of all processes, secrets included, in `/proc`
- `chmod-elsewhere`: `chmod`, `utime` and `setxattr` on your files outside the directories mounted read only: Landlock does not cover them
- `shared-tmp`: the files that other programs keep in `/tmp`
- `user-namespaces`: creating one, without privileges in it. It helps kernel exploits
- `userfaultfd`: the same

The project itself is another way out: a session writes its scripts, tests and build files, which act when you run them outside.
For git, see [findings.md](findings.md#git-settings-written-in-a-session-run-programs-outside).
