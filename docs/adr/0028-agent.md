# ADR 0028 — L'agent : un rôle tenu pour un owner, joué par des sessions ; une brique au-dessus de Session

**Amendé par l'ADR 0116** : l'agent est une configuration et une trace ; le fonds, la reformulation et les documents gardés sortent du module.

**Statut** : accepté (2026-11-09, le Directeur : « squash merge »). *Amendé le 2026-11-21 (carte 93)* : D2, la passe `report` ne rapporte
la fin d'un run à son owner qu'au repos. Vient de sa question : « conceptualiser la
notion d'agent, et comment elle pourrait s'insérer dans les briques existantes ». Ses mots : « une session est forcément celle d'un
agent. Carte => Orchestrateur, Board => Board Master. Instance => Instance Master » ; « [l'orchestrateur d'un board peut avoir une
identité, Ravel, voire une personnalité, mais] aucun intérêt qu'il garde une mémoire entre la carte 12 et 15 » ; « le journal pour un
agent n'a pas trop de sens » ; « le board déclare ses rôles » ; « partons sur un sous-agent par sujet ». Tient la place que l'ADR 0012
(D1) et l'ADR 0013 (hypothèse 3) laissaient à « l'agent persistant » ; précise le **rôle** du glossaire. S'appuie sur le `tell` adressé
par owner et rôle et sur `Sessions.held` (ADR 0013, amendement du 2026-11-09, #274).

## Le contexte

L'agent existe déjà dans le code, quatre fois, sans son nom : une session d'un rôle pour un owner, que la brique du dessus trouve,
démarre avec ses instructions s'il n'y en a pas, et à qui elle parle. Session sait maintenant le faire en une fois (le `tell` adressé par
owner et rôle, `Sessions.held`) ; ce qui manque est l'agent lui-même : ce qui dure au-delà d'une session, un nom, un coût, un owner qui
n'est pas la session, des sous-agents.

| Agent implicite | Rôle de la session | Owner | Nom | Où |
|---|---|---|---|---|
| l'orchestrateur d'une carte | `card-orchestrator` | `card:<id>` | `card-<id>` | `card/service.py` (`tell`, `_address`, `_tell_orchestrator`) |
| le master d'un board | `board-master` | `board:<id>` | `master-<id>` | `board/service.py` (`tell`) |
| l'auteur d'un board | `board-author` | `board:<id>` | `author-<id>` | `board/service.py` (`create`, `_authors`) |
| la session d'instance, une par sujet | `instance` | `director` | libre | `instance/upkeep.py` (`start`) |

Une règle d'AGENTS.md veut qu'une abstraction arrive à son deuxième usage : on en est au quatrième. Et la forme d'aujourd'hui a un
défaut qui grandira : une sous-session dit sa fin à la session qui l'a lancée (ADR 0026), dont l'owner ne change jamais. Le jour où
l'agent prend une nouvelle session parce que son contexte se remplit, ce qu'il avait délégué rend compte à l'ancienne.

## Les décisions

**D1. Un agent est un rôle tenu pour un owner, joué par des sessions.** L'orchestrateur d'une carte, le master d'un board, le master
de l'instance. Toute session est celle d'un agent. Un agent ne garde rien d'un owner à l'autre : les orchestrateurs des cartes 12 et
15 partagent un rôle, jamais une mémoire. La mémoire qu'ils partagent vivra dans le **journal du board**, à mettre en place (brique
Board, son ADR). Un agent n'a pas de journal à lui.

**D2. Une brique Agent, au-dessus de Session, sous Board, Card et le module de l'instance.** Elle ne nomme que Session. Son owner est,
comme celui d'une session, une référence opaque `<genre>:<ref>` qu'elle garde, montre et filtre sans la lire (ADR 0016) : `card:12`,
`board:dev`, `instance:<id>`. Elle ne connaît en propre que `director` et `agent:<id>` : un **sous-agent** est un agent dont l'owner
est un agent. Account et Host ne la connaissent pas. `test_architecture.py` vérifie qu'Agent ne nomme ni carte ni board, comme Session.

