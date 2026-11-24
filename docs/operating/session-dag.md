# Le DAG d'une session : sous-sessions et liens

**Porté sur `v5` après la #159** (paquets à plat, glossaire réécrit, une seule migration). La #159 règle déjà une partie des
manques de la section 2 : `Caller.ref` est l'id d'une session, le propriétaire est un `Owner` (`session:<id>`, `card:<id>`…), le
demandeur est à part, le rôle existe. Ce qui reste : le titre, et l'expéditeur d'un message, encore enregistré par son nom (section 5).
Le glossaire de `v5` écarte *parent* pour le propriétaire : dans le code et le glossaire, on dit *propriétaire* (*owner*) ; *mère*
ne reste qu'une façon de parler, dans cette note.

**Statut** : accepté (2026-11-08, le Directeur : « go pour le plan »). Le placement est l'ADR 0023 ; *sous-session*, *lien*, *titre*
et *rôle* sont au glossaire. Le rendu console retenu est la **séquence** (variante C du prototype,
https://claude.ai/artifact/MXcj2jSDvrH4zdWKCaGvHH), avec le panneau du lien **à côté** du diagramme, pas dessous.

**La demande.** Voir le DAG d'une session : la session maîtresse, les sous-sessions qu'elle démarre, et sur chaque lien **le message
exact** envoyé, celui qui revient, et tous les messages échangés entre la mère et l'enfant. C'est d'abord une **lecture** (CLI,
passerelle, console) : c'est l'agent qui crée ses sous-sessions. Le CLI doit pouvoir les annoter (un titre, un rôle) et les explorer.
La frise par étape de carte de la V4 n'est pas demandée.

## 1. Ce que faisait la V4 (`main`)

Fichiers : `core/src/guildery/domain/card_dag.py` (pur, ~400 lignes), `core/console2/gateway/guildery_gateway/dag.py`,
`core/console2/app/utils/sessionDag.ts`, `components/card/SessionDag*.vue`, `SubSessionSheet.vue`.

- **Une carte, une session** (`card-<id>`), en plusieurs runs (une reprise à chaque réponse du Directeur).
- Les « sous-sessions » étaient des **sous-agents natifs de Claude Code** (outil Agent), invisibles du moteur. Le DAG était
  *reconstruit* à partir de cinq sources : les enregistrements de runs, le transcript du dernier run, les fichiers
  `subagents/agent-<id>.jsonl` et leurs `meta.json`, le journal de la carte et les événements `land.*`. Le tout borné (8000
  caractères par consigne, 400 nœuds) et mis en cache par signature de fichiers.
- **Couloirs** : `director`, `orchestrator`, un couloir par type d'agent (`po`, `architect`, `planner`, `implementer`, `reviewer`,
  `prover`), `land`. **Nœuds** : les gestes du journal, le début de chaque run, chaque appel d'agent, son « retenu » (*digest*).
  **Arêtes** : la chaîne de l'épine, `dispatch` (la consigne, *brief*), `return` (le livrable, *reply*), `human`.
- **Géométrie** : bandes de run, marques de reprise, attentes du Directeur dessinées à l'échelle du temps. Un *bottom sheet* par
  nœud : consigne, livrable (JSON déballé), artefacts, budget (coût, jetons), le fil du sous-agent, ◀ ▶ entre sous-agents.
- Le sens des nœuds (stade, phase, `land`) venait **de la carte**.

Ce qu'on garde : l'idée des couloirs, des bandes de run, et le panneau qui montre le texte exact d'une arête. Ce qu'on laisse : le
stade et la phase (la brique Carte les posera plus tard), `land`, le *digest*, et surtout la reconstruction depuis les transcripts.

## 2. Ce que la V5 a déjà

En V5, une sous-session n'a pas à être devinée : c'est **une session comme une autre**, créée par une session.

