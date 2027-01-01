# chains-nono

Run a coding agent (Claude Code, Codex, or any command) in a [nono](https://github.com/nolabs-ai/nono):
- default Nono profile: [26 attack surfaces](docs/nono-default-open.md) open
- chains-nono: [48 attack surfaces](docs/closed.md) closed

```bash
cd my-project
chains-nono.py -- claude                          # writes this directory, reads the system, contacts any host
chains-nono.py --host api.anthropic.com -- claude # contacts only this host
chains-nono.py --print                            # the nono profile, as JSON
```

The whole agent is confined, with its hooks and file tools, not only the commands that it runs. **It prevents accidents; it does not contain a hostile
session**: read [open.md](docs/open.md).

First, [build and install the patched nono](docs/build.md).

## What a session cannot do any more

See [closed.md](docs/closed.md).

## Keep the audit records, in less space

nono keeps a record of each command that it confines, as five small files that it never removes. [`nono-audit.py`](nono-audit.py) packs the finished ones into one
compressed archive per day, and nono still lists, shows and verifies them through it:

```bash
nono-audit.py pack          # run it every day; a file is removed only once its packed copy is compared and verified
nono-audit.py list --today  # as nono audit list, show and verify, packed records included
```

Why, and what it saves: [findings.md](docs/findings.md#the-audit-records-fill-the-disk).

## Documents

- [open.md](docs/open.md): the attack surfaces that the profile leaves open
- [untested.md](docs/untested.md): what we did not test
- [findings.md](docs/findings.md): what we learned about nono
- [build.md](docs/build.md): our patches, and how to build and install nono
- [evidence/](evidence/): raw outputs of [probes/](probes/) and of the probe of sandbox-tech-comparison

