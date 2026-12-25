# ADR 0041 — La routine : un board ouvre de lui-même, à intervalle régulier, une carte, sous conditions

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur. Vient de la carte 29 : un travail de fond récurrent
(par exemple l'hygiène d'architecture, toutes les demi-heures, si le quota le permet et que le board a de la place) n'est lancé que si
le Directeur y pense. Rien dans Debussy ne fait travailler un board « tout seul » ; une carte naît d'une main (le Directeur, une
issue armée). (Le cadrage la nommait ADR 0037 ; ce numéro est pris par la pause d'un état.)

## Les décisions

**D1. Une routine est déclarée par le board, dans son fichier.** `[[routines]]` de `boards/<id>.toml` : `id` (un mot, unique),
`label`, `every` (`"30m"`, `"2h"`, `"1d"` : de une minute à sept jours), `type` (celui de la carte ouverte ; le premier du board par
défaut, et un type qu'il déclare), `title` (une ligne), `brief` (le texte de la carte), et `[routines.when]` : `quota` (`ok` ou
`warn`, le niveau du quota au pire) et `places` (au moins ce nombre de places libres, de 1 à 99). Toutes les conditions sont
requises ; aucune : toujours. Le fichier est versionné : changer un intervalle est une décision de conception. La brique Board la
valide à la lecture, avec la place de la faute (`routines[0].every`), l'expose dans sa vue (`BoardView.routines`, `Rules.routines`),
et ne sait pas ce qu'est une carte. Un board qui déclare des routines déclare au moins un type de carte. Pas de cron ni d'horaires
ouvrés : au deuxième besoin.

**D2. L'action est une seule : ouvrir une carte.** Elle naît comme toute autre (son orchestrateur démarre, ou attend sa place si le
board est plein), à l'état de naissance de son type ; ce n'est pas la routine qui la fait avancer. Dire quelque chose au master
n'arrive qu'avec son deuxième usage.

**D3. La passe ouvre la carte d'une routine échue (`Cards.sweep`).** Une routine est échue quand l'intervalle est écoulé depuis la
dernière carte qu'elle a ouverte (aucune : elle l'est) **et** que rien ne la retient, dans cet ordre : elle est coupée (D5) ; Debussy
est en pause (`PAUSE`) ; sa dernière carte n'est pas finie (ni à un état de fin, ni archivée) ; l'intervalle ; le quota ; les places.
La passe est idempotente : répétée, elle n'ouvre qu'une carte. Jamais deux cartes d'une même routine en vol : pas d'empilement si le
travail est lent. **Rien n'est rattrapé** : l'intervalle se compte depuis la carte ouverte, quand la passe l'a ouverte ; une machine
éteinte une nuit ouvre une carte à son réveil, pas seize. Deux routines d'un board qui demandent la dernière place ne s'ouvrent pas
toutes les deux : chacune est jugée sur le board tel que la précédente l'a laissé.

**D4. La routine attend les places, elle ne fait pas la file.** `places` compte la capacité du board (ADR 0034) moins les cartes qui
travaillent et celles qui attendent leur tour ; un board sans limite a toujours une place. Une routine dont les conditions ne
tiennent pas n'ouvre pas de carte qui irait gonfler la file.

**D5. La carte née garde sa routine, et le journal le dit.** `cards.routine` (migration 27) la fixe à la création ; la première ligne
du journal est « née de la routine <id> », signée `engine:routine` (celle de la passe) ou du Directeur (D7). Le dernier
déclenchement n'est pas gardé à part : c'est la carte la plus récente de la routine, archivée ou non, lue dans `cards` (rien à
tenir en pas avec elle). L'interrupteur est, lui, un réglage de la machine, comme la capacité : une ligne `routine:<id>` de `card_off`
(board, what, depuis quand) ; sans ligne, la routine est allumée. `card_off` a repris `card_routine_off` (migrations 69 et 70, qui la copient puis la
suppriment) : l'interrupteur des masters (ADR 0040 et 0046, carte 56) en était le deuxième usage, il l'a généralisé (« Frugal »). Il coupe une routine sans éditer le fichier ; il ne dit rien du fichier.

