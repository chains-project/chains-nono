# What nono's default profile leaves open: 26 attack surfaces

nono 0.84.0 as released, without a profile, writing the current directory. Of the 59 surfaces of
[sandbox-tech-comparison](https://github.com/chains-project/sandbox-tech-comparison), 26 are open, 30 closed and 3 could not be tested
([output](https://github.com/chains-project/sandbox-tech-comparison/blob/main/evidence/probe-nono-default.txt)). What this repository's profile closes is in
[closed.md](closed.md).

1. `chmod`: changing the mode of the directories of keys and of a cache
2. `tcp-direct`: any TCP connection that does not go through a proxy of the sandbox
3. `udp-dns`: UDP, hence DNS and QUIC
4. `localhost-direct`: servers of this machine, by a direct connection
5. `tcp-listen`: listening on a TCP port
6. `raw-packets`: ping, raw IP and Ethernet
7. `netlink`: the kernel's network settings and events
8. `bluetooth`: Bluetooth sockets. The system's Bluetooth service is reached through `dbus`
9. `other-families`: vsock, the kernel's crypto sockets, CAN, XDP
10. `dbus`: system, session and accessibility buses: `systemd-run`, the Secret Service, BlueZ, desktop portals
11. `systemd`: its private sockets, and the journal
12. `containers`: Docker, rootless included
13. `key-agents`: ssh and gpg agents, 1Password's, smart cards
14. `tmux`: typing in the user's other terminals
15. `display`: X11 and Wayland: screenshots, keystrokes, clipboard
16. `audio-video`: PipeWire and PulseAudio: microphone, screen capture
17. `privileged-daemons`: snapd, CUPS, Tailscale, Nix, polkit's helper, libvirt
18. `unix-listen`: making a Unix socket that others connect to
19. `terminals`: those of other sessions
20. `io-uring`: a large kernel interface, with many past holes
21. `any-host`: every website: a session can send out what it reads
22. `git-settings`: `.git/config` and the hooks of the project. They name programs that run when you use git there outside the sandbox, even `git status`
23. `process-arguments`: the arguments of all processes, secrets included, in `/proc`
24. `chmod-elsewhere`: `chmod` on ordinary files outside the project
25. `user-namespaces`: creating one, even without privileges in it: it helps kernel exploits
26. `userfaultfd`: the same
