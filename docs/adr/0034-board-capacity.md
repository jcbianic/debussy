# ADR 0034 — La capacité d'un board : combien de cartes travaillent en même temps, les autres attendent leur tour

**Statut** : proposé (2026-11-09), en attente de la confirmation du Directeur. Vient de sa demande (carte 11) : « définir pour un board
une capacité, un nombre de cartes actives en même temps », « l'afficher et la changer depuis le board lui-même », « la v4 avait quelque
chose de similaire » ; puis, au verdict de cadrage : « on peut déposer une carte même si la capacité est pleine, c'est juste qu'elle
attend son tour ».

## Le contexte

Un board laissait travailler autant de cartes qu'on en déposait. La v4 limitait les sessions de la machine (des slots, une file
d'attente avec sa raison, un levier avec son aperçu : « 6 → 4 : 2 sessions passeront en file »). La gate souple de Session (ADR 0013)
fait déjà attendre un *run* qui n'a pas de place ; elle ne sait rien des cartes, et Session ne nomme aucune brique au-dessus (ADR 0016).

## Les décisions

**D1. La capacité est un réglage du board, gardé par le grand livre (`board_capacity`), pas par son fichier.** Un nombre de 0 (aucune
limite, le défaut : aucun board existant ne change) à 99. Comme le chemin du clone et les groupes d'issues (ADR 0029), c'est un
réglage de cette machine que le Directeur retouche souvent, pas la grammaire versionnée de `boards/<id>.toml`. La brique Board le
garde (`Boards.set_capacity`, `Boards.capacity`) et le dit dans sa vue ; elle ne sait pas ce qu'est une carte active.

**D2. Une carte est active quand son orchestrateur travaille, qu'elle n'est ni à un état de fin ni archivée.** Travailler : un run, une
gate qui le retient, une sous-session en cours ou qui attend sa place, ou un message à lire. *Amendé (carte 49)* : un orchestrateur au repos (son run est fini)
ne consomme rien, la carte ne tient plus de place, même quand elle attend le Directeur ; réveillée par un message ou une décision, elle
travaille de nouveau sans attendre de place (la limite est molle, comme pour les autres messages : rien n'est refusé ni arrêté). Une carte dont le type ne donne pas d'orchestrateur
ne compte pas : ce n'est pas du travail confié à un agent. La brique **Card** le calcule, une fois, dans sa vue (`CardsOnBoard.turns` :
la capacité, les cartes actives, la file).

**D3. Une carte se dépose toujours ; si le board est plein, elle attend son tour.** Elle est créée entière (cadrage, journal,
déplacements) mais son orchestrateur ne part pas. La file est par ordre d'arrivée (le numéro de la carte), sans passe-droit ; son
rang se lit sur la carte (`CardActivity.turn`). Aucun déplacement n'est refusé pour cause de capacité : la capacité gouverne qui
travaille, pas où va une carte. `Cards.sweep`, la passe de la brique (branchée à `Debussy.sweep`), démarre les plus anciennes quand
une place se libère ; la création en fait autant pour la carte qui naît. Faire démarrer à la main l'orchestrateur d'une carte qui
attend (`card relaunch`, `card tell`) est refusé (`QUEUED`) : ce serait passer devant.

**D4. `queued` s'étend.** L'activité `queued` (ADR 0023) dit désormais aussi « le board est plein et la carte attend son tour »
(`turn` > 0), en plus de « une gate souple retient son orchestrateur ». `unstarted` reste pour une carte qui a une place et pas encore
son orchestrateur (la pause l'a refusé) : la passe le démarre dès que la pause est levée.

**D5. Baisser la capacité n'interrompt rien, et elle se règle d'une carte à la fois, sur le board.** Sous le nombre de cartes actives,
plus aucune ne démarre jusqu'à repasser sous le plafond ; les cartes actives sortent en finissant. Un plus et un moins posés à côté de
la pastille qui montre les places (au verdict de validation : « un plus et un moins directement à côté de la pill ») règlent la capacité
d'un cran, sans levier ni aperçu : l'effet d'un cran se lit aussitôt sur les places et sur la file.

## Ce qui n'est pas décidé

Une capacité par état ou par type de carte ; réordonner la file ou passer devant ; interrompre une carte active ; l'historique des
changements de capacité. Chacun attend son second usage. La limite est molle : deux créations simultanées de deux processus peuvent
dépasser le plafond d'une carte (la passe ne démarre rien de plus tant que le compte le dépasse).
