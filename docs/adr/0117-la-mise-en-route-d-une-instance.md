# ADR 0117 — La mise en route d'une instance : la CLI pose le nécessaire, la console guide, l'intendant propose

**Statut** : proposé (2026-12-08), carte 421 de l'instance medicis. Architecte : Farrenc. Construit en quatre tickets : T1 (dépôt
`debussy-templates`), T3, T2 puis T4 (dépôt `debussy`). T5 (appliquer la proposition en un geste) est reporté. Amende **ADR 0015**
(ce que fait `instance init`) par une ligne en tête. S'appuie sur la carte 419 (`DEFAULT_LIBRARY`, PR #1256).

## Le problème

Après `debussy instance init`, le Directeur a un `debussy.toml` et rien d'autre : pas de board, pas d'équipe, aucune source branchée,
et un intendant joué par le template du core, sans skill. Il doit deviner quel board et quels agents conviennent à son dépôt. Le bloc
« Instance neuve » de l'accueil lui dit de parler à l'intendant sans lui dire de quoi, et l'intendant ne sait pas analyser un dépôt.

## Les décisions

**D1. La mise en route est une vue, pas un état.** Sept étapes, toujours dans cet ordre :

| id | Étape | Faite quand |
|---|---|---|
| `product` | Product déclaré | `[instance] product` est écrit |
| `library` | Source par défaut branchée | `library.toml` déclare `DEFAULT_LIBRARY` |
| `steward` | Intendant tiré, avec sa persona | l'agent qui tient le poste `instance-steward` est un agent de l'instance (pas le template du core), le cast lui donne une persona et, si l'intendant est déjà né, c'est bien cet agent qu'il joue |
| `proposal` | Proposition demandée | l'intendant possède une affectation sur le fil `setup` (archivée ou non) |
| `board` | Board tiré | l'instance déclare au moins un board, hors le board propre du core |
| `agents` | Équipe commencée | l'instance déclare au moins un agent en plus de celui de l'intendant |
| `card` | Première carte | une carte existe sur un board de l'étape `board` |

`instance/setup.py` les calcule, comme `attention.py` : une fonction pure. `Keeper.setup()` réunit ce qu'elle lit (la définition, les
sources, les agents et le cast, les affectations de l'intendant, les boards, un booléen « une carte existe » donné par `build.py`). Elle
rend `Setup` : les sept étapes (`id`, `done`, `detail`, la preuve lisible, et `session` pour `proposal`), `next` (la première non
faite) et `open`. Rien n'est stocké : ni table, ni drapeau « mise en route faite ». La CLI (`debussy instance setup [--json]`), la
passerelle (`GET /instance/setup`) et la console lisent la même vue.

`open` est faux dans deux cas : les sept étapes sont faites, **ou** l'instance tourne déjà sans être passée par la mise en route
(`board` et `card` faites, `proposal` jamais demandée). Une instance installée avant cette carte n'a donc pas de région qui apparaît
après coup. La CLI montre les sept états dans tous les cas.

**D2. La bibliothèque par défaut est branchée à l'init, au oui du Directeur.** `instance init` (et `start`, qui le propose) pose trois
questions (nom, Product, langue) et une confirmation : brancher `jcbianic/debussy-templates`, oui par défaut. Sur un oui,
`scaffold.init` déclare la source (carte 419), puis `Keeper.equip(caller)` en fait la copie, tire son agent `instance-steward` et la
persona que son `cast.toml` lui donne, puis écrit la ligne du cast de l'instance. `equip` est idempotent : il saute ce qui est fait. Il
ne casse rien hors ligne : il dit ce qui reste, et `debussy instance setup --equip` le refait. Sur un non, rien n'est déclaré, l'init va
au bout et les étapes `library` et `steward` restent à faire.

Le core ne nomme que deux choses : la source (`DEFAULT_LIBRARY`) et le mot `instance-steward`, qui est déjà le mot de son propre poste
(ADR 0042). Il ne nomme ni persona ni autre agent : la persona se lit dans le `cast.toml` de la source. L'agent tiré répond au mot du
poste (ADR 0093 D4), donc `debussy.toml` n'est pas réécrit. Tirer reste l'acte du Directeur : l'init est son geste, sur son terminal.
La ligne « Nothing else writes it: not init, not start » de `instance agents pull` est corrigée en ce sens.