*Amendé le 2026-11-21 (carte 93)* : la passe `report` ne rapporte la fin d'un run à son owner (« Ce qui suit », 2) que lorsque la
délégation est **au repos** : (a) sa session courante n'a aucun message en attente, (b) elle n'est ni `starting` ni `running`, (c) aucune
des délégations qu'elle possède n'a de session `starting` ou `running`. Une session `held` par une porte n'est pas un run en cours : une
consultation bloquée par une porte rapporte quand même. Un run qui n'est pas au repos est sauté, son curseur avancé ; la fin de la
délégation est dite quand vient son dernier mot. La règle ne lit que Session (statut, messages en attente, sessions d'un owner) : Agent
ne nomme toujours ni carte ni board.

**D3. Les sessions d'un agent sont à lui.** Leur owner est `agent:<id>`, un genre opaque pour Session, qui ne change pas d'une ligne.
Sa **session courante** est celle qu'il tient dans son rôle, comme Session la choisit (`Sessions.held` : la plus récente non
archivée, sinon la plus récente) : c'est elle qui entend ce qu'on dit à l'agent, et elle porte son nom. Ce qu'il a coûté est la somme
de ses sessions. Il est **archivé** quand toutes ses sessions le sont : un seul acte,
l'archivage d'une session, et une seule vérité ; un message le réveille, comme une session. Son état est celui de sa session courante.

Pourquoi l'agent plutôt que la carte comme owner des sessions : les briques du dessus ne refont plus la recherche, et ce qui arrive à
l'agent (un message, un jour la fin d'un sous-agent) va à sa session courante, quelle qu'elle soit.

**D4. Parler à un agent.** `Agents.tell` prend un nom, un texte et, pour le faire naître s'il le faut, une **naissance** (`Birth` : le
rôle, l'owner, le titre, le modèle, l'effort, le dossier) :
- sans naissance, l'agent de ce nom (ou de cet id ; archivé ou non, comme une session) est dit ; inconnu, c'est `NOT_FOUND` ;
- avec une naissance, l'agent non archivé de ce nom est dit s'il a ce rôle pour cet owner ; s'il n'y en a pas, il naît, puis sa première
  session démarre avec le texte ; un agent de ce nom avec un autre rôle ou un autre owner est refusé (`EXISTS`) ;
- sans nom, avec une naissance, un nouvel agent naît, nommé par la brique.

Un agent qui possède avant de parler (le master de l'instance) naît sans session (`Agents.birth`). Une naissance s'écrit dans une
transaction (le nom est unique parmi les agents non archivés). L'agent parle ensuite par le `tell` de Session adressé par son owner
(`agent:<id>`) et son rôle : Session choisit sa session courante, ou la démarre dans la même transaction, avec le brief de l'agent en
instructions et son nom s'il est libre ; deux premiers messages en même temps finissent en une seule session. Une naissance refusée par
la pause laisse l'agent sans session : son premier message suivant la démarre.

**D5. Le rôle est déclaré par l'instance, et par un board pour ses agents.** L'instance déclare ses rôles dans son dépôt, pour tous ses
boards ; un board déclare les siens dans son fichier. Un rôle porte les instructions, les skills, les permissions, le modèle, l'effort,
et s'il en a un, un **persona** : un nom, un visage, une personnalité (les orchestrateurs d'un board peuvent tous être Ravel). Au
lancement, il se traduit dans ce que Claude Code sait déjà (`claude --agents '{…}' --agent <rôle>`, `--allowed-tools`, `--effort`).
**Pas dans cette première livraison** : la brique du dessus donne le rôle à la naissance comme elle le fait aujourd'hui (un mot, le
modèle, l'effort, le dossier, le titre), et le premier message porte les instructions, comme avant. Les skills et les permissions
n'ont pas encore d'usage ; le niveau de l'agent, si. (Précisé par l'ADR 0032 : les rôles déclarés, leurs trois couches, leur traduction.)

**D6. Les agents d'aujourd'hui.**
- L'orchestrateur d'une carte : owner `card:<id>`, rôle `card-orchestrator`, nommé `card-<id>`, né avec la carte.
- Le master d'un board (`board:<id>`, `board-master`, `master-<id>`), né au premier message ; son auteur (`board:<id>`,
  `board-author`, `author-<id>`), né quand le Directeur demande le board.
