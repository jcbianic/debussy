# ADR 0014 — `core/` rangé par ce qu'on y cherche : un domaine fait de briques, et trois bords (CLI, passerelle, console)

**Statut** : accepté (2026-11-08, le Directeur). *Amendé par l'ADR 0060* (D3) : une table appartient à une brique **ou à un module du
domaine** (l'instance, l'artefact), et seul son store l'écrit. *Amendé par l'ADR 0126* (2026-12-23) : la coque nomme aussi les premières
lectures des briques (D6), et la liste des boards ne dit d'un board que ce qu'une liste en dessine ; `GET /boards/{id}` et `debussy board
show` le disent entier. Remplace la disposition de l'ADR 0011 D11 et de l'ADR 0013 (« `core/src/debussy/`
domain / service / repository / api ») ; les décisions de fond de 0011 à 0013 (le CLI, le registre, le module de session) restent.

Avant d'ajouter les briques Carte et Board, `core/` est rangé pour qu'on y retrouve ses petits et qu'une brique s'ajoute sans
toucher aux autres. Une **brique** (voir `docs/GLOSSARY.md`) est un morceau du domaine qui a ses mots, ses règles et sa mémoire :
Session aujourd'hui. Elle vit à quatre endroits, toujours les mêmes, et nulle part ailleurs :

    core/
      domain/   paquet `debussy` : les briques et leur noyau. Ni CLI ni HTTP (pydantic seulement).
        debussy/kernel/               ce que toutes partagent et qu'aucune ne possède : Caller, DomainError, horloge, Ledger SQLite, Settings
        debussy/<brique>/             model.py, gates.py (règles pures) · store.py, runner.py, fake.py (adaptateurs) · service.py · views.py
                                      · __init__.py (l'interface, dont `wire(ledger, settings)` qui câble ses adaptateurs réels)
        debussy/schema.py             le registre unique : ses migrations, dans l'ordre, à travers les briques
        debussy/build.py              la racine de composition : `Debussy` (les briques câblées), `init_ledger`
      cli/      paquet `debussy-cli` (`debussy_cli/`) : un nom par brique (`session.py`), `start.py`, `common.py` (codes de sortie)
      gateway/  paquet `debussy-gateway` (`debussy_gateway/`) : un routeur par brique (`session.py`), `app.py` (traduction des erreurs, passe)
      console/  Nuxt : la coque dans `app/`, une couche Nuxt par brique dans `layers/<brique>/`

Les trois paquets Python forment un workspace uv, à plat : le dossier du paquet est directement sous `domain/`, `cli/` et `gateway/`,
sans `src/` (2026-11-08), puisque c'est son nom qu'on importe (`debussy.session`) ; leurs dépendances déclarées portent le sens des flèches (le domaine n'a ni typer
ni fastapi). Les règles d'import sont des contrats d'import-linter (`[tool.importlinter]` dans `core/pyproject.toml`,
`uv run lint-imports`) ; `core/tests/test_architecture.py` vérifie qu'une brique est entière et couverte par ces contrats.

## Les décisions

**D1. Une brique est un module profond.** Son interface est son paquet (`debussy.session` : `Sessions`, les requêtes et les vues)
et ses refus (`DomainError`) ; le registre, les portes, le runner, le lot de messages et le roll-up sont derrière. Hors de la
brique (CLI, passerelle, autre brique, extension), on n'importe que le paquet, jamais ses fichiers ; seul `build.py` câble les
adaptateurs. Les tests passent par la même interface (`FakeAgent`, SQLite sur `:memory:`).
*Amendé le 2026-11-08 (l'évaluation de l'architecture, le Directeur : « la racine de composition ne devrait pas connaître la brique »)* :
c'est la brique qui câble ses adaptateurs, par `wire(ledger, settings)` exporté de son paquet ; `build.py` et `schema.py` ne
connaissent d'elle que son paquet (`session.wire`, `session.SCHEMA_V1`), et le contrat d'import-linter qui l'interdit aux bords
l'interdit aussi à eux. Les variables d'une brique (`DEBUSSY_CLAUDE`, `DEBUSSY_CAP`…) sont lues par elle dans `settings.env` ; le
`Settings` du noyau ne garde que ce que toutes partagent (le dossier, le runtime, le registre, PAUSE), et les ports vont au CLI.

**D2. Les seams réels seulement.** `AgentRunner` a deux adaptateurs (`ClaudeLocal`, `FakeAgent`) : c'est un seam. Le registre n'en
a qu'un, SQLite, qu'un test fait tourner sur `:memory:` : pas de port. Une brique en appelle une autre par son interface (une Carte
fera `sessions.tell(...)`), jamais par sa table.

**D3. Un seul registre pour toutes les briques.** Sessions, cartes et boards auront des relations (une carte est menée par une
session et posée sur un board) : elles vivent dans un seul fichier SQLite, `runtime/debussy.sqlite`, avec des clés étrangères, des
jointures et, si un acte touche deux briques, une seule transaction. Son histoire est une seule liste de migrations, ordonnée à
travers les briques (`debussy/schema.py`) : le SQL de chaque changement vit dans sa brique (`store.py`), son entrée s'ajoute à la fin
de la liste. Chaque table appartient à une brique et seul le store de cette brique l'écrit ; une autre brique peut la référencer et
la lire en jointure, elle ne la change que par l'interface de la propriétaire. La mécanique (WAL, `user_version`, transactions, refus
d'un fichier plus récent que le code) est `kernel.sqlite.Ledger`. *Amendé le 2026-11-08* : v5 repart sans données ; la reprise du
`sessions.sqlite` d'un hôte d'avant est supprimée, et l'histoire du registre repart d'une seule migration v1.

**D4. Les refus ont trois genres, les bords les traduisent.** `DomainError(kind, code, why)` avec `kind` ∈ introuvable, invalide,
refusé. Le CLI en fait 1, 2, 3 (`common.EXIT`), la passerelle 404, 422, 409 (`app.STATUS`) : un seul endroit chacun. Le
service ne connaît plus de code de sortie.

**D5. Les bords sont minces.** Un verbe du CLI ou une route lit ses options, appelle la brique, rend sa vue. `Debussy.sweep()` est
la passe de toutes les briques ; la passerelle la lance toutes les 2 s.

**D6. La console : orchestrateurs et présentateurs, une couche par brique.** Dans `layers/<brique>/app/` : les pages sont les
**orchestrateurs** (seules à appeler des composables à effets : lecture, relecture, actes, navigation) ; `components/<brique>/`
sont des **présentateurs** (props en entrée, événements en sortie, aucun fetch) ; `composables/` sont les modules profonds de la
brique côté front (`useSession(key)` : la lecture relue, le brouillon, les actes) ; `utils/` le modèle pur, testé par `node --test`.
La coque (`app/`) porte le layout, la barre latérale, l'en-tête, le cadre de page (`AppPage` : toute page de brique s'y dessine en
remplissant ses slots, en-tête, contenu et rail, et la coque tient sa largeur et son rail, colonne ou panneau selon l'écran), les composants `base/` réutilisés par toutes les briques, et
**tout** le CSS (`app/assets/css/` : `theme/` pour les skins et les jetons, `components/` pour les classes) ; aucun `.vue` n'a de
`<style>`. La coque ne nomme une brique qu'à un endroit : le layout, racine de composition du front, qui liste leurs entrées de
navigation. *Amendé par l'ADR 0126* (D5) : et leurs lectures, dans la méta de l'Accueil et dans `plugins/first.server.ts`, qui les demandent
avant toute page.

## Ajouter une brique (Carte, Board)

1. `core/domain/debussy/<brique>/` : `model.py` et ses règles d'abord (tests), puis `store.py` (ses tables sur le registre partagé), `service.py`, `views.py`, `__init__.py` (l'interface).
2. Son `__init__.py` exporte son interface, `wire(ledger, settings)` et ses migrations (`SCHEMA_V1`). `schema.py` : ses migrations à la fin de `MIGRATIONS`. `build.py` : son champ sur `Debussy`, son `wire` dans `build`, sa passe dans `sweep`.
3. `core/cli/debussy_cli/<brique>.py` et sa ligne `add_typer` dans `app.py`.
4. `core/gateway/debussy_gateway/<brique>.py` et sa ligne dans `app.ROUTERS` ; puis `pnpm gen:gateway` dans `core/console`, d'où la couche tire ses types (ADR 0016).
5. `core/console/layers/<brique>/` (pages, `components/<brique>/`, composables, utils) et son entrée de navigation dans le layout ; ses classes dans `app/assets/css/components/<brique>.css`.