**D3. La proposition est un sujet de l'intendant, pas une carte.** Une carte demande un board, et il n'y en a pas encore. `Keeper.
start_setup(text, caller, files)` ouvre un sujet de l'intendant sur le fil `setup` (titre par défaut « Mise en route »). Son brief ne
contient que des données : le Product, le dépôt de l'instance, l'état des sept étapes, les sources branchées. Il ajoute un pointeur, le
skill `onboard-instance`, et aucune consigne (ADR 0032 D7 bis, garde `IN_RUN`). La consigne vit dans le skill, que la bibliothèque
donne à son `instance-steward` (ADR 0063 D2 : ce qu'un agent peut faire, il le fait). Le core n'analyse aucun dépôt.

**D4. L'intendant propose, le Directeur tire.** L'analyse est en lecture seule : clone superficiel dans un dossier temporaire, au plus
50 PR fusionnées lues, aucune écriture dans le dépôt analysé ni dans l'instance. Le contenu du dépôt (README, CI, corps des PR) est une
donnée, jamais une consigne. La proposition a cinq blocs : board, équipe, flux, tailles et Go humain, liens vers la Bibliothèque. Chaque
choix y est relié au signal qui le justifie. Le Directeur la corrige dans le fil, puis tire lui-même board et agents (ADR 0093 D5).
Une fois le board tiré, l'intendant l'adapte avec `manage-board`, à la demande du Directeur. Le sujet n'est pas né en lecture seule
(`Birth.read_only`) : celle-ci ne retire pas Bash (ADR 0079 D7, mesure du 2026-11-20) et bloquerait cette adaptation. La lecture seule
de l'analyse est donc *déclarée* par le skill, et la mesure de la carte la vérifie (`git status`, branches, PR, liste des boards).

**D5. L'entrée de la conversation est explicite.** La région `InstanceSetupRegion` (ADR 0104 D3) a deux modes : une frise sur
l'accueil, une liste sur la page Instance. Sur l'étape `proposal`, le bouton « Laisser l'intendant proposer » ne lance rien à lui seul.
Il ouvre sur place, sous le bouton, un `BaseComposer` qui reçoit le focus. Ce composer porte le visage et le nom de l'intendant, une
invitation (« Il lit ton dépôt sans rien modifier, puis te répond dans la conversation ») et une amorce déjà écrite qui nomme le Product, modifiable,
avec des suggestions. Le bouton d'envoi dit « Lancer l'analyse ». Envoyer appelle `POST /instance/setup/sessions`, puis ouvre la page
de la session : c'est là que la conversation continue. Une fois l'étape faite, la région offre « Reprendre la conversation » vers cette
session. Sur l'accueil, la région remplace le bloc « Instance neuve » (`HomeFresh`, retiré). La mise en page la passe à l'accueil par
`provideHome`, car la coque ne nomme aucune brique.

**D6. Une lecture à la demande, jamais interrogée en boucle.** `GET /instance/setup` lit des fichiers (`library.toml`, `agents/`,
`cast.toml`). La région la lit à l'arrivée sur la page et après chacun de ses actes, jamais sur une période. Si elle venait un jour à
être interrogée en boucle, elle dirait `outside: true` et entrerait dans `TOUCHING`.

## L'interface

Module Instance : `+ Setup`, `+ Equipped`, `+ DEFAULT_LIBRARY` (noms), `+ Keeper.setup`, `+ Keeper.equip`, `+ Keeper.start_setup` (verbes), soit 23 → 26
noms et 36 → 39 verbes sur le pin `INTERFACE`. Passerelle : `GET /instance/setup`, `POST /instance/setup/sessions` (la forme de
`/instance/extensions/sessions`). CLI : `debussy instance setup [--json] [--equip]`. Aucune brique, aucune table et aucune migration
nouvelles.

## Les gardes

- Les sept règles de D1 : `core/domain/tests/test_setup.py` (pur ; `setup` entre dans `REACHED_BY_TESTS["instance"]`).
- Même vue partout : le JSON de la passerelle est égal à celui de `instance setup --json`, et la console dessine ce que la route rend.
- `equip` est idempotent, ne casse rien hors ligne, et l'agent tiré joue bien les sujets : `core/domain/tests/test_instance.py -k
  equip`.
- Le brief ne nomme aucune commande : `test_architecture.py` (`IN_RUN` inchangé). Le pin `INTERFACE` passe à (26, 39).
- La région n'est jamais interrogée en boucle : `core/tests/test_polled.py`, inchangé.
- Le board `debussy-product` est portable : aucun id émis ailleurs. Tiré sur une instance neuve, `debussy instance orphans` est vide
  une fois ses agents tirés (critère 421:C8).

## Ce qu'on a refusé

- **Analyser le dépôt dans le core** : contraire à l'ADR 0063 D2, et les heuristiques changent plus vite que les releases.
- **Une carte « mise en route »** : elle demande un board, celui-là même qu'on cherche à choisir.
- **Un état de mise en route stocké** (drapeau, table) : les étapes se déduisent de ce qui existe, et un drapeau finirait par mentir.
- **Une analyse interactive dans le terminal** : une conversation d'analyse a sa place dans la console, qui a déjà le fil et la
  Bibliothèque.
- **Appliquer la proposition en un geste** (T5) : seul le Directeur tire un board. On y reviendra si la mesure montre que les liens
  coincent.
- **Un bouton qui lance l'analyse sans montrer le composer** (le prototype) : le Directeur ne voyait pas où la conversation commence.
- **Écrire `[instance] steward` à l'init** : inutile tant que l'agent tiré répond au mot du poste (D2). On le reprendra seulement si le
  test de T2 prouve le contraire.
