#!/usr/bin/env bash
# instance-request — an instance asks the engine for a change: one issue on
# the engine's repository, labelled as that instance's request (proposal
# 2026-10-06-d34, operating/instances.md § 1 « One way only »). Run from an
# instance's home; the only way anything goes back upstream: no push, no PR.
#   bin/instance-request --title "<t>" [--body-file <f>] [--scope core|module:<id>] [--card <id>]
#     Refused (exit 2) in the mother (no `upstream` remote: bin/instance-new
#     sets one in every instance), with an empty INSTANCE_NAME, or a scope that
#     is neither `core` (the default) nor a module of operating/modules.json.
#     Else, on ENGINE_REPO (guildery.conf): the labels `demande-instance` and
#     `instance:<name in lower case>` (gh label create --force), then
#     gh issue create, titled « [<Name>] <t> », both labels, its body the
#     text of --body-file, the scope, the card it comes from and the engine
#     commit the instance runs on (git merge-base HEAD upstream/main).
#     Prints the issue's URL; one instance.request event {instance, repo,
#     number, scope} in memory/log/events/<Paris day>.jsonl.
# The mother reads them: gh issue list -R <ENGINE_REPO> --label demande-instance
# Exit: 0 filed · 1 gh failed (labels or issue: nothing logged) · 2 usage or refused.
set -euo pipefail
here=$(dirname "$(readlink -f "$0")")
. "$here/../guildery.conf"
usage() {
  echo 'usage: bin/instance-request --title "<t>" [--body-file <f>] [--scope core|module:<id>] [--card <id>]' >&2
  exit 2
}
die() { echo "instance-request: $1" >&2; exit "${2:-1}"; }

title="" body_file="" scope="core" card=""
while [ $# -gt 0 ]; do
  case $1 in
    --title) title=${2:-}; shift 2 || usage ;;
    --body-file) body_file=${2:-}; shift 2 || usage ;;
    --scope) scope=${2:-}; shift 2 || usage ;;
    --card) card=${2:-}; shift 2 || usage ;;
    *) usage ;;
  esac
done
[ -n "$title" ] || usage
[ -z "$body_file" ] || [ -r "$body_file" ] || die "--body-file: $body_file is not readable" 2

g=(git -C "$GUILDERY_HOME")
"${g[@]}" remote get-url upstream >/dev/null 2>&1 \
  || die "no \`upstream\` remote: this is the mother, not an instance (operating/instances.md § 1)" 2
[ -n "${INSTANCE_NAME:-}" ] || die "INSTANCE_NAME is empty (\$INSTANCE_DIR/instance.conf)" 2
[ -n "${ENGINE_REPO:-}" ] || die "ENGINE_REPO is empty (guildery.conf)" 2
case $scope in
  core) ;;
  module:?*)
    jq -e --arg id "${scope#module:}" 'any(.modules[]; .id == $id)' "$GUILDERY_HOME/operating/modules.json" >/dev/null 2>&1 \
      || die "--scope $scope: not a module of operating/modules.json" 2 ;;
  *) die "--scope: core or module:<id> expected" 2 ;;
esac

label="instance:${INSTANCE_NAME,,}"
base=$("${g[@]}" merge-base HEAD upstream/main 2>/dev/null) || base="inconnu (pas de upstream/main : git fetch upstream)"
text=""
[ -z "$body_file" ] || text=$(cat "$body_file")
body="${text:+$text

---
}Demande de l'instance $INSTANCE_NAME (bin/instance-request).
- Portée : $scope
- Carte d'origine : ${card:-aucune}
- Moteur de l'instance : $base"

gh label create demande-instance -R "$ENGINE_REPO" --force --description "Demande d'une instance au moteur" >/dev/null \
  || die "gh label create demande-instance -R $ENGINE_REPO failed (can this gh write issues there?)"
gh label create "$label" -R "$ENGINE_REPO" --force --description "Demande de l'instance $INSTANCE_NAME" >/dev/null \
  || die "gh label create $label -R $ENGINE_REPO failed"
url=$(gh issue create -R "$ENGINE_REPO" --title "[$INSTANCE_NAME] $title" \
        --label demande-instance --label "$label" --body "$body") \
  || die "gh issue create -R $ENGINE_REPO failed (can this gh write issues there?)"
url=$(printf '%s\n' "$url" | tail -n 1)
echo "$url"

number=${url##*/}
[[ $number =~ ^[0-9]+$ ]] || number=null
mkdir -p "$GUILDERY_HOME/memory/log/events"
jq -nc --arg ts "$(TZ=Europe/Paris date +%FT%T%:z)" --arg instance "$INSTANCE_NAME" --arg repo "$ENGINE_REPO" \
  --argjson number "$number" --arg scope "$scope" \
  '{ts: $ts, kind: "instance.request", instance: $instance, repo: $repo, number: $number, scope: $scope}' \
  >> "$GUILDERY_HOME/memory/log/events/$(TZ=Europe/Paris date +%F).jsonl"
