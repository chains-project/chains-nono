# What the profile closes: 48 attack surfaces

Each name is a surface of [sandbox-tech-comparison](https://github.com/chains-project/sandbox-tech-comparison), whose probe reached it outside the
sandbox and not inside ([output](../evidence/probe.txt); [what that does not show](untested.md)). What stays open is in [open.md](open.md).

**Files, Unix sockets and direct TCP are closed by default**: what the profile does not grant is refused, also when it is not named here. The names
are those that matter most. Everything else is closed one by one.

### Files

Closed by Landlock, except what `filesystem` grants. Some directories are also mounted read only (`linux.isolate.read_only`, our patch).

1. `home`: reading the home, but for what is granted: the project, caches, programs, state of the agents
2. `home-write`: writing the home and `~/.config`
3. `startup-files`: writing what runs at the next login, shell, editor or git command: `.bashrc`, `.profile`, `.zshrc`, autostart, `.gitconfig`
4. `keys`: ssh and GPG keys, GNOME's and KDE's keyrings, password managers (pass, KeePassXC, Bitwarden, 1Password)
5. `tokens`: logins of package managers (npm, PyPI, Cargo, Maven, RubyGems), git, GitHub, GitLab, Docker, Kubernetes, clouds, rclone, adb
6. `browsers`: profiles of Firefox, Chrome, Chromium, Brave, Edge, Vivaldi, Opera: cookies, passwords, history
7. `mail-chat`: Thunderbird, Evolution, KMail, mutt, Signal, Slack, Discord, Element, Telegram
8. `app-data`: the data of snaps and flatpaks
9. `shell-history`: bash, zsh, fish, Python, psql, less: often holds typed secrets
10. `system-data`: other homes, mounted disks, `/var/log`, `/var/lib`
11. `runtime-dir`: listing `/run/user/UID`, where programs keep private files
12. `programs`: writing `~/bin`, `~/.local/bin`, `~/.local/lib`, uv's tools and Pythons, `~/.cargo/bin`, `~/.rustup`
13. `caches-run`: writing the caches that programs run from outside: uv, pre-commit, Playwright. A session has its own
14. `harness-settings`: writing the settings, hooks, skills, plugins and instructions of Claude Code and Codex, which act in later sessions
15. `chmod`: `chmod`, `utime` and `setxattr` on the directories mounted read only, which Landlock alone does not stop

### Jobs that would run outside

16. `systemd-units`: adding or changing a user service or timer. Starting one is forbidden too: `systemctl` and `systemd-run` need the sockets closed under
    `dbus` and `systemd`
17. `crontab`: reading or changing it
18. `at`: reading or adding jobs

### Network

19. `tcp-direct`: any TCP connection that does not go through nono's proxy
20. `udp-dns`: UDP, hence DNS and QUIC
21. `localhost-direct`: servers of this machine, by a direct connection
22. `localhost-proxy`: the same through the proxy (`network.deny_loopback`, our patch)
23. `tcp-listen`: listening on a TCP port
24. `raw-packets`: ping, raw IP and Ethernet
25. `netlink`: the kernel's network settings and events
26. `bluetooth`: Bluetooth sockets. Asking the system's Bluetooth service is forbidden too, as it needs `dbus`
27. `other-families`: vsock, the kernel's crypto sockets, CAN, XDP

### Sockets of other programs

A session connects only to the sockets that the profile grants (`linux.af_unix_mediation`).

28. `dbus`: system, session and accessibility buses: `systemd-run`, the Secret Service, BlueZ, desktop portals
29. `systemd`: its private sockets, and the journal
30. `containers`: Docker, rootless included
31. `key-agents`: ssh and gpg agents, 1Password's, smart cards
32. `tmux`: typing in the user's other terminals
33. `display`: X11 and Wayland: screenshots, keystrokes, clipboard
34. `abstract-sockets`: sockets without a file, which have no permissions: X11 again, some terminal emulators
35. `audio-video`: PipeWire and PulseAudio: microphone, screen capture
36. `privileged-daemons`: snapd, CUPS, Tailscale, Nix, polkit's helper, libvirt
37. `unix-listen`: making a Unix socket that others connect to

### Processes and terminals

38. `terminals`: those of other sessions; `/dev/pts` is private (`linux.isolate.pts`, our patch)
39. `signals`: to processes outside
40. `process-environment`: the variables of processes outside, secrets included
41. `process-memory`: their memory, which debugging (`ptrace`) needs too
42. `shared-memory`: that of other programs; `/dev/shm` is private (`linux.isolate.shm`, our patch)

### Privileges and kernel

43. `setuid`: `sudo`, `su`, `pkexec` and every other setuid program gain nothing (`no_new_privs`)
44. `io-uring`: a large kernel interface, with many past holes

### Devices

45. `camera-sound`: camera, microphone, sound card
46. `usb-serial`: USB devices and serial ports, phones included
47. `gpu-kvm`: GPU, virtual machines
48. `fuse-tun`: mounting file systems of one's own, creating network interfaces
