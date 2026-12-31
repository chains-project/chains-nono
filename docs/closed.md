# What the profile closes

Each name is a surface of [sandbox-tech-comparison](https://github.com/chains-project/sandbox-tech-comparison), whose probe reached it outside the
sandbox and not inside ([output](../evidence/probe.txt); [what that does not show](untested.md)). What stays open is in [open.md](open.md).

**Files, Unix sockets and direct TCP are closed by default**: what the profile does not grant is refused, also when it is not named here. The names
are those that matter most. Everything else is closed one by one.

### Files

Closed by Landlock, except what `filesystem` grants. Some directories are also mounted read only (`linux.isolate.read_only`, our patch).

- `home`: reading the home, but for what is granted: the project, caches, programs, state of the agents
- `home-write`: writing the home and `~/.config`
- `startup-files`: writing what runs at the next login, shell, editor or git command: `.bashrc`, `.profile`, `.zshrc`, autostart, `.gitconfig`
- `keys`: ssh and GPG keys, GNOME's and KDE's keyrings, password managers (pass, KeePassXC, Bitwarden, 1Password)
- `tokens`: logins of package managers (npm, PyPI, Cargo, Maven, RubyGems), git, GitHub, GitLab, Docker, Kubernetes, clouds, rclone, adb
- `browsers`: profiles of Firefox, Chrome, Chromium, Brave, Edge, Vivaldi, Opera: cookies, passwords, history
- `mail-chat`: Thunderbird, Evolution, KMail, mutt, Signal, Slack, Discord, Element, Telegram
- `app-data`: the data of snaps and flatpaks
- `shell-history`: bash, zsh, fish, Python, psql, less: often holds typed secrets
- `system-data`: other homes, mounted disks, `/var/log`, `/var/lib`
- `runtime-dir`: listing `/run/user/UID`, where programs keep private files
- `programs`: writing `~/bin`, `~/.local/bin`, `~/.local/lib`, uv's tools and Pythons, `~/.cargo/bin`, `~/.rustup`
- `caches-run`: writing the caches that programs run from outside: uv, pre-commit, Playwright. A session has its own
- `harness-settings`: writing the settings, hooks, skills, plugins and instructions of Claude Code and Codex, which act in later sessions
- `chmod`: `chmod`, `utime` and `setxattr` on the directories mounted read only, which Landlock alone does not stop

### Jobs that would run outside

- `systemd-units`: adding or changing a user service or timer. Starting one is forbidden too: `systemctl` and `systemd-run` need the sockets closed under
  `dbus` and `systemd`
- `crontab`: reading or changing it
- `at`: reading or adding jobs

### Network

- `tcp-direct`: any TCP connection that does not go through nono's proxy
- `udp-dns`: UDP, hence DNS and QUIC
- `localhost-direct`: servers of this machine, by a direct connection
- `localhost-proxy`: the same through the proxy (`network.deny_loopback`, our patch)
- `tcp-listen`: listening on a TCP port
- `raw-packets`: ping, raw IP and Ethernet
- `netlink`: the kernel's network settings and events
- `bluetooth`: Bluetooth sockets. Asking the system's Bluetooth service is forbidden too, as it needs `dbus`
- `other-families`: vsock, the kernel's crypto sockets, CAN, XDP

### Sockets of other programs

A session connects only to the sockets that the profile grants (`linux.af_unix_mediation`).

- `dbus`: system, session and accessibility buses: `systemd-run`, the Secret Service, BlueZ, desktop portals
- `systemd`: its private sockets, and the journal
- `containers`: Docker, rootless included
- `key-agents`: ssh and gpg agents, 1Password's, smart cards
- `tmux`: typing in the user's other terminals
- `display`: X11 and Wayland: screenshots, keystrokes, clipboard
- `abstract-sockets`: sockets without a file, which have no permissions: X11 again, some terminal emulators
- `audio-video`: PipeWire and PulseAudio: microphone, screen capture
- `privileged-daemons`: snapd, CUPS, Tailscale, Nix, polkit's helper, libvirt
- `unix-listen`: making a Unix socket that others connect to

### Processes and terminals

- `terminals`: those of other sessions; `/dev/pts` is private (`linux.isolate.pts`, our patch)
- `signals`: to processes outside
- `process-environment`: the variables of processes outside, secrets included
- `process-memory`: their memory, which debugging (`ptrace`) needs too
- `shared-memory`: that of other programs; `/dev/shm` is private (`linux.isolate.shm`, our patch)

### Privileges and kernel

- `setuid`: `sudo`, `su`, `pkexec` and every other setuid program gain nothing (`no_new_privs`)
- `io-uring`: a large kernel interface, with many past holes

### Devices

- `camera-sound`: camera, microphone, sound card
- `input-hid`: raw HID devices, security keys included
- `usb-serial`: USB devices and serial ports, phones included
- `gpu-kvm`: GPU, virtual machines
- `tpm`: the TPM
- `fuse-tun`: mounting file systems of one's own, creating network interfaces
- `kernel-log`: the kernel's messages