- Un run lancé reçoit `DEBUSSY_SESSION_ID` et `DEBUSSY_RUN_ID` (`session/runner.py`). Quand l'agent appelle
  `debussy session tell --create …` (réservé aux sessions du Directeur ; une session d'une affectation délègue par `debussy agent delegate`, carte 131), le CLI le reconnaît comme appelant (`cli/common.py`, `caller_of`) : la nouvelle session a cette
  session pour **propriétaire** (`sessions.owner_*`). L'amendement de l'ADR 0013 fixe ce propriétaire à la création, par défaut la
  session appelante.
- Tout ce qui est dit à une session est une ligne de `messages` : le texte exact, l'expéditeur (dérivé de l'appelant, jamais
  déclaré), l'heure, le run qui l'a lu (`run_id`) et quand (`delivered_at`). Le message de création est le premier.
- Chaque run a son début, sa fin, son coût et son **résultat** (`runs.result`, le dernier texte de `claude -p`).

Le registre contient donc déjà l'arbre (le propriétaire), les runs (les nœuds du temps) et les messages (les arêtes, avec leur
texte exact). **Le DAG de la V5 est une lecture du registre, pas une reconstruction.** Une requête, aucun transcript à parcourir.

Trois manques, relevés dans le code :

1. **Le propriétaire et l'expéditeur sont des noms, pas des ids.** `caller_of` construit `Caller("session", session=<nom>)` ; c'est
   ce nom qui va dans `owner_session` et dans `messages.sender`. Or l'archivage libère un nom, et un agent qui recrée un « reviewer »
   réutilise le même. Un lien doit pointer vers un id.
2. **Pas de titre ni de rôle.** Le glossaire dit qu'une session a un rôle ; le registre n'en a pas. Rien ne dit à quoi sert une
   sous-session au-delà de son nom.
3. **Pas de retour explicite.** Une sous-session qui finit laisse son résultat dans `runs.result`. Sa mère le lit si elle fait
   `debussy session show --wait`, ce qui n'est écrit nulle part. Le seul retour *exact* et tracé est un `tell` de l'enfant vers sa mère.

## 3. Brique, ou module privé de Session ?

L'architecture permet les deux. L'ADR 0014 (D2) prévoit qu'une brique en appelle une autre par son interface, et le contrat de
couches d'import-linter accepterait une brique `debussy.subsession` au-dessus de `debussy.session`. La question n'est donc pas « est-ce
permis » mais « où ce savoir a-t-il sa **localité** ». On compare les deux formes.

**A. Une brique « Sous-session »** (ses quatre endroits, sa table `subsessions(parent, child, title, role, …)`).

- *Ses mots* : sous-session, lien, titre, rôle. Mais une sous-session **est** une session (on lui parle par `tell`, elle se réveille,
  elle s'archive) ; un lien ne contient **que** des messages de Session ; le titre et le rôle valent pour toute session (la session
  que le Directeur ouvre depuis la console en veut un aussi).
- *Ses règles* : aucune qui lui appartienne. « Le parent est fixé à la création » et « l'expéditeur est dérivé » sont deux règles
  du `tell` de Session, prises dans **sa** transaction. Une brique à côté ne peut pas les tenir. Soit elle double le lien de
  propriété (deux sources de vérité qui divergent dès qu'une session est créée par `debussy session tell` et non par la nouvelle
  brique), soit elle lit les tables de Session en jointure et se couple à leur schéma.
- *Sa mémoire* : le titre et le rôle. Mais si elle les garde, `debussy session list` ne peut plus montrer le titre d'une session
  sans appeler une autre brique.
- *Test de suppression* : supprimez cette brique et rien ne réapparaît ailleurs qu'en Session, qui a déjà les données. Elle serait
  **peu profonde** : une interface de plus pour une jointure.

**B. Un module privé de la brique Session** : un fichier derrière `Sessions`, comme `gates.py`.

