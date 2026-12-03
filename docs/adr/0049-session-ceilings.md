# ADR 0049 — Les plafonds de Session : des réglages du grand livre

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 62 : que le Directeur règle depuis la
console, sans redémarrage, le plafond de sessions simultanées et un plafond de budget. S'appuie sur l'ADR 0014 (D1, amendé : les variables
d'une brique), l'ADR 0016 (une règle reste dans sa brique), l'ADR 0018 (l'identité est déclarée, jamais prouvée), l'ADR 0034 (D1 : un réglage
de la machine vit dans le grand livre ; D5 : baisser ne coupe personne). Les numéros 0044 (la demande d’artefacts) et 0045 (le prototype) sont pris sur `v5`.

## Les décisions

> **Amendé par l'ADR 0106 et la carte 225 (T5a).** Les plafonds, le budget et le rythme se comptent **par atelier** : `session_ceilings`
> a une ligne par atelier (`runner`, `''` le siège), l'ancienne ligne unique (`id` = 1) devenant celle du siège. `DEBUSSY_CAP` ne vaut que
> pour le siège. D3 : seul le Directeur d'un atelier règle le sien, n'importe quel Directeur celui du siège, et le réglage se signe sur
> sa ligne (`set_by`, `set_at`) ; le droit est `may_set_ceilings`. D5 : le budget compte les runs de l'atelier, non ceux de l'instance.

