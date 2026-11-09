#!/usr/bin/env python3
"""PROTOTYPE (throwaway): a stand-in for `claude -p` that plays a believable conversation, so the variants of the session's
conversation (`?variant=` on a session's page) are judged on real density: markdown answers (headings, lists, code, a table), words
said between the tool calls, a tool that fails, a run that fails. Each run plays the next script of RUNS (a counter in the runtime
folder). `claude auth …` answers logged in, as the e2e's fake does. Started by `pnpm prototype:chat`."""
import json
import os
import sys
import time
from pathlib import Path

if sys.argv[1:2] == ["auth"]:
    print(json.dumps({"loggedIn": True, "authMethod": "claude.ai", "apiProvider": "firstParty", "email": "jean@example.org", "subscriptionType": "max"}))
    sys.exit(0)

sys.stdin.read()
counter = Path(os.environ["DEBUSSY_RUNTIME"]) / "prototype-claude-runs"
n = int(counter.read_text()) if counter.exists() else 0
counter.write_text(str(n + 1))


def emit(event):
    print(json.dumps(event), flush=True)


ANSWER_1 = """## Diagnostic

La liste des cartes est triée par **identifiant** (`ORDER BY id`) dans `card/store.py`, et non par date de création. Les identifiants
étant des ULID, l'ordre coïncide *presque* toujours avec la date, sauf pour les cartes importées, dont l'ULID est tiré à l'import.

## Correctif proposé

1. Trier par `created_at DESC, id DESC` dans `Store.list` ;
2. ajouter un test qui importe deux cartes dans le désordre ;
3. laisser la console telle quelle : elle affiche l'ordre que la brique rend.

```sql
SELECT * FROM cards
WHERE board = ?
ORDER BY created_at DESC, id DESC
```

Rien ne change côté passerelle. Je l'applique si tu valides."""

ANSWER_2 = """C'est fait, en deux commits sur `fix/card-order` :

- `test: cards are listed newest first` : le test, rouge d'abord ;
- `fix: order cards by creation date` : la requête.

| Vérification | Résultat |
| --- | --- |
| `ruff`, `mypy` | ✓ |
| `pytest --cov` | ✓ 96,4 % |
| `pnpm test` | ✓ |

> `Store.list` est aussi appelé par la passe du tableau, qui n'a pas besoin d'ordre. Le tri y coûte peu : l'index sur `created_at`
> existe déjà.

Prochaine étape : ouvrir la PR contre `v5`."""

ANSWER_3 = """Je n'ai pas pu ouvrir la PR : `gh` n'est pas authentifié dans cet environnement (`gh auth status` répond *not logged in*).

Deux options :

- me donner un jeton (variable `GH_TOKEN`) ;
- passer par le connecteur GitHub, qui est déjà branché."""

ANSWER_4 = """PR ouverte par le connecteur GitHub : **jcbianic/debussy#251**, « Cartes : triées par date de création », contre `v5`.

La CI démarre ; je n'ai rien d'autre à faire tant qu'elle tourne."""

