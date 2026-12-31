# What was not tested

- **`input-hid`, `tpm`, `kernel-log`**: the [probe](../evidence/probe.txt) calls them `unknown`: in the VM they could not be reached outside the sandbox either.
- **What is not in the VM**: the probe tries only the files, sockets and devices that exist there. A camera, a phone and most password managers do not.
- **`process-memory`**: closed for the witness process of the probe only. Ubuntu also refuses it to most programs by itself.
- **`utime` and `setxattr`** on the directories mounted read only: the probe tries `chmod`.
- **A whole working session** of Claude Code or Codex with this launcher: the profile comes from one in daily use, but the launcher was tried only with
  single commands: compiling, committing, `npx`, a terminal, a Python process pool, a list of hosts.
- **Other systems** than Ubuntu 26.04 on x86-64.