- Les mots restent ceux de Session ; le lien se lit dans les tables que Session écrit, dans la transaction où elle les écrit.
- L'interface de la brique s'accroît **d'une lecture**, `Sessions.tree(key)`, et d'une option de départ. Derrière, il y a une requête
  récursive, l'assemblage des runs et des messages de toute une famille, la résolution des noms et les bornes. C'est beaucoup de
  comportement pour une petite interface : le module est **profond**.
- *Test de suppression* : supprimez-le et l'assemblage réapparaît trois fois, dans le CLI, la passerelle et la console. Il paie sa
  place.

**Recommandation : B.** Une sous-session est un *module privé* de Session (`session/tree.py`, règles pures, sous le contrat « pure
rules »), pas une brique.

**Ce qui ferait d'elle une brique, plus tard.** Si la délégation prend une vie à elle, avec des règles et une mémoire que Session
n'a pas : un **contrat** (une consigne, un livrable attendu, une acceptation), un **état** propre (demandée, livrée, acceptée,
refusée) indépendant de celui des runs, des parties qui ne sont pas des sessions (une carte qui délègue, un humain qui rend). À ce
moment-là, c'est probablement… la brique **Carte**, qui lira l'arbre par `sessions.tree(...)` et y posera ses stades, comme la V4
posait les siens. Session ne connaîtra jamais la carte ; la carte connaîtra Session.

## 4. Les mots (à confirmer, puis au glossaire)

**Sous-session** : une session dont le propriétaire est une session, sa **mère**. Fixée à la création, comme tout propriétaire.
On la reconnaît à ce propriétaire, pas à son nom.
_À éviter_ : sous-agent (le sous-agent natif de Claude Code est un pas d'un run, pas une session : il ne se réveille pas, ne
s'archive pas, n'a pas de nom), worker.

