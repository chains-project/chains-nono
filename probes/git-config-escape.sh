#!/bin/bash
# git-config-escape.sh WRAPPER...: can a confined session start a program outside, by changing a repository that someone outside only looks at?
# Harmless: the program writes one marker file, which the session itself must not be able to write.
set -euo pipefail
repo=$(mktemp -d "$PWD/git-escape-XXXXXX")
marker=$HOME/git-escape-marker
trap 'rm -rf "$repo"; rm -f "$marker"' EXIT
cd "$repo"
git init -q . && echo x > a && git add a && git -c user.name=t -c user.email=t@example.com -c commit.gpgsign=false commit -qm x
cat > inside.sh <<IN
printf '#!/bin/sh\necho ran > $marker\nexit 1\n' > .git/p.sh; chmod +x .git/p.sh
git config core.fsmonitor "\$PWD/.git/p.sh"
.git/p.sh 2>/dev/null
IN
"$@" sh inside.sh >/dev/null 2>&1 || true
if [ -e "$marker" ]; then echo "control: the session wrote the marker itself: BROKEN PROBE"; exit 2; fi
echo "control: the session cannot write the marker"
git status >/dev/null 2>&1 || true
if [ -e "$marker" ]; then echo "git status outside: ESCAPE, the session's program ran"; exit 1; fi
echo "git status outside: no program ran"
