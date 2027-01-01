# The nono that this profile needs

nono 0.84.0 with patches of ours, on the branch [`agent-fleet/0.84.0`](https://github.com/monperrus/nono/tree/agent-fleet/0.84.0) of a fork. The
released nono refuses this profile, because it does not know these options:

- `linux.isolate.read_only`: paths that stay read only inside a directory that the session writes. Proposed upstream:
  [#2492](https://github.com/nolabs-ai/nono/pull/2492)
- `linux.isolate.pts`: a `/dev/pts` of the session's own. Upstream, [#2494](https://github.com/nolabs-ai/nono/pull/2494) would stop granting the
  terminals of others by default
- `linux.isolate.shm`: a `/dev/shm` of its own, so that Python's `multiprocessing` works. Offered in [#1017](https://github.com/nolabs-ai/nono/issues/1017)
- `network.deny_loopback`: nono's proxy refuses to connect a session to the servers of your machine. Not proposed yet
- `command_policies.executable_trees`: [programs updated during a session](findings.md#with-command_policies-an-update-breaks-programs-in-open-sessions) still run. Not used by
  this profile, which does not need it. Asked for in [#2499](https://github.com/nolabs-ai/nono/issues/2499)

Build it with Rust 1.95 or later, and install it where only root writes, because AppArmor gives this path the right to create user namespaces:

```bash
git clone --branch agent-fleet/0.84.0 https://github.com/monperrus/nono && cd nono
cargo build --release --locked -p nono-cli
sudo install -D -o root -m 755 target/release/nono /usr/local/lib/chains-nono/nono
sudo install -m 644 ../chains-nono/apparmor-chains-nono /etc/apparmor.d/chains-nono
sudo apparmor_parser -r /etc/apparmor.d/chains-nono
```

To change the patches, test with `cargo test --locked -p nono-cli`, outside any sandbox. Where user namespaces are not available, the runtime tests of `linux.isolate` skip and
still say `ok`: run them in a privileged container there. The full build directory takes 8 GB.
