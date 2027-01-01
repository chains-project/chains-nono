#!/bin/bash
# replaced-program.sh NONO [trees]: does a session still execute a program of $PATH that is replaced, or added, outside while it runs?
# With `trees`, the directory is in command_policies.executable_trees, an option of our patched nono.
set -eu
nono=$1 trees=
d=$(mktemp -d "$HOME/replaced-program-XXXXXX")
trap 'rm -rf "$d"' EXIT
mkdir -m 755 "$d/bin" "$d/other" "$d/work"
[ "${2:-}" != trees ] || trees="\"executable_trees\": [\"$d/bin\"],"
program() { printf '#!/bin/sh\necho %s\n' "$2" > "$1.new"; chmod 755 "$1.new"; mv "$1.new" "$1"; }  # rename, as package managers do
program "$d/bin/tool" "version 1"
program "$d/other/guarded" x
cat > "$d/profile.json" <<J
{"meta": {"name": "replaced-program"}, "workdir": {"access": "readwrite"}, "filesystem": {"read": ["$d/bin"]},
 "command_policies": {$trees "commands": {"guarded": {"executable": "$d/other/guarded", "sandbox": {}}}}}
J
cd "$d/work"
( for _ in $(seq 100); do [ ! -e ready ] || break; sleep 0.1; done
  program "$d/bin/tool" "version 2"; program "$d/bin/added" "added"; : > updated ) &
PATH="$d/bin:$PATH" timeout 30 "$nono" run --silent --profile "$d/profile.json" --allow-cwd --no-rollback -- /bin/sh -c '
  tool; echo "before the update: exit $?"
  : > ready; until [ -e updated ]; do sleep 0.1; done
  tool; echo "after the update: exit $?"
  added; echo "program added: exit $?"' 2>&1 | sed "s#$d#DIR#g"
wait
