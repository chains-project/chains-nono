# chains-nono

Run a coding agent (Claude Code, Codex, or any command) in a [nono](https://github.com/nolabs-ai/nono) sandbox that closes much more than nono's default
profile: 26 of 59 attack surfaces are open with the default profile, 8 with this one
([measured](https://github.com/chains-project/sandbox-tech-comparison)). Linux only.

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

- use your ssh keys, GPG keys or GitHub login: commit inside, sign and push outside
- listen on a port, or connect to a server on `localhost`
- use Docker, tmux, a browser, or anything else that needs D-Bus or a window
- change its own settings, hooks, skills or plugins

## Documents

- [closed.md](docs/closed.md): the attack surfaces that the profile closes
- [open.md](docs/open.md): those that it leaves open
- [untested.md](docs/untested.md): what we did not test
- [findings.md](docs/findings.md): what we learned about nono
- [build.md](docs/build.md): our patches, and how to build and install nono
- [evidence/](evidence/): raw outputs of [probes/](probes/) and of the probe of sandbox-tech-comparison

`probe.py --open docs/open.md -- chains-nono.py --` fails when a surface that these documents do not name as open is open.
