# La lane : ce que la carte « Lane master » de la v4 devient en V5

Recherche pour la carte « La brique Lane en V5 » (wayfinder). Des faits et des correspondances, aucune décision : les décisions sont dans
les tickets de cette carte et dans l'ADR 0024. Lu le 2026-11-09 sur `v5` à `780383e`, avec :

- la carte [Lane master: map](https://github.com/jcbianic/debussy/issues/95) et ses 16 tickets fermés (7 et 8 novembre 2026, ancien
  moteur), mise en pause le 8 novembre (« construction d'abord ») ;
- le vocabulaire de la lane porté sur une première `v5` (branche `lane`, commit `a9112a3` : Lane, Lane branch, Direction, Step, Gate,
  Release of a card, Lane master), jamais fusionné ; le glossaire de `v5` a été réécrit depuis et n'a plus d'entrée Lane ;
- l'étude `instance/guildery/departments/ops/swimlanes.md` sur `legacy` (le couloir, ses 4 portes, son maître) ;
- les tickets ouverts [Lane : portée d'un board, trace dans le ledger pour le Lane master](https://github.com/jcbianic/debussy/issues/144)
  et [Propriété : qui possède quoi…](https://github.com/jcbianic/debussy/issues/134) (point 2 : « La Lane n'est pas un owner ») ;
- les ADR 0014 (briques et bords), 0016 (Session ne nomme aucune brique au-dessus), 0017 (le board), 0018 (identité déclarée), 0021
  (artefact, décision, orchestrateur), 0022 (le type de carte), et le code de `core/` (Session, Board, Card, Host, Account).

## 1. Ce que la V5 a changé sous la lane

La carte de la v4 posait la lane sur la machinerie de l'ancien moteur. Presque tout ce sur quoi elle s'appuyait n'existe plus en V5 :

| v4, sur quoi la lane reposait | En V5 |
|---|---|
| Les superviseurs : Taskmaster `tm-<board>-<n>`, Board Master, la garde (custody), leurs plafonds (`SUP_*`), leurs familles de dépense, l'interrupteur off/dry/on, les incidents | Aucun. Une session a un owner, un rôle et un nom ; la passe (`Debussy.sweep`) règle les runs et réveille le propriétaire d'une sous-session quand l'un de ses runs finit (#230) ; la pause et la capacité sont les seules portes |
| Le moteur qui fait avancer (tick, `_tick_cards`, `bin/land`, la file de vérification, `release/x.y.z`, `RELEASE_OFF`) | ADR 0021 D1 : le core ne fait rien bouger de lui-même ; l'orchestrateur d'une carte la fait avancer ; le board refuse ce qui ne tient pas |
| Un contrat de workflow à écrire (gardes sur faits nommés, un interprète) | Fait, pour la carte : le board déclare états, `from`, `when` (`artifact`, `decision`) ; ses types de carte, ce qu'une carte porte : artefacts, décisions, genres de journal, orchestrateur (ADR 0017, 0021, 0022) |
| Une liste fermée de natures d'owner | ADR 0016 : tout autre owner est un `<kind>:<ref>` opaque ; une brique nouvelle n'en demande rien à Session |
| Le board « self » et ses 8 étapes câblées | Un board est un fichier TOML de l'instance ; `docs/examples/self.toml` exprime le self de la v4 sur la grammaire de l'ADR 0021 |

Deux mots sont déjà pris dans le code de `v5` : `CardLane` (`core/domain/debussy/card/views.py` : « un état du board et les cartes
qui y sont », dans une colonne) et les classes `.board-lane` de la console. Le glossaire, lui, interdit déjà « lane » pour une colonne
(*Column, Avoid: Stage, lane, swimlane*).

## 2. Les 16 décisions de la v4, une par une

Légende : **garde** (vaut tel quel en V5), **se traduit** (l'intention reste, la forme change), **tombe** (repose sur ce qui n'existe
plus, ou contredit une décision de V5), **ouvert** (rien ne le tranche encore).

| Ticket v4 | Décision | Statut en V5 | Pourquoi, et la forme V5 possible |
|---|---|---|---|
| Release circuit today (#96) | Trois chemins vers le tronc, la file de vérification, `bin/land` | tombe | Recherche sur l'ancien moteur ; rien de cela n'est en `v5` |
| Supervisor machinery (#97) | Un troisième genre de superviseur coûte ~24 points d'édition | tombe | Il n'y a plus de superviseurs ; le coût d'un nouveau genre d'owner est nul (ADR 0016) |
| What is a lane? (#98) | Un corps de travail sur **un** board, release ou feature ; une carte dans **une** lane au plus ; le **Directeur fixe le scope**, le master propose ; id slug stable ; une feature vise le tronc ou une release (un niveau) | garde, se traduit | Garde : un board, une lane au plus par carte, le scope au Directeur, l'id stable. Se traduit : le genre release/feature devient un type de lane que le board déclare (comme les types de carte, ADR 0022), et la destination de la lane. Tombe : les états fixes (déjà tombés en v4 par #102) et la **version dérivée de l'ordre des lanes** (aucun usage en V5, l'ordre des releases n'existe pas) ; les enfants qui héritent de la lane de leur mère attendent le graphe de cartes (ouvert) |
| Lane gates and phases (#99) | `incepted → … → merged` ; chaque porte = l'étape d'avant validée ; le master fusionne les cartes validées ; le Directeur atterrit une release, lève une porte, rouvre `active` | se traduit, tombe | Les portes deviennent des conditions d'entrée (`decision`, `artifact`) et une forme propre à la lane (toutes ses cartes à un état). L'atterrissage d'une release par le Directeur : une décision `by = "director"`, puis sa fusion à la main (comme `self.toml`). Tombe : la levée d'une porte (le core de V5 n'a pas de passe-droit : le board refuse, on édite le board ou on décide) |
| Lane branch and merge coordination (#100) | `lane/<slug>`, jamais renommée ; coupée par le moteur ; rebase sur la destination ; file de fusion du master ; sessions de conflit ; grammaire de checks par board (`card_pr`, `lane_head`, cadence) ; incident sur un `lane_head` rouge | garde, se traduit, tombe | Garde : `lane/<id>`, jamais renommée. Se traduit : couper, synchroniser, fusionner et résoudre les conflits sont le travail du master, avec git, dans le clone du board (ADR 0017 A6, ADR 0021 D1), pas une activité du core. Tombe : la grammaire de checks (c'est la CI du dépôt, que le master lit) et les incidents |
| Lane master and the other supervisors (#101) | L'échelle carte → Taskmaster → Lane master → Board Master → Directeur ; tout board a un Board Master ; arbitrage par la garde | tombe, se traduit | Plus d'échelle ni de garde. Ce qui reste : qui dit quoi à qui. La lane réveille son master ; la carte, son orchestrateur ; le master d'un board lit les lanes ; ce qui revient au Directeur est une décision `by = "director"`, attendue sur la page de la lane |
| Wayfinder and prototype sessions inside a lane (#102) | Le core ne connaît aucun workflow ; le board déclare ; le master conduit sans attendre, le Directeur ne fait que répondre ; l'état d'un processus vit dans le processus ; les portes suivent le contrat des cartes ; un seul vocabulaire d'artefacts | garde | C'est exactement le paradigme de l'ADR 0021, appliqué une marche plus haut : le board déclare le cycle de la lane avec la grammaire de la carte |
| Lane master verbs, caps and budget (#103) | Le master est un superviseur ; ses actes sont accordés par le board (allowlist) ; plafonds et famille de dépense par lane ; réveil par boîte et sondage lent | se traduit, tombe | Se traduit : une session que la lane possède, réveillée par des messages et par la passe de la lane. Tombe : l'allowlist (V5 n'a pas de porte de permissions, ADR 0011 plus tard, #201), les plafonds et familles (le quota est celui du compte, ADR 0020), l'interrupteur |
| Core versus Inklyne instance (#104) | Le core fournit des blocs, l'instance compose ; prompt générique dans le core, spécifique par instance ; lanes et master facultatifs ; Inklyne est le scénario de référence | garde | Les blocs de V5 sont les briques. Instructions par défaut dans le core, celles du board dans son fichier. Le scénario de référence reste la mesure : une release avec une porte de scope, une conception facultative, des cartes fusionnées dans une branche de lane, une validation, un atterrissage par le Directeur, et des features qui visent le tronc ou une release |
| Lane configuration: steps, gates (#114) | Une lane = des nœuds (`waits_for`, `run`, `requires`, `validator`) ; activités du moteur en liste fermée ; statuts dérivés d'un journal de lane ; une vue générique ; configuration figée à l'ouverture ; une section `lanes:` du fichier du board | se traduit, tombe | Se traduit : des états avec `from` et `when` (les étapes), des décisions (les portes), des artefacts (ce qu'elles demandent), un journal de lane qui est la vérité, une section du fichier du board, une vue générique. Tombe : `run` et les activités du moteur (ADR 0021 D1), la configuration figée (V5 suit la définition active du board, les cartes « hors du board » le montrent déjà) |
| Assigning a Lane master (#115) | Ouvrir une lane lance son master ; un par lane, jamais réassigné ; identité dérivée de la lane ; successeur à saturation ; Taskmasters de la lane ; nettoyage en fin de lane | garde, tombe | Garde : lancé à l'ouverture, un par lane, identité dérivée (`lane-<id>`), nettoyage en fin de lane (consigne). Tombe : le successeur (Claude Code compacte, la même session se réveille), les Taskmasters, l'incident après deux réveils manqués |
| Ending a lane (#120) | Abandon par le Directeur ; le master demande, carte par carte, de la sortir ou de la fermer ; la sortie (*release*) est la seule primitive pour déplacer et scinder ; la sortie d'une carte déjà fusionnée vaut décision de revert ; une lane fusionnée est immuable, un revert est une nouvelle lane | garde, se traduit | Garde : la sortie comme seule primitive, la lane terminée figée, le revert par une nouvelle lane. Se traduit : l'abandon est l'archivage (une lane n'est jamais détruite, comme une carte) ; ce que le master range est sa consigne |
| Cross-lane dependencies (#121) | Fait intégré « nœud N de la lane L validé » ; « toutes les lanes qui visent celle-ci finies » ; pas de prédiction de recouvrement ; l'ordre des releases au Directeur | se traduit, tombe, ouvert | Tombe : les nœuds et l'ordre des releases. Ouvert : une condition « toutes les lanes qui visent celle-ci sont à tel état », utile au scénario de référence (une release n'atterrit pas avant ses features) |
| Lane view in the console (#122, prototype validé) | La page de la lane mêle les trois colonnes du board et l'en-tête d'une carte ; une décision pour le Directeur est un ticket en pointillés, jamais une carte ; scope par directions ; candidates proposées par le master ; validation carte par carte | garde, se traduit | Garde : les colonnes du board, les décisions en pointillés, le scope en mots. Se traduit : les directions deviennent le brief de la lane ; les candidates, des propositions du master que le Directeur confirme ; la validation carte par carte est celle de chaque carte (ses décisions, sur sa page). Tombe : le DAG de conception dans le core (voir #126) |
| Card validation (#125) | Un verdict par carte, sur la carte ; pas de deuxième revue à la porte de la lane ; preuves requises éditables ; revérification automatique des preuves ; `validated` dérivé | garde, tombe | Garde : une décision par carte, sur la carte ; la lane ne revalide pas. Se traduit : `validated` dérivé devient une condition « toutes les cartes de la lane à tel état ». Tombe : les preuves éditables et leur revérification (activités du moteur) |
| Steps added at run time: the design DAG (#126) | Les sessions du processus créent des nœuds, le master les enregistre au journal de la lane ; étape génératrice ; flou, en construction, concret dérivés | tombe, se traduit | Un DAG de nœuds dans le core est un workflow dans le core. En V5, l'état d'une conception vit dans le processus (une carte wayfinder, des tickets) ; les questions qu'il pose au Directeur peuvent s'écrire au journal de la lane, dans un genre que son type déclare (une question, une réponse), comme le journal d'une carte (ADR 0022 D4) |

## 3. Les mots

| Mot de la v4 | En V5 |
|---|---|
| Lane, Lane branch | à redéfinir dans les mots de V5 (une brique ; une branche que son orchestrateur fait) |
| Lane master | l'orchestrateur de la lane : en V5, la session qui fait avancer ce qui la possède est un orchestrateur (celui d'une carte) ; le master est celui d'un board, qui veille sans conduire |
| Direction | le brief de la lane (ce qu'elle couvre, en mots), comme le brief d'une carte |
| Step, Gate, Generator step | tombent : un état et ses conditions, une décision |
| Release (of a card) | la sortie d'une carte ; le mot *release* est celui de l'instance pour ce qu'une lane peut être (`debussy lane release` se lirait « livrer la lane ») |
| Verdict, Proof set | déjà remplacés en V5 par la décision et les artefacts (ADR 0021) |
| Swimlane, couloir | à éviter : un seul mot, lane |

## 4. Ce que dit #144, et ce qui le contredit

#144 : « La lane n'est pas un owner : le Lane master est possédé par le board, la lane est sa portée. Le ledger n'a aucune trace de Lane
master (ni kind, ni custody). » Fait le 8 novembre, quand les natures d'owner formaient une liste fermée (Board, Carte, Directeur,
Session, `external`) et qu'aucune brique Lane n'existait. Depuis, l'ADR 0016 ouvre les natures d'owner sans toucher Session. Si le
master reste possédé par le board, le registre ne dit quelle lane il sert que par son nom ou son titre (le nom est libéré à
l'archivage) ; s'il est possédé par la lane (`lane:<id>`), le registre le dit par la clé, comme pour un orchestrateur (`card:<id>`) ou
un master de board (`board:<id>`).

## 5. Ce qu'on trouve, et ce qu'on ne trouve pas, dans le code de `v5`

- Aucune trace de lane dans le domaine, le CLI, la passerelle ni la console, hormis `CardLane`, `CardColumn.lanes`, `.board-lane`
  (un état dans une colonne) et un owner d'exemple `lane-2:self` dans un test de Session.
- Le board a déjà tout ce qu'un cycle demande (`model.py` : états, `from`, `when`, artefacts, décisions, `admit`, `moves`, `awaited`,
  `allow`) ; il ne le déclare que pour ses cartes.
- La carte lit ses sessions par l'interface de Session (`sessions.list(owner="card:12")`) et demande à son board (`Boards.admit`) :
  c'est le motif qu'une brique au-dessus de la carte suivrait.
- `Debussy.sweep()` passe les briques dans l'ordre ; la carte n'a pas de passe.
- Le test d'architecture exige d'une brique ses quatre endroits (domaine, CLI, passerelle, couche console) dès son entrée : une brique
  ne peut pas atterrir domaine seul.
- Depuis « Keep every brick's files inside it by one contract each » (#223), une brique nouvelle ajoute son propre contrat d'import
  (ses fichiers ne s'importent que de l'intérieur) en plus de sa couche.
- Depuis le type de carte (ADR 0022, #233), artefacts, décisions, genres de journal et orchestrateur se déclarent par type de carte
  (`[[types]]`) ; le board garde ses états, ses conditions, ses colonnes, son dépôt, son master. Une condition ne concerne que les cartes
  dont le type déclare ce qu'elle lit.
