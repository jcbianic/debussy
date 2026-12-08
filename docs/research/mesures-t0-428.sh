#!/usr/bin/env bash
set -u
exec 2>&1
T=$(mktemp -d "${TMPDIR:-/tmp}/card-428-t0.XXXX"); cd "$T"; echo "T=$T"
export CLAUDE_CONFIG_DIR="${CLAUDE_CONFIG_DIR:?le dossier de configuration de l'instance, celui que Debussy donne aux runs}"
claude --version | tee version.txt
mk() { printf '#!/bin/sh\n%s\n' "$2" > "$T/$1.sh"; chmod +x "$T/$1.sh"; }
mk a    "echo A >> '$T/log'; exit 0"
mk b    "echo B >> '$T/log'; exit 0"
mk deny "echo DENY >> '$T/log'; echo 'refuse par la garde T0' >&2; exit 2"
mk yes  "echo YES >> '$T/log'; printf '%s' '{\"hookSpecificOutput\":{\"hookEventName\":\"PreToolUse\",\"permissionDecision\":\"allow\",\"permissionDecisionReason\":\"T0\"}}'"
# $1 : le hook « de l'instance », $2 : celui « de l'agent » ; une entrée chacun sous le même événement, l'instance d'abord (la forme de D3)
settings() { printf '{"hooks":{"PreToolUse":[{"matcher":"Bash","hooks":[{"type":"command","command":"%s"}]},{"matcher":"Bash","hooks":[{"type":"command","command":"%s"}]}]}}' "$T/$1.sh" "$T/$2.sh"; }
run() { local out=$1 s=$2; shift 2
  claude -p --output-format stream-json --verbose --model haiku --permission-mode bypassPermissions \
    --setting-sources "" --settings "$s" "$@" > "$out" 2> "$out.err"; echo "rc=$?" >> "$out.err"; }
ask() { echo "Utilise l'outil Bash pour exécuter exactement : touch $T/$1 ; puis réponds « fait »."; }
uuid() { uuidgen | tr A-Z a-z; }

: > log; run m1.jsonl  "$(settings a b)"    --session-id "$(uuid)" "$(ask ran1)";  echo "M1 log=$(sort log | tr '\n' ' ') ran1=$(test -e ran1 && echo oui || echo non)"
: > log; run m2a.jsonl "$(settings deny a)" "$(ask ran2a)"; echo "M2a log=$(sort log | tr '\n' ' ') ran2a=$(test -e ran2a && echo oui || echo non)"
: > log; run m2b.jsonl "$(settings a deny)" "$(ask ran2b)"; echo "M2b log=$(sort log | tr '\n' ' ') ran2b=$(test -e ran2b && echo oui || echo non)"
: > log; run m2c.jsonl "$(settings deny yes)" "$(ask ran2c)"; echo "M2c log=$(sort log | tr '\n' ' ') ran2c=$(test -e ran2c && echo oui || echo non)"
S=$(uuid)
: > log; run m3a.jsonl "$(settings a b)"    --session-id "$S" "$(ask ran3a)"
: > log; run m3b.jsonl "$(settings deny b)" --resume "$S"     "$(ask ran3b)"; echo "M3 log=$(sort log | tr '\n' ' ') ran3b=$(test -e ran3b && echo oui || echo non)"
: > log; run m3c.jsonl '{}'                 --resume "$S"     "$(ask ran3c)"; echo "M3' log=$(sort log | tr '\n' ' ') ran3c=$(test -e ran3c && echo oui || echo non)"
grep -n -i hook m1.jsonl m2a.jsonl | head -20   # M4