# A run: its steps in order (a say, or a tool: name, input, output, ok), then its answer and whether it failed.
RUNS = [
    {
        "steps": [
            ("say", "Je commence par lire le service des cartes et sa vue, pour voir où l'ordre se décide."),
            ("tool", "Read", {"file_path": "core/domain/debussy/card/service.py"}, "  1 \"\"\"service: the Card brick's interface…\n(212 lignes)", True),
            ("tool", "Read", {"file_path": "core/domain/debussy/card/views.py"}, "(148 lignes)", True),
            ("tool", "Grep", {"pattern": "ORDER BY", "path": "core/domain/debussy/card"}, "card/store.py:88:    ORDER BY id", True),
            ("say", "L'ordre vient de la requête du store : elle trie par `id`, pas par `created_at`. Je regarde les tests existants avant de toucher quoi que ce soit."),
            ("tool", "Bash", {"command": "uv run pytest domain/tests/test_cards.py -q"}, "............\n12 passed in 0.84s", True),
        ],
        "answer": ANSWER_1, "error": False, "cost": 0.21, "turns": 6,
    },
    {
        "steps": [
            ("say", "J'écris d'abord le test qui doit échouer."),
            ("tool", "Edit", {"file_path": "core/domain/tests/test_cards.py", "old_string": "def test_", "new_string": "def test_cards_are_listed_newest_first(world):\n    ...\n\ndef test_"}, "", True),
            ("tool", "Bash", {"command": "uv run pytest domain/tests/test_cards.py -q"}, "F............\nFAILED test_cards_are_listed_newest_first - AssertionError: ['b', 'a'] != ['a', 'b']\n1 failed, 12 passed in 0.91s", False),
            ("say", "Il échoue comme prévu. Je corrige la requête."),
            ("tool", "Edit", {"file_path": "core/domain/debussy/card/store.py", "old_string": "ORDER BY id", "new_string": "ORDER BY created_at DESC, id DESC"}, "", True),
            ("tool", "Bash", {"command": "uv run pytest domain/tests/test_cards.py -q"}, ".............\n13 passed in 0.88s", True),
            ("say", "Le test passe. Je lance toute la suite."),
            ("tool", "Bash", {"command": "uv run debussy test"}, "ruff check… ok\nruff format… ok\nlint-imports… ok\nmypy… ok\npytest --cov… 96.4 %\npnpm lint… ok\npnpm test… ok\npnpm typecheck… ok", True),
            ("tool", "Skill", {"skill": "pr", "args": ""}, "", True),
            ("tool", "Bash", {"command": "git commit -m 'fix: order cards by creation date'"}, "[fix/card-order 3f2a91c] fix: order cards by creation date\n 1 file changed, 1 insertion(+), 1 deletion(-)", True),
        ],
        "answer": ANSWER_2, "error": False, "cost": 0.64, "turns": 14,
    },
    {
        "steps": [
            ("say", "J'ouvre la PR avec `gh`."),
            ("tool", "Bash", {"command": "gh pr create --base v5 --fill"}, "To get started with GitHub CLI, please run:  gh auth login", False),
            ("tool", "Bash", {"command": "gh auth status"}, "You are not logged into any GitHub hosts.", False),
        ],
        "answer": ANSWER_3, "error": True, "cost": 0.05, "turns": 3,
    },
    {
        "steps": [
            ("say", "Je passe par le connecteur GitHub."),
            ("tool", "mcp__github__create_pull_request", {"owner": "jcbianic", "repo": "debussy", "base": "v5", "head": "fix/card-order"}, "{\"number\": 251}", True),
        ],
        "answer": ANSWER_4, "error": False, "cost": 0.08, "turns": 2,
    },
    {  # a run that goes on for a while: the page shows a run under way, and a message sent meanwhile waits for the next one
        "steps": [
            ("say", "Je relis le diff de la PR, fichier par fichier."),
            ("tool", "mcp__github__get_pull_request_files", {"owner": "jcbianic", "repo": "debussy", "pullNumber": 251}, "2 fichiers", True),
            ("say", "Le test couvre l'import dans le désordre ; je regarde s'il couvre aussi deux cartes créées à la même seconde."),
        ],
        "answer": "Relu : il manque le cas de deux cartes créées à la même seconde ; `id DESC` les départage, je l'ajoute au test.",
        "error": False, "cost": 0.12, "turns": 4, "wait": 1800,
    },
]
run = RUNS[min(n, len(RUNS) - 1)]
usage = {"input_tokens": 1000, "cache_read_input_tokens": 40_000 + 9_000 * n, "cache_creation_input_tokens": 0, "output_tokens": 500}
emit({"type": "system", "subtype": "init", "cwd": "/work", "model": "claude-opus-5-5", "permissionMode": "bypassPermissions",
      "tools": ["Read", "Grep", "Edit", "Bash", "Skill"], "mcp_servers": [{"name": "github", "status": "connected"}]})
for i, step in enumerate(run["steps"]):
    if step[0] == "say":
        emit({"type": "assistant", "message": {"usage": usage, "content": [{"type": "text", "text": step[1]}]}})
    else:
        _, name, given, output, ok = step
        emit({"type": "assistant", "message": {"usage": usage, "content": [{"type": "tool_use", "id": f"t{i}", "name": name, "input": given}]}})
        emit({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{i}", "content": output, "is_error": not ok}]}})
    time.sleep(0.3)
time.sleep(run.get("wait", 0))
emit({"type": "result", "total_cost_usd": run["cost"], "num_turns": run["turns"], "is_error": run["error"], "result": run["answer"],
      "modelUsage": {"claude-opus-5-5": {"contextWindow": 200000}}})
sys.exit(1 if run["error"] else 0)
