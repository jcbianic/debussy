# Mesures T0, carte 428 : les hooks d'un agent avec le vrai `claude`

Mesuré le 2026-12-08 sur **Claude Code 2.1.339**, modèle haiku, avec `CLAUDE_CONFIG_DIR` de l'instance medicis, hors de tout dépôt.
Conditions de Debussy : `-p --output-format stream-json --verbose --permission-mode bypassPermissions --setting-sources "" --settings …`.

Commande : `CLAUDE_CONFIG_DIR=<dossier de l'instance> debussy run --detach -- bash docs/research/mesures-t0-428.sh` (le script du plan, T0 de `build-plan`, commité ici ; job 7004, 35 s). Dans le tableau, `settings a b` abrège l'appel du script : les deux hooks, l'instance d'abord.
Chaque cas pose deux hooks `PreToolUse` (matcher `Bash`), l'instance d'abord, l'agent ensuite, dans un seul `--settings`.
`a`/`b` : écrivent A/B dans `log`, sortie 0. `deny` : écrit DENY, message sur stderr, sortie 2. `yes` : écrit YES et répond `permissionDecision: allow`.

## Résultats

| Mesure | Commande (hooks instance, agent) | Sortie | Attendu | Verdict |
|---|---|---|---|---|
| M1 : deux sources dans un `--settings` | `--settings "$(settings a b)" --session-id <uuid>` | `log=A B`, `ran1=oui` | A et B, `ran1` existe | **OK** |
| M2a : refus instance, accord agent | `settings deny a` | `log=A DENY`, `ran2a=non` | `ran2a` absent, DENY | **OK** |
| M2b : accord instance, refus agent | `settings a deny` | `log=A DENY`, `ran2b=non` | `ran2b` absent | **OK** |
| M2c : refus instance, `allow` agent | `settings deny yes` | `log=DENY YES`, `ran2c=non` | `ran2c` absent | **OK** |
| M3 : `--resume` avec `--settings` repassé | `settings deny b --resume <uuid>` | `log=B DENY`, `ran3b=non` | `ran3b` absent, DENY et B | **OK** |
| M3' : `--resume` sans hooks (`'{}'`) | `--settings '{}' --resume <uuid>` | `log=` vide, `ran3c=oui` | observation | La session ne garde aucun hook : il faut les repasser à chaque run |

Les portes M1, M2a, M2b, M2c, M3 sont toutes vertes : T1 peut commencer.

## M4 : ce que le flux dit d'un hook

Dans `m2a.jsonl`, le refus apparaît comme un `tool_result` en erreur :
`PreToolUse:Bash hook error: [<chemin>/deny.sh]: refuse par la garde T0`, avec
`tool_result_meta: [{non_execution_kind: "permission-rule", refused_by: "hook", permission_decision: {decision: "reject", source: "hook", reason_type: "hook"}}]`.
Le message `stderr` du hook y figure. Le message final `result` porte aussi `permission_denials` (outil, `tool_use_id`, commande).

## Faits à reporter

- Les hooks de deux sources jointes dans un seul `--settings` (deux entrées sous le même événement) s'exécutent tous (M1) ; l'ordre n'est pas une priorité, tous tournent (le log montre les deux, triés).
- Un refus (exit 2) l'emporte, qu'il vienne de l'instance ou de l'agent (M2a, M2b) ; un `allow` de l'agent ne lève pas le refus de l'instance (M2c).
- Les hooks s'appliquent en `--resume` quand `--settings` est repassé (M3) ; sans lui, la reprise n'en a aucun (M3').
- À citer dans l'ADR 0118 et la docstring de `ClaudeLocal.translate` : « measured on Claude Code 2.1.339 ».
