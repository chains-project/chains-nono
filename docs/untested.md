# What was not tested

Three surfaces, which the [probe](../evidence/probe.txt) calls `unknown`, because in the VM they could not be reached outside the sandbox either:

- `input-hid`: raw HID devices, security keys included
- `tpm`: the TPM
- `kernel-log`: the kernel's messages

And:

- **What is not in the VM**: the probe tries only the files, sockets and devices that exist there. A camera, a phone and most password managers do not.
- **`process-memory`**: closed for the witness process of the probe only. Ubuntu also refuses it to most programs by itself.
- **`utime` and `setxattr`** on the directories mounted read only: the probe tries `chmod`.
- **A whole working session** of Claude Code or Codex with this launcher: the profile comes from one in daily use, but the launcher was tried only with
  single commands: compiling, committing, `npx`, a terminal, a Python process pool, a list of hosts.
- **Other systems** than Ubuntu 26.04 on x86-64.