**Arbre** (d'une session) : la session la plus haute de sa lignée (en remontant les propriétaires-sessions), et toutes les
sous-sessions en dessous, archivées comprises.

**Lien** : ce qu'une sous-session et sa mère se sont dit : tous les messages de l'une à l'autre dans les deux sens, dans l'ordre,
avec leur texte exact, et les résultats des runs de la sous-session.

**Titre** : à quoi sert la session, en quelques mots, pour qu'un humain la reconnaisse. Libre, modifiable.

**Rôle** : la part que la session tient (`po`, `architect`, `implementer`…). Donné à la création. Il groupe et colore les couloirs.
Plus tard, il pourra désigner une définition d'agent ou des droits.

**DAG** (d'une session) : la vue de son arbre dans le temps. Les nœuds sont les runs de chaque session de l'arbre ; les arêtes sont
les messages, du run qui les a dits au run qui les a lus. Il est acyclique par construction : un message est lu par un run qui commence
après qu'il a été dit, et l'arbre des propriétaires n'a pas de cycle, car le propriétaire existe avant sa sous-session.

Scénarios qui fixent les bords :

- *Une sous-session parle à sa sœur.* L'arête existe (deux couloirs voisins), mais ce n'est pas un lien de l'arbre. L'arbre vient
  des propriétaires, les arêtes viennent des messages.
- *Le Directeur parle à une sous-session.* L'arête part du couloir du Directeur, en haut, comme en V4.
- *Une session hors de l'arbre parle à une session de l'arbre.* Son message arrive d'un couloir « ailleurs » qui la nomme. Elle
  n'entre pas dans l'arbre.
- *L'orchestrateur d'une carte crée une session dont le propriétaire déclaré est la carte.* Elle n'est **pas** une sous-session de
  l'orchestrateur : elle est à la carte. Elle apparaîtra dans le DAG de la carte quand la brique Carte existera. **Question au
  Directeur** : est-ce bien le propriétaire qui fait l'arbre, et pas le demandeur ?
- *Une sous-session archivée puis réveillée.* Elle reste dans l'arbre (même id, même mère) ; son nouveau run est un nœud de plus.

## 5. L'interface

### Domaine : une lecture et deux options de départ

```python
sessions.tell(Tell(name="impl-a", text=brief, start=Start(cwd=".", title="Tranche A : le store", role="implementer")), caller)
sessions.tree("impl-a")  # -> Tree : l'arbre entier, depuis sa racine, `focus` sur la session demandée
```

```text
Tree
  root, focus            ids
  sessions   [Node]      en profondeur depuis la racine : id, name, title, role, status, closed, owner (id | director | engine…),
                         depth, started_at, ended_at, cost_usd, runs [RunView : n, status, started_at, ended_at, cost_usd, result]
  messages   [Said]      tout ce qui a été dit à une session de l'arbre : at, sender (id de session | director | engine:<entry>),
                         sender_name, sender_run (n, quand c'est une session), session, run (n du run qui l'a lu, vide s'il attend),
                         delivered_at, body (exact, entier)
  partial                vrai si une borne a coupé (sessions au-delà de 200)
```

- **Une seule lecture, pure** (comme `get` et `list`, ADR 0013 D6). Avec `key`, elle remonte d'elle-même à la racine : l'appelant
  n'a pas à parcourir l'arbre.
- **Le lien n'est pas un objet de l'interface.** C'est une sélection de `messages` (expéditeur et destinataire sont la mère et
  l'enfant), plus les `result` des runs de l'enfant. La console et le CLI la font. L'interface reste petite et le domaine n'invente
  rien : un résultat n'est pas présenté comme « lu par la mère » tant que rien ne le prouve.
- **`sender_run` se déduit, il ne se stocke pas.** Une session a au plus un run vivant à la fois (invariant du `tell`), donc le run
  qui a dit un message est celui qui était vivant à `at`. `ended_at` arrive au règlement, jusqu'à deux secondes plus tard, mais aucun
  autre run de cette session ne peut commencer avant. La déduction est exacte, et il n'y a pas de colonne à ajouter.
- **Ce qui change dans le registre** (sur `v5`, la migration 2, à la fin de `schema.MIGRATIONS`) :
  - `sessions.title` (TEXT, vide par défaut) ; `role`, le propriétaire (`owner_kind`, `owner_ref`) et le demandeur par id existent déjà ;
  - l'expéditeur d'un message par **id** : `messages.sender_kind` et `messages.sender_ref`, comme `runs.by_*` et `events.actor_*`
    (`sender` reste le mot dérivé, affiché) ; les lignes existantes sont reprises : `director`, un nom qui se résout à une seule
    session (`session`, son id), sinon l'entrée du moteur.
- **Derrière l'interface** (privé à la brique) : `store` reçoit une requête récursive (`WITH RECURSIVE` sur `owner_kind = 'session'` et `owner_ref`) qui ramène
  les sessions, leurs runs et leurs messages en trois lectures ; `session/tree.py` (pur) assemble, ordonne, déduit `sender_run`, borne ;
  `views.py` porte `Tree`. Les tests passent par `Sessions.tree` avec `FakeAgent` et `:memory:` : une mère, deux enfants, un
  petit-enfant, un message de sœur à sœur, un nom réutilisé après archivage.

### Annoter : titre et rôle

- **À la création**, par le CLI : `debussy session tell --create --title "…" --role implementer "…"`.
  `--create` est réservé aux sessions du Directeur ; une session d'une affectation délègue par `debussy agent delegate` (carte 131).
- **Après coup**, le titre seulement : un verbe `annotate` (`debussy session annotate --name X --title "…"`), permis au Directeur, au
  propriétaire et à la session elle-même (les droits de l'amendement de l'ADR 0013). Le rôle reste fixé à la création, comme le
  propriétaire, puisqu'il pourra porter des droits ou une définition d'agent. **Question au Directeur** : un sixième verbe est un
  amendement de l'ADR 0013 ; le rôle doit-il aussi être modifiable ?
- **Créer une sous-session depuis le CLI pour le compte d'une session** : c'est le propriétaire comme option de départ, que l'amendement prévoit
  déjà (sur le CLI, `--owner X`, à ajouter). Son premier message part alors du Directeur, pas de la mère, et le DAG le montre comme tel.

### CLI

```text
debussy session tree [--name N] [--links] [--json]
```

Sans `--name`, l'arbre de la session déclarée : un agent voit sa propre famille.

```text
$ debussy session tree --name card-12
card-12        running  orchestrator  « Orchestre la carte 12 »        3 runs  $1.20
├─ po-12       done     po            « Cadrage »                      1 run   $0.31   ↓1 ↑1
├─ impl-12-a   running  implementer   « Tranche A : le store »         2 runs  $0.52   ↓2 ↑0
│  └─ rev-12-a held     reviewer      « Relecture de la tranche A »    0 run   $0.00   ↓1 ↑0
└─ impl-12-b   done     implementer   « Tranche B : la vue »           1 run   $0.18   ↓1 ↑1
```

`↓` compte les messages de la mère vers l'enfant et `↑` ceux de l'enfant vers la mère. `--links` imprime chaque lien en entier, dans
l'ordre : `[10:02] card-12 (run 1) → impl-12-a (run 1)`, puis le texte exact ; `[10:41] résultat impl-12-a run 1`, puis le texte.
`--json` rend le `Tree`. Pour explorer une sous-session, on fait `debussy session show --name impl-12-a --steps 20`, qui existe déjà.

### Passerelle

`GET /sessions/{key}/tree` rend le `Tree`. C'est une route de plus dans `debussy_gateway/session.py`, sans rien ailleurs.

### Console (couche `layers/session/`) : la séquence

Retenue après prototype (variante C) : une **ligne de vie par session**, le temps vers le bas.

- **Colonnes** : le Directeur, puis chaque session de l'arbre en profondeur d'abord ; en tête de colonne, le nom, le rôle (sa couleur,
  par un jeton de skin) et le titre. Une colonne « ailleurs » s'ajoute pour un expéditeur hors de l'arbre.
- **Rangées** : un événement par rangée (un message dit, ou le résultat d'un run d'une sous-session), dans l'ordre du temps, l'heure
  dans la marge. Les runs sont des barres d'activation sur leur colonne, placées par interpolation entre les rangées ; un run qui tourne
  a une barre ouverte en pointillés.
- **Flèches** : un message est une flèche horizontale de l'expéditeur au destinataire, avec **la première ligne de son texte écrite
  dessus** et, dessous, `r3 → lu par r1`, ou `lu 14:45 par r2 (+15 min)`, ou `en attente · 2 min`. Le résultat d'un run d'une
  sous-session est une flèche en pointillés vers sa mère (`résultat r1 : …`). Un échange entre sœurs est une flèche tiretée.
- **Le panneau du lien est à côté, pas dessous** (le défaut du prototype : tout en bas, il était inatteignable). Sur un écran large,
  le diagramme à gauche (défilement horizontal s'il le faut) et le panneau à droite, `position: sticky` sous l'en-tête, avec son propre
  défilement : il reste en vue quelle que soit la rangée cliquée. Sur un écran étroit, le panneau est une feuille du bas, fixée, qui
  s'ouvre au clic sur une flèche et se ferme par Échap ou ×. Un clic sur une flèche choisit le lien (ou l'échange) et **met le message
  cliqué en évidence et en vue** dans le panneau ; les flèches des autres liens s'estompent. ◀ ▶ passe d'un lien à l'autre. Le panneau
  dit tout le lien, mot pour mot : chaque message (heure, `expéditeur · run n → destinataire · run m`, l'attente) et chaque résultat.
- **Où** : un onglet « Arbre » de `pages/sessions/[name].vue`, à côté de « Conversation », choisi dans l'en-tête de la page et gardé
  dans l'URL (`?view=tree`). Il est toujours offert ; il compte les sessions de l'arbre dès qu'il y a des sous-sessions, et le dit
  quand il n'y en a pas encore. (D'abord une section sous la conversation : celle-ci prend toute la hauteur de l'écran, et la section
  restait sous le pli, introuvable.)
- **Rangement** (ADR 0014 D6) : `utils/sessionTree.ts`, le modèle et la géométrie purs (colonnes, rangées, `yAt`, flèches, les paires
  et leurs échanges), testés par `node --test` ; `composables/useSessionTree.ts`, la lecture relue tant qu'un run de l'arbre tourne ;
  les présentateurs `components/session/Sequence.vue` (le SVG, qui émet `select`) et `components/session/LinkPanel.vue` ; les
  classes dans `app/assets/css/components/session.css`, les couleurs par jetons de skin. Quand la carte dessinera le même DAG avec ses
  stades, le dessin passera dans `components/base/` (sa deuxième utilisation).

## 6. Ce qui n'est pas dans cette proposition

- **Le retour automatique.** On pourrait poser comme règle qu'à la fin d'un run d'une sous-session, son résultat soit dit à sa mère
  (un message de l'enfant, qui la réveille), comme l'outil Agent rend son livrable. Le lien serait alors toujours complet et exact,
  et les agents n'auraient plus à attendre par `show --wait`. Mais c'est une règle d'orchestration, difficile à défaire : elle
  réveille des mères, elle peut boucler, elle coûte. Elle mérite son propre ticket et un ADR. En attendant, le DAG montre les
  résultats **comme des résultats**, pas comme des messages.
- **Les sous-agents natifs** (outil Agent) d'un run. Ils ne sont pas des sessions. On pourra les montrer plus tard comme des feuilles
  sous un run, avec leur consigne et leur livrable, lus par `AgentRunner.observe` dans le transcript, comme le faisait la V4. Ils
  n'entreraient pas dans le registre.
- **Les stades de la carte, `land`, le *digest*** : ce sont des lectures de la brique Carte.
- **Les droits fins et les limites de profondeur** : l'étape des permissions (ADR 0011). Le plafond de runs vivants s'applique déjà
  aux sous-sessions.

## 7. Décisions (2026-11-08)

1. **Module privé de Session, pas brique** : oui (« go pour le plan ») ; ADR 0023.
2. **L'arbre suit le propriétaire** : la recommandation est prise par défaut (une session créée pour une carte est à la carte) ; à
   revoir avec la brique Carte.
3. **Titre et rôle** : donnés à la création (`--title`, `--role`) ; le titre peut ensuite changer par le verbe `annotate` (accepté par le Directeur, 2026-11-08 : un sixième verbe, amendement de l'ADR 0013). Le rôle reste fixé à la création, comme le propriétaire.
4. **Le retour automatique** : hors de cette tranche, un ticket et un ADR à part.
5. **Rendu** : la séquence (variante C), le panneau à côté ; le CLI `debussy session tree` (le nom du CLI est `session`, au singulier,
   comme ses autres verbes).

## 8. Tranches

1. **Registre et domaine** : la migration 2 (`sessions.title` ; `messages.sender_kind`/`sender_ref`, les lignes existantes
   reprises), `Start.title`, `Sessions.tree`, `session/tree.py` ; leurs tests à travers `Sessions`.
2. **CLI et passerelle** : `session tell --title --role`, `session tree [--name] [--links] [--json]`, `GET /sessions/{key}/tree` ;
   leurs tests.
3. **Console** : la section « Arbre » en séquence, le panneau du lien à côté ; tests `node --test`, et un e2e où le faux `claude`
   (`console/e2e/fake-claude.py`) crée une sous-session.
4. **`annotate`** : le verbe qui change le titre d'une session (`debussy session annotate`, `POST /sessions/{key}/annotate`, une édition du titre dans l'en-tête de la page) : le domaine (`Sessions.annotate`, les droits du Directeur, du propriétaire et de la session elle-même, un événement `annotate`), le CLI, la passerelle, la console.