- Le master de l'instance (`instance:<id>`, `instance-master`, `instance-master`), né au premier sujet, sans session pour l'instant,
  et **un sous-agent par sujet** (owner `agent:<master>`, rôle `instance`) : ce que le Directeur ouvre depuis la page Instance. Le
  droit de redémarrer suit le rôle `instance`, comme avant.

Les vues de la carte, du board et de l'instance gardent leur forme : les `sessions` d'une carte sont celles de ses agents (et celles
qu'on lui aurait données à la main), son `orchestrator` la session courante de son orchestrateur ; de même pour le `master` d'un board.

**D7. Les bords.** `debussy agent list | show`, `GET /agents` et `GET /agents/{key}`, et un onglet Agents dans Observabilité : leur
nom, leur rôle, leur owner, leur session courante (`<SessionLink>`) et son état, leur coût. On parle à un agent par la brique de son owner (`card tell`,
`board tell`, la page Instance) ; un verbe viendra avec son premier besoin (carte 118 : `agent talk --steward`).

## Ce qui change dans le registre

Une table `agents` : son id (un entier : `agent:7`), son nom, son rôle, son owner, son demandeur, son titre, son modèle, son effort,
son dossier, son brief, sa date de naissance. Rien d'autre : son coût et son archivage se lisent dans les sessions qu'il possède, par
une jointure, et sa session courante est celle que Session choisit (`Sessions.held`).

La migration adopte ce qui est là : chaque session dont l'owner est quelque chose d'une autre brique (ni une session, ni le Directeur,
ni `external`) reçoit un agent, avec son nom, son rôle, son owner, son modèle, son effort, son dossier, son titre et sa date, et son
owner devient cet agent. C'est la seule fois qu'une brique écrit la table d'une autre : une ligne de l'histoire du registre, pas un
verbe. Une sous-session reste celle de sa session ; une session du Directeur reste la sienne (les anciennes sessions d'instance aussi),
jusqu'à ce que ses sessions passent par un agent.

## Options écartées

- **Une colonne `agent` sur la session, ou la carte owner de ses sessions** : Session nommerait un genre du dessus, ou la fin d'une
  sous-session irait à l'owner figé, une ancienne session.
- **Un agent persistant d'une carte à l'autre** (« Ravel » qui garde sa mémoire de la carte 12 à la 15) : écarté par le Directeur. Un
  rôle peut prêter un persona à plusieurs agents, jamais une mémoire.
- **Un journal d'agent** : écarté ; le journal est la vérité d'une carte, et la mémoire d'un board vivra dans le sien.
- **Au plus un agent par rôle et par owner** : les sujets du master de l'instance sont plusieurs agents du même rôle pour le même owner.
- **L'archivage gardé sur l'agent** : deux vérités à tenir en phase avec ses sessions.
- **Les rôles déclarés dès cette livraison** : leurs skills et leurs permissions n'ont pas encore d'usage, et la livraison passerait la
  taille d'une revue.

## Ce qui suit

1. Les rôles déclarés : ceux de l'instance dans son dépôt, ceux d'un board dans son fichier, leur persona, traduits pour Claude Code ;
   la politique de l'ADR 0011 (D5-D9) y trouve sa place. Tranché par l'ADR 0032.
2. La délégation par sous-agents : une session qui délègue fait naître un agent, dont l'owner est le sien ; la passe d'Agent lit la fin
   de ses runs (ADR 0016, D2) et la dit à la session courante de l'owner. La sous-session de Session s'efface alors.
3. Les sessions que le Directeur ouvre depuis la console : un agent, du rôle qu'il choisit (à trancher).
4. Le remplissage du contexte, gardé à la fin de chaque run pour une lecture bon marché ; l'agent le lit et démarre lui-même une
   nouvelle session pour continuer.
5. La page d'un agent dans la console : son visage, son rôle, ses sessions comme des chapitres, son coût.
6. Le journal du board.
