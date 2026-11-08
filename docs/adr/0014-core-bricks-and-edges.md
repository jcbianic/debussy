# ADR 0014 — `core/` rangé par ce qu'on y cherche : un domaine fait de briques, et trois bords (CLI, passerelle, console)

**Statut** : accepté (2026-11-08, le Directeur). Remplace la disposition de l'ADR 0011 D11 et de l'ADR 0013 (« `core/src/debussy/`
domain / service / repository / api ») ; les décisions de fond de 0011 à 0013 (le CLI, le registre, le module de session) restent.

Avant d'ajouter les briques Carte et Board, `core/` est rangé pour qu'on y retrouve ses petits et qu'une brique s'ajoute sans
toucher aux autres. Une **brique** (voir `docs/GLOSSARY.md`) est un morceau du domaine qui a ses mots, ses règles et sa mémoire :
Session aujourd'hui. Elle vit à quatre endroits, toujours les mêmes, et nulle part ailleurs :

    core/
      domain/   paquet `debussy` : les briques et leur noyau. Ni CLI ni HTTP (pydantic seulement).
        src/debussy/kernel/           ce que toutes partagent et qu'aucune ne possède : Caller, DomainError, horloge, Ledger SQLite, Settings
        src/debussy/<brique>/         model.py, gates.py (règles pures) · store.py, runner.py, fake.py (adaptateurs) · service.py · views.py
        src/debussy/build.py          la racine de composition : `Debussy` (les briques câblées), `init_ledgers`
      cli/      paquet `debussy-cli` : un nom par brique (`session.py`), `start.py`, `common.py` (codes de sortie)
      gateway/  paquet `debussy-gateway` : un routeur par brique (`session.py`), `app.py` (traduction des erreurs, passe)
      console/  Nuxt : la coque dans `app/`, une couche Nuxt par brique dans `layers/<brique>/`

Les trois paquets Python forment un workspace uv ; leurs dépendances déclarées portent le sens des flèches (le domaine n'a ni typer
ni fastapi). Les règles d'import sont des contrats d'import-linter (`[tool.importlinter]` dans `core/pyproject.toml`,
`uv run lint-imports`) ; `core/tests/test_architecture.py` vérifie qu'une brique est entière et couverte par ces contrats.

## Les décisions

**D1. Une brique est un module profond.** Son interface est son paquet (`debussy.session` : `Sessions`, les requêtes et les vues)
et ses refus (`DomainError`) ; le registre, les portes, le runner, le lot de messages et le roll-up sont derrière. Hors de la
brique (CLI, passerelle, autre brique, extension), on n'importe que le paquet, jamais ses fichiers ; seul `build.py` câble les
adaptateurs. Les tests passent par la même interface (`FakeAgent`, SQLite sur `:memory:`).

**D2. Les seams réels seulement.** `AgentRunner` a deux adaptateurs (`ClaudeLocal`, `FakeAgent`) : c'est un seam. Le registre n'en
a qu'un, SQLite, qu'un test fait tourner sur `:memory:` : pas de port. Une brique en appelle une autre par son interface (une Carte
fera `sessions.tell(...)`), jamais par sa table.

**D3. Un registre par brique.** Chaque brique a son fichier (`runtime/<brique>.sqlite`) et ses migrations ; la mécanique commune
(WAL, `user_version`, transactions, refus d'un fichier plus récent que le code) est `kernel.sqlite.Ledger`. Le schéma d'une brique
bouge sans toucher aux autres, et aucune transaction ne traverse deux briques. `debussy start` migre tous les registres
(`build.LEDGERS`).

**D4. Les refus ont trois genres, les bords les traduisent.** `DomainError(kind, code, why)` avec `kind` ∈ introuvable, invalide,
refusé. Le CLI en fait 1, 2, 3 (`common.EXIT`), la passerelle 404, 422, 409 (`app.STATUS`) : un seul endroit chacun. Le
service ne connaît plus de code de sortie.

**D5. Les bords sont minces.** Un verbe du CLI ou une route lit ses options, appelle la brique, rend sa vue. `Debussy.sweep()` est
la passe de toutes les briques ; la passerelle la lance toutes les 2 s.

**D6. La console : orchestrateurs et présentateurs, une couche par brique.** Dans `layers/<brique>/app/` : les pages sont les
**orchestrateurs** (seules à appeler des composables à effets : lecture, relecture, actes, navigation) ; `components/<brique>/`
sont des **présentateurs** (props en entrée, événements en sortie, aucun fetch) ; `composables/` sont les modules profonds de la
brique côté front (`useSession(key)` : la lecture relue, le brouillon, les actes) ; `utils/` le modèle pur, testé par `node --test`.
La coque (`app/`) porte le layout, la barre latérale, l'en-tête, les composants `base/` réutilisés par toutes les briques, et
**tout** le CSS (`app/assets/css/` : `theme/` pour les skins et les jetons, `components/` pour les classes) ; aucun `.vue` n'a de
`<style>`. La coque ne nomme une brique qu'à un endroit : le layout, racine de composition du front, qui liste leurs entrées de
navigation.

## Ajouter une brique (Carte, Board)

1. `core/domain/src/debussy/<brique>/` : `model.py` et ses règles d'abord (tests), puis `store.py` (un `Ledger`), `service.py`, `views.py`, `__init__.py` (l'interface).
2. `build.py` : son champ sur `Debussy`, sa ligne dans `build`, sa passe dans `sweep`, son registre dans `LEDGERS`.
3. `core/cli/src/debussy_cli/<brique>.py` et sa ligne `add_typer` dans `app.py`.
4. `core/gateway/src/debussy_gateway/<brique>.py` et sa ligne dans `app.ROUTERS`.
5. `core/console/layers/<brique>/` (pages, `components/<brique>/`, composables, utils) et son entrée de navigation dans le layout ; ses classes dans `app/assets/css/components/<brique>.css`.

6. Son nom dans les contrats d'import (`core/pyproject.toml`) : une couche dans « Layers of the domain », ses fichiers dans les
   listes « pure rules » et « edges ».

`test_architecture.py` vérifie qu'une brique a bien ses quatre endroits et qu'elle est sous les contrats.

## Options écartées

- **Ranger par couche** (`domain/`, `repository/`, `service/`, `api/` contenant toutes les briques) : une brique s'éparpille en
  quatre dossiers et chacun grossit de toutes les briques ; on ne voit plus ce qu'est une brique. Les couches restent, mais *dans*
  la brique (règles pures, adaptateurs, service), et un test les tient.
- **Un seul fichier SQLite pour toutes les briques** : il faudrait une table de versions par brique et on serait tenté de joindre
  entre briques. À rouvrir seulement si un acte doit vraiment être atomique à travers deux briques.
- **Le CLI et la passerelle dans le paquet `debussy`** : rien n'empêcherait alors le domaine d'importer typer ou fastapi, et
  `core/` ne dirait pas où est quoi.