6. Son nom dans les contrats d'import (`core/pyproject.toml`) : une couche dans « Layers of the domain », ses fichiers purs dans la
   liste « pure rules », et son contrat `protected` (`debussy.<brique>.*`, importés de l'intérieur de la brique seulement). *Le
   2026-11-09* : un contrat par brique, par joker, remplace la liste « Outside a brick », qui ne tenait que les bords, `build` et
   `schema` : une autre brique et le module de l'instance sont tenus aussi, et un fichier ajouté à une brique l'est dès qu'il existe.

`test_architecture.py` vérifie qu'une brique a bien ses quatre endroits, ses migrations dans `schema.py`, et qu'elle est sous les contrats.

## Options écartées

- **Ranger par couche** (`domain/`, `repository/`, `service/`, `api/` contenant toutes les briques) : une brique s'éparpille en
  quatre dossiers et chacun grossit de toutes les briques ; on ne voit plus ce qu'est une brique. Les couches restent, mais *dans*
  la brique (règles pures, adaptateurs, service), et un test les tient.
- **Un registre par brique** (un fichier SQLite chacune) : chaque brique migrerait seule, mais sans clé étrangère ni jointure ni
  transaction entre elles, alors que les cartes, les sessions et les boards se référencent. Écarté le 2026-11-08 (le Directeur).
- **Le CLI et la passerelle dans le paquet `debussy`** : rien n'empêcherait alors le domaine d'importer typer ou fastapi, et
  `core/` ne dirait pas où est quoi.
