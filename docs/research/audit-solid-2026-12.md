# L'architecture de Debussy tient-elle les cinq principes SOLID ? Audit du 2026-12-14

Une note de recherche, pas une décision (carte 515). Base lue : `81548e43a` de `next`, plus les deux corrections de la carte
(T1 et T2 de la PR 1354). Tous les `fichier:ligne` ci-dessous se relisent sur cette base par `git grep -n` ou `wc -l`. Le code a été
lu, et seuls les deux tests des corrections ont été exécutés. Aucun jugement n'est porté sur ce qui n'a pas été lu.

**Réponse courte : globalement oui.** L'inversion des dépendances (D) et l'ouvert-fermé (O) tiennent aux coutures qui comptent. Le point
faible est la responsabilité unique (S) : trois services très gros, dont `Cards`. La séparation des interfaces (I) avait un défaut réel
côté extensions ; la substitution (L) avait un trou. La carte ferme ces deux-là.

## 1. Le verdict, principe par principe

| Principe | Verdict | Gravité | Preuves |
|---|---|---|---|
| **S** | Point faible | forte | `core/domain/debussy/card/service.py` : 3 287 lignes ; `agent/service.py` : 2 421 ; `board/service.py` : 2 088. `Cards.__init__` (`card/service.py:289`) prend 19 paramètres et construit lui-même les modules du dessous : `Worksites` (`:325`), `Artifacts` (`:339`), `Journal` (`:340`), `Pass` (`:343`), `Reading` (`:358`). Son INTERFACE épingle 114 noms et 70 verbes (`core/tests/test_architecture.py:707-710`). |
| **O** | Respecté aux coutures réelles | faible | Le harnais s'ajoute sans rien modifier (`AgentRunner`, `Traits`, `session/runner.py:140`). Les extensions s'ajoutent par point d'entrée. Deux écarts : le trio offered/preview/pull est réécrit pour les boards (§3), et `Cards` se modifie à chaque nouvelle sorte de ligne (`_kinds` `:374`, `_births` `:385`). |
| **L** | Peu d'héritage ; un trou, fermé | moyenne (avant) | Le contrat de runner était rejoué sur `fake`, `local` et `remote` seulement (`core/domain/tests/test_agent_runner_contract.py:184`, `params=["fake", "local", "remote"]`). `VibeLocal` (`session/vibe.py:87`) en était absent. Fermé par T1 (§2). |
| **I** | Ports clients exemplaires ; un défaut réel, fermé | forte dès qu'une extension est publiée | Ports clients : `GitHub` (`card/model.py:560`), `Board` (`card/board.py:153`). Une extension Python recevait tout `Debussy` sans part épinglée (docstring de `build.py`), alors que la console épingle la sienne (`core/console/app/interface.json`, 17 noms). Fermé par T2 (§2). |
| **D** | Point fort | — | `lint-imports` garde le domaine (`core/pyproject.toml:98-106`) ; les callables sont injectés par `build.py`. Écarts mineurs : `Cards` instancie ses modules du dessous (S, ci-dessus) et lit `os.environ` par défaut (`card/service.py:305`). |

## 2. Ce que la carte 515 a fermé

**LSP : `vibe` dans le contrat de runner (T1).** Un faux `vibe`, qui parle le flux de Vibe, joue tous les cas du contrat à côté de `fake`,
`local` et `remote` : 10 cas `[vibe]`, tous verts. Aucun défaut de `VibeLocal` n'est apparu. Deux écarts du harnais, que le test déclare sur
l'adaptateur et jamais dans un cas (docstring de `session/vibe_stream.py`) : Vibe ne dit ni son init ni le remplissage de son contexte, et
son résultat est son dernier message ; son flux ne porte aucune limite de débit (son quota passe par `account/vibe.py`).
`test_every_harness_wired_plays_the_contract` lit les harnais sur la brique câblée (`session.wire`) : un troisième harnais échoue tant
qu'il ne joue pas le contrat. C'est la garde de récidive : elle lit le nom du harnais, et ne voit pas un second adaptateur d'un harnais déjà nommé.
Le contrat est désormais paramétré par adaptateur (`trace` et `rate_limits` se déclarent sur chacun) : pour `vibe`, le cas des limites de
débit prouve une absence, et `usage=Usage()` redit ce que `TRAITS.unheld` (`session/vibe.py:72-83`) déclare (`relief`), sans test qui les lie.