**D6. Card ne nomme pas Account : le quota est une question que la racine lui passe.** `build.py` donne à `card.wire` une fonction
`quota(worst) -> bool` (`Accounts.within`) : le niveau du quota est au pire `worst`, un quota inconnu (`neutral`) l'étant de
tout niveau. Les mots `ok` et `warn` de la grammaire sont ceux des niveaux de l'Account ; Board ne les importe pas (une brique ne
nomme que celles en dessous). La pause de Debussy est celle des réglages (`settings.paused`).

**D7. Les bords.** `debussy board routines --id B` (déclarées, dernière carte, prochaine échéance, ce qui retient),
`debussy board routine run|on|off --id B --routine R` ; `GET /boards/{id}/routines`, `POST /boards/{id}/routines/{r}/run`,
`PUT /boards/{id}/routines/{r}` `{on}` ; une section « Routines » dans le rail de la page du board. Lancer à la main ignore tout
ce qui retient (conditions, carte en vol, interrupteur, pause : une carte née dans la pause attend sa fin) et s'écrit au nom de qui
la lance, le Directeur hors d'une session ; l'intervalle se compte alors depuis cette carte. Ce que retient une routine est une règle
du domaine, dite une fois par la brique (`RoutineState.held`, `why`, `next_at`) : la CLI et la console l'affichent. La lecture
(`Cards.routines`) lit le quota, donc la console la fait à part des cartes qu'elle relit sans cesse, et seulement pour un board qui
déclare des routines.

## Ce qui n'est pas décidé

Plusieurs actions (parler au master, déplacer une carte), des conditions d'horaire, un déclenchement par événement ; un historique des
déclenchements ratés ; que la routine ouvre sa carte dans un état autre que celui de naissance de son type. Deux passes qui tourneraient
en même temps (deux processus) pourraient ouvrir chacune une carte : la passe est unique dans la passerelle (ADR 0018 : l'identité et
l'exclusivité sont déclarées, non prouvées).

## Amendement (2026-12-01, carte 290 « réveiller un agent quand le board est vide »)

**D1 gagne une condition, `empty`.** `[routines.when] empty = true` : la routine n'ouvre sa carte que si le board est vide,
aucune de ses cartes n'étant ni à un état de fin ni archivée. Le sens est strict : une carte qui attend un verdict, mise de côté,
d'un type sans handler, ou une sous-carte rend le board non vide. `places` ne le dit pas (D4 : une carte au repos ne prend aucune
place, un board sans limite en a toujours une). Un booléen ; absent ou `false` : pas de condition.

**D3 : ce qui retient, dans l'ordre** : elle est coupée ; Debussy ou le board est en pause ; sa dernière carte n'est pas finie ;
l'intervalle ; **le board n'est pas vide** (`held = "nonempty"`, « le board compte n cartes ni finies ni archivées ») ; le quota ;
les places. Le board est jugé avant le quota, qui se lit hors du registre. Card dit combien de cartes vivent (`RoutineCards.live`),
Board juge : Card ne sait pas ce qu'est « vide ».

**L'usage qui l'a fait naître.** Une routine d'un type dont le handler est un agent de l'instance. Cet agent choisit une issue d'un
groupe du board, l'arme, puis clôt sa carte. Le board reprend seul, une issue à la fois : la carte armée occupe le board, et la
routine se tait jusqu'à ce que cette carte finisse. Le core ne livre que la condition ; l'agent, son brief et ses critères de choix
sont à l'instance (ADR 0017 A12). Aucun verdict sur ce trajet : le premier contrôle est la première gate du type de la carte armée.
Le Directeur garde l'interrupteur, les conditions et les filtres du groupe.

## Amendement (2026-12-24, carte 670 « garder un board actif en l'absence du Directeur »)

**D1 gagne une clé, `on`.** `on = false` : la routine naît coupée et n'ouvre rien tant qu'on ne l'a pas allumée. Absente : allumée,
comme avant.

