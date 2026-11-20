# Les étapes de test du board `debussy` : le `[[test]]` à poser

Carte 23, tranche 9 (ADR 0052, D7). Ce texte est **à copier** dans le fichier du board du dépôt Debussy de l'instance (`boards/<id>.toml`) : le core ne
pose rien dans une instance. Sans ces lignes, `debussy test` d'une session du board lance les étapes par défaut de Debussy
(`checkout.default_steps`), qui sont les mêmes quand le dépôt testé est un checkout de Debussy : **un board qui testerait Debussy n'a donc pas à les
redéclarer** (un doublon dériverait). Elles servent à un board qui veut des étapes à lui (un sous-ensemble, un autre ordre), ou à vérifier ce que
`debussy test --list` doit dire.

```toml
[[test]]
id = "ruff"
run = "uv run ruff check"
cwd = "core"

[[test]]
id = "format"
run = "uv run ruff format --check"
cwd = "core"

[[test]]
id = "imports"
run = "uv run lint-imports"
cwd = "core"

[[test]]
id = "mypy"
run = "uv run mypy"
cwd = "core"
heavy = true

[[test]]
id = "pytest"
run = "uv run pytest -n auto --cov --junitxml=.venv/junit-pytest.xml"
cwd = "core"
heavy = true

[[test]]
id = "types"
run = "pnpm gen:gateway"
cwd = "core/console"

[[test]]
id = "lint"
run = "pnpm lint"
cwd = "core/console"

[[test]]
id = "test"
run = "pnpm test"
cwd = "core/console"

[[test]]
id = "typecheck"
run = "pnpm typecheck"
cwd = "core/console"
heavy = true

[[test]]
id = "e2e"
run = "pnpm e2e"
cwd = "core/console"
heavy = true
```

Légères : `ruff`, `format`, `imports`, `types` (les types de la passerelle, que les tests de la console importent), `lint`, `test` (un processus court chacune). Lourdes, donc une tâche de la file chacune : `mypy`, `pytest`,
`typecheck` (qui génère d'abord les types de la passerelle) et `e2e` (qui ouvre Chromium). Ce découpage est celui de `default_steps`.

Pour l'e2e, `pnpm e2e` lance le `debussy start` du checkout que nomme `DEBUSSY_HOME` : une session d'une instance l'a sur son propre clone, il faut le
poser sur le worktree testé. Vérifier ce que le board dit : `debussy test --board <id> --list`.

La voie rapide, `debussy test --fast`, n'existe que pour les étapes par défaut : les mêmes jusqu'à `test`, pytest lancé avec `-n auto -m "not slow"`
(sans les tests marqués lents ni le plancher de couverture), sans `typecheck`, `e2e` ni `report`, et sans mesure. Un board qui déclare son `[[test]]`
n'a pas de voie rapide : `--fast` lance toutes ses étapes et le dit.