**ISP : la part offerte aux extensions (T2).** `core/domain/debussy/interface.json` liste 24 noms : ce que les extensions du dépôt
(`usage`, `template`) importent du core, et les membres de `Debussy` qu'elles prennent, jusqu'au verbe. Trois tests la tiennent dans
`core/tests/test_architecture.py` : les extensions ne prennent rien hors de la liste, le core offre toujours chaque nom, et la garde
mord sur une source écrite exprès. La liste n'est pas exacte, c'est une promesse : un nom n'en sort que par un amendement de l'ADR 0057
(amendé par T2). Limite assumée, commentée dans la garde : un verbe appelé sur une classe importée ou par un alias n'est pas tracé (l'alias d'un module,
`import debussy.card as c`, compte le module pris).

## 3. Les dettes, rangées par valeur

1. **Sortir de `Cards` la tranche des artefacts, puis celle des naissances.** Valeur forte, coût élevé. Le découpage est déjà engagé
   (`cards.reads` `:393`, `servers` `:409`, `merges` `:419`, ADR 0097) : il s'agit de le poursuivre. À programmer après les piles qui
   touchent `card/service.py` (conflits probables). Carte à proposer.
2. **Un seul offered/preview/pull pour toutes les sortes de la bibliothèque.** Gravité faible. Les palettes et les styles passent déjà par
   le générique `Copied` (`instance/copied.py`, utilisé à `instance/service.py:366-389`). Seuls les boards réécrivent le trio
   (`board/service.py:326`, `:343`, `:348`). Carte à ouvrir quand une nouvelle sorte arrivera.
3. **Finir T7 à T10 de l'ADR 0104 (console).** Déjà planifié. `WIDE` porte 10 dettes de composants trop larges
   (`core/console/lint/debussy.mjs:204-209`). `useCardPage` (151 lignes) est un composable de page qui orchestre les lectures ; les
   régions de D3 restent à faire dans ces tickets.

## 4. Ce qui n'est pas une dette

`Harnesses` est typé sur la classe `Remote` (`session/harnesses.py:22`), et `Remote` n'a pas de `traits()`. Ce n'est pas un défaut LSP :
`Remote` n'est pas un `AgentRunner` et `Harnesses` ne le substitue à rien. Avec un seul adaptateur, pas de port (AGENTS.md : « a seam only
where two adapters exist »).

## 5. Hypothèses du cadrage, relues

Aucune ne reste sans être tranchée.

| Hypothèse du cadrage | Relue sur la base |
|---|---|
| INTERFACE de `card` : 114 noms, 70 verbes | vraie (`test_architecture.py:707-710`) |
| Le trio offered/preview/pull est dupliqué pour chaque sorte (`instance/service.py:366-386`, `board/service.py:326-348`) | **corrigée** : palettes et styles partagent déjà `Copied` ; seuls les boards réécrivent le trio |
| WIDE porte 10 dettes | vraie |
| `useCardPage` survit contre l'ADR 0104 D3 | reformulée : il existe, les régions de D3 restent à faire (§3) |
| `Remote` sans `traits()`, `Harnesses` typé sur `Remote` | vraie, et ce n'est pas une dette (§4) |
| Le port est à `card/model.py:566` | **corrigée** : `GitHub` est à `:560`, `Board` à `card/board.py:153` |
| `card/service.py` : 3 294 lignes | **corrigée** : 3 287 sur cette base (carte 513) |