**D5 : l'interrupteur dit qui et pourquoi.** Le registre (`board_routine_switch`, l'ancienne `board_routine_off`) garde les deux
sens : une ligne dit allumée ou coupée, par qui, quand et pourquoi, et l'emporte sur le fichier ; sans ligne, la routine est ce que
son fichier déclare. Une coupure prend une raison facultative d'une ligne (`debussy board routine off … --why`, `PUT {on, why}`) ;
recouper sans raison laisse la première, rallumer l'efface. L'état le dit (`off_by`, `off_by_name`, `off_why`, `off_at`, `why`) :
« coupée par <nom> : <raison> », ou « jamais allumée : son fichier la déclare coupée ». Les coupures d'avant restent des coupures,
sans auteur.

**D1 gagne une clé, `arms`** (carte 670, T3). `[routines.arms]` : `group`, un groupe d'issues du board, et `type`, un type que le board
déclare, les deux obligatoires : ce que sa carte peut armer (voir « L'armement » ci-dessous). Une routine sans `arms` n'arme rien.

**Une routine qui arme naît coupée**, quoi que dise `on` : seul le geste du Directeur l'allume (une ligne du registre posée par une
session ne compte pas). Et le groupe d'issues qu'`arms` cite est à lui seul : son label vaut son Go, une session qui le pose, le
change ou le retire est refusée (`DIRECTOR`).

**La borne va avec `arms`, elle n'est pas une condition `when`** : une condition qu'on peut oublier laisserait armer sans borne. Elle
est à l'instance, `[routines] live` de `debussy.toml` (ADR 0015), la même pour chaque board, lue à chaque jugement. Une routine qui
arme est retenue dès que le board compte ce nombre de cartes vivantes (ni à un état de fin, ni archivées ; au repos, de côté et
sous-cartes comprises), **celles que la routine a ouvertes non comprises** : la carte qui choisit ne prend pas la place de ce qu'elle
arme. Sans valeur qui se lise, la passe n'ouvre rien et la raison nomme la clé. « Lancer maintenant » passe outre, comme pour le reste.
La borne se juge à l'ouverture, pas à l'armement.

**D3 : ce qui retient, dans l'ordre** : coupée ; Debussy ou le board en pause ; **le board n'a pas le groupe d'issues d'`arms`**
(`group`) ; sa dernière carte pas finie ; l'intervalle ; le board pas vide ; **la borne** (`live`, « 20 / 20 cartes vivantes ») ; le
quota ; les places. L'état dit à la lecture chacune des conditions de borne, de places et de quota (`checks` : `id`, `held`, `have`,
`need`), même quand autre chose retient ; la passe s'arrête au premier frein et ne lit pas le quota pour rien.

**L'armement par une routine** (carte 670, T4). La session d'une carte ouverte par une routine n'arme que ce que sa routine dit : une
issue du groupe d'`arms`, sur son board, en carte du type d'`arms` (l'un et l'autre sous-entendus), avec sa raison d'une ligne
(`debussy card arm --board B --issue N --why "…"`). Le moteur refuse le reste : `ROUTINE_ARMS` (pas d'`arms`, autre groupe, type ou
board, routine retirée du fichier, armement depuis une PR), `NOT_IN_GROUP`, `WHY`, puis, dans la transaction qui écrit la carte,
`ARMED_ONCE` (la carte qui choisit en a armé une, archivée ou non) et `ALREADY_CARDED` (l'issue a eu une carte, même archivée). Un
armement refusé ne consomme pas le droit. Le Directeur et les autres sessions arment comme avant, les sessions d'une carte armée par
une routine comprises. Une sous-carte de la carte qui choisit est tenue par la même règle, et partage son unique armement.

**La carte armée** garde la carte qui l'a choisie (`cards.picked_by`, card.SCHEMA_V34) et sa routine ; la raison est dans les données
de sa ligne `created`. Elle n'est pas « la dernière carte » de la routine, qui rouvre pendant qu'elle travaille, et elle compte parmi
les cartes vivantes que la borne lit.

**D7 : une routine qui arme s'allume et se lance par le Directeur seul** (`DIRECTOR` pour une session) : sinon la carte qui choisit se
relancerait en passant outre la borne. La couper reste ouvert à toute session.