**D1. Les plafonds sont une ligne du grand livre.** La table `session_ceilings` (`id` = 1, `cap`) est celle de la brique Session, que son
store seul écrit : le plafond de sessions est à Session (c'est la porte `CAPACITY` qui le lit), et ce réglage est celui de cette machine, que
le Directeur retouche souvent, comme les capacités d'un board, pas celui du fichier `debussy.toml`, versionné. Pas de ligne, ou un `cap` nul :
rien n'a été réglé.

**D2. Précédence : le grand livre, puis `DEBUSSY_CAP`, puis 4.** Ce réglage amende l'ADR 0014 D1 : la variable d'une brique, lue par elle dans
`settings.env`, peut n'être que sa **valeur initiale**. `Sessions` garde la valeur de l'environnement (et dit si elle en vient) ; la porte lit
le grand livre à chaque décision, `tell` comme passe. `Ceilings.cap_source` dit d'où vient la valeur (`ledger`, `env`, `default`) ; rendre
la main (`reset_cap`) remet le plafond à l'environnement. Un ancien grand livre n'a pas de ligne : rien ne change à la mise à jour.

**D3. Le Directeur règle, tout le monde lit.** Écrire est refusé à une session (`DIRECTOR_ONLY`, exit 3, HTTP 409) ; lire est ouvert, une
session qui veut savoir si elle sera retenue le peut. Le droit s'écrit dans Session (`ceilings_director_only`). C'est une garde contre l'erreur, pas une frontière de sécurité (ADR 0018). La passerelle passe le
Directeur, sous sa porte (ADR 0027) ; la CLI, l'appelant déclaré.

**D4. Un plafond gouverne ce qui démarre.** Baisser le plafond n'arrête aucun run : il retient ce qui démarrerait, qu'une passe livre quand
une place se libère ou qu'on le relève (ADR 0034 D5). Le plafond est borné de 1 à 99 (`CAP_MIN`, `CAP_MAX`, la vue les porte : la console
ne les copie pas) ; 0 ne serait pas un plafond mais une pause, que le Directeur a déjà. Les bornes sont écrites deux fois : `CAP_MIN`/`CAP_MAX` (le domaine, qui valide avant d'écrire) et la contrainte SQL
`CHECK (cap BETWEEN 1 AND 99)` de la migration, qui est la **borne dure** : une migration ne se réécrit pas, changer une borne en demande une nouvelle.
`DEBUSSY_CAP` est tenue aux mêmes bornes : hors d'elles, `wire` refuse de démarrer et nomme la variable.

**D5. Le budget (livré par la carte 62, tranche 3).** Un montant en dollars sur une période glissante (24 h, 7 j, 30 j), pour
l'instance seule, appliqué par une porte douce `BUDGET` après `PAUSE` et `CAPACITY` : le message est gardé, la passe le livre quand le montant
est relevé, levé, ou que la fenêtre se vide. Il s'appuie sur `runs.cost_usd`, que Claude Code ne dit qu'à la fin d'un run : le dépassement
est borné par ce qui tourne déjà, et rien n'est interrompu. Pas de budget par board ni par carte : Session ne les connaît pas (ADR 0016).
Livré : la table `session_ceilings` gagne `budget_usd` et `budget_period` (`SCHEMA_V9` ; les deux nuls, ou pas de ligne : aucun budget, rien ne change à la mise à jour) ;
la période se dit `day`, `week` ou `month` (1, 7, 30 jours glissants, `day` quand elle n'est pas dite), le montant est d'au moins un centime. `spent` somme
`runs.cost_usd` des runs commencés dans la fenêtre : un seul calcul par passe et par `tell`, sous le verrou, jamais pendant un appel au runner ; un run compte tout
entier à son départ, pour rien tant qu'il n'a pas dit son coût. La porte dit : « budget atteint : 12,40 $ dépensés sur 24 h pour 10 $ : en attente ». Le montant est arrondi au
centime à l'écriture (10,004 devient 10), pour que la porte et ses mots parlent du même nombre.
Livré aussi (tranche 4) : le rail des Sessions pose le budget (montant, période, « Sans budget ») et dit à l'écran que la dépense compte les runs terminés ; l'instance lit
`Sessions.capacity().budget_held` (`Upkeep`, puis `Keeper`: Instance lit Session, jamais l'inverse) et ajoute à ce qui attend le Directeur une ligne « Budget atteint : rien de
nouveau ne démarre » (ton `warn`, sans acte : il relève ou lève le budget dans le rail).
Voulu : une période seule n'est pas réglable (`{"period": "week"}` est `INVALID CEILINGS`) : changer la période d'un budget redit le montant, comme le fait le formulaire. Le journal
d'un message gardé ne porte pas le code de la porte (`BUDGET` pas plus que `CAPACITY`) : c'est le `why` qui dit pourquoi il attend.
Non mesuré : `capacity()`, `ceilings()` et l'état de l'instance refont la somme de `runs` à chaque lecture, sans index sur `runs(started_at)` ; il viendra (une migration) si la mesure sur une base réelle le demande.

**Amendé par l'ADR 0085** : une porte douce `PACE` vient après `BUDGET` (le rythme du quota, réglé par le Directeur), lue par un rappel de la composition.

## Écarté

- Une clé `[limits]` de `debussy.toml` : le fichier est versionné, ces réglages sont ceux de la machine.
- Une clé/valeur générique : une ligne et des colonnes typées disent ce qui se règle, et une contrainte les borne.
- Que `DEBUSSY_CAP` disparaisse : un terminal, un test, un e2e le posent, et il reste la valeur d'une instance neuve.
- Le mot « limits » : `SessionLimits` nomme déjà ce qu'un appelant peut saisir ; ces réglages s'appellent `Ceilings`, « plafonds » à l'écran.

## Complété (2026-12-03, carte 334) : le budget de session et le plafond cloud (ADR 0115, D8)

- **Le budget de session** est ce qu'une session d'un harnais cloud peut coûter en tout, appliqué par la plateforme, qui l'arrête là.
  Il est obligatoire pour lancer (`DEBUSSY_MANAGED_BUDGET`, sans défaut). Ce n'est pas le budget de D5, qui retient des messages ;
  celui-là compte aussi le coût cloud, qui arrive par `Summary.cost` sur les runs du siège.
- **Le plafond cloud** compte les runs des harnais cloud, à part (`DEBUSSY_CLOUD_CAP`, 1 par défaut, aux bornes de D4) ; un tel run ne
  compte pas contre le plafond du siège. C'est une barrière souple, comme `CAPACITY`.
- **Des variables de l'instance, contrairement à D1**, dans cette tranche : sans écran, une ligne du ledger n'aurait personne pour la
  poser. Elles y passeront avec leur écran, avec la précédence de D2.
