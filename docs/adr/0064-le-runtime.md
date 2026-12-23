# ADR 0064 — Le runtime : le Debussy qui tourne sur un host, à part de l'instance

**Statut** : accepté (2026-11-14), confirmé par le Directeur. Vient de la revue des modules `host` et `instance` (« l'instance a
besoin d'être repensée ») et de l'inventaire de ce qu'elle demande à Git (issue #604). **Amende** l'ADR 0015 (le mode dev disparaît ; le
canal, l'épingle, la mise à jour et le redémarrage passent au runtime). **S'appuie** sur l'ADR 0062 (le journal, un module) et sur
l'ADR 0063 (le module Git) : pour Debussy lui-même, c'est le runtime qui demande quelque chose à Git, à travers ce module.

## Le contexte

Le module `instance` portait quatre choses dont une seule était l'instance : sa définition (nom, icône, Product, raccourcis), le
Debussy qui tourne sur la machine (sa version, son checkout, le mode dev, les versions disponibles, le cycle de redémarrage et de mise
à jour), la question « le Product répond-il ? » (partie avec l'ADR 0063) et le poste d'Instance Master. C'est la deuxième qui
faisait connaître Git à l'instance, et la table `instance_mode` qui faisait de « tourner sur cette machine » une affaire de
l'instance. Or la même instance tourne sur plusieurs hosts, chacun à sa version.

## Les décisions

**D1. Le runtime est le Debussy qui tourne pour une instance sur un host** (glossaire : *Runtime*). Il tient la version qu'il fait
tourner, les versions que son canal lui offre, et son propre démarrage, redémarrage et mise à jour. Un module du domaine qui ne nomme
aucune brique, ni l'instance : celle-ci le lit. L'instance garde sa définition et sa configuration, celle du runtime parmi elles.

**D2. Le mode dev disparaît.** Plus de table `instance_mode`, plus de `debussy instance dev`, plus de relais des commandes vers un
checkout, plus de mises à jour par commits. Le canal `nightly` en tient lieu : le Directeur fusionne, tague un nightly, et son instance
s'y met à jour. Lancer Debussy depuis ses sources (`debussy test`, l'e2e) reste un outil de test, pas un runtime : il n'a pas de canal
et ne propose aucune mise à jour.

**D3. Le canal est la configuration du runtime, écrite dans le dépôt de l'instance** (une table `[runtime]` de `debussy.toml`), pour
que tous les hosts suivent le même. L'épingle reste dans `pyproject.toml`, que `uv sync` lit : une seule vérité de la version.

**D4. Le runtime se met à jour seul.** Il voit qu'il tourne en 0.3.0 et que son canal offre 0.4.0, le propose ; le Directeur accepte ;
le runtime réécrit l'épingle, synchronise, redémarre, puis **commite et pousse** l'épingle dans le dépôt de l'instance. Mettre Debussy à
jour n'est pas le travail d'un agent (ADR 0063, D3) : ce commit est celui de Debussy. Un push refusé (un autre host a poussé
entre-temps) n'est pas fusionné : le runtime échoue et le dit.

> *Amendement du 2026-12 (carte 331) : le runtime ne commite plus l'épingle et ne la pousse plus. Mettre à jour, c'est écrire
> l'épingle et son `uv.lock` au brouillon et le publier : la PR « Pin Debussy N+1 » est fusionnée, puis `align` fait la bascule
> (D5). Le stage `pinning`, `Cycle.pin_failed` et `publish_pin` partent (D4 bis, D4 ter). Une publication refusée laisse l'épingle au
> brouillon et Debussy sur N. Une synchronisation qui échoue après la fusion fait sortir `align` en échec, Debussy reste sur N et le
> dit ; la sortie est une mise à jour vers N (D6), c'est-à-dire une PR qui ré-épingle N.*

**D5. Le runtime tient le dépôt de l'instance aligné sur son distant, en avance rapide seulement.** Il consulte le distant comme il
consulte les tags de Debussy ; quand le distant a avancé (une épingle poussée par un autre host, une définition changée), il tire. Il
ne fusionne jamais : un arbre modifié ou des commits divergents arrêtent l'alignement, que l'attention signale. Un host B qui tire une
épingle à 0.4.0 en tournant en 0.3.0 se met à jour sans recommiter.

> *Amendement du 2026-12 (carte 331) : D5 est réalisé par `debussy instance align`, un verbe du module de l'instance, qui recharge
> boards et agents ; le runtime n'y fait que la bascule. Ce verbe est appelé par le Directeur ou par une session (le lander), pas
> encore périodiquement. Il refuse une racine qui n'est pas sur la branche par défaut, qui a des commits absents du distant, un fichier
> suivi modifié, ou un fichier non suivi dans la définition ; puis il fetche, avance en avance rapide seulement, et si l'épingle ou le
> verrou ont bougé, prend le chemin de la mise à jour vers la version épinglée, sans ré-épingler ni commiter. Une fusion vaut accord
> de mise à jour, redémarrage compris (décision 3 de la carte). L'attention qui signalerait un alignement arrêté n'est pas construite.*

> *Amendement du 2026-12-23 (carte 652) : `align` se demande aussi depuis la console (`POST /instance/align`, le Directeur ou une
> session). Sans `follow`, il demande la mise à jour au `debussy start` qui tourne, et refuse avant d'écrire s'il n'y en a pas
> (`NO_TAKER`). Il n'écrit l'issue d'une publication que lorsqu'il en termine une.*

**D6. Revenir en arrière est une mise à jour vers un tag plus ancien du canal, et le registre revient avec.** Avant chaque mise à jour,
le runtime copie le registre ; revenir le restaure. Ce qui s'est passé sur la version quittée est perdu : une perte bornée au temps
passé sur le nightly cassé, et la seule façon de revenir sur un code plus ancien que les migrations du registre.

**D7. Le runtime ne nomme personne : il écrit dans son journal, l'instance lit** (ADR 0016 : un module du bas n'appelle pas vers le
haut). Ses lignes : chaque démarrage qui suit un changement, chaque redémarrage, chaque mise à jour (de quelle version à quelle
version), chaque retour, chaque échec et pourquoi. Le journal est celui du module Journal (ADR 0062), le runtime un propriétaire comme
un autre.

**D8. Un démarrage est un changement quand la version de Debussy ou le commit du dépôt de l'instance diffère de ceux du démarrage
précédent.** Il couvre la mise à jour, l'alignement, le redémarrage après un changement de définition, un `uv sync` fait à la main. Sur
une telle ligne, l'instance demande à son Instance Master de vérifier que tout répond et d'adapter ce qui doit l'être. Un redémarrage où
rien n'a bougé ne réveille personne.

## Amendement du 2026-11-15 — la mise à jour d'un Debussy installé, depuis la console (carte 12)

Le Directeur a dit Go : D4 et la première moitié de D6 sont réalisés ; le reste (D5, la restauration de D6) reste à faire. Elle se
pose sur `Runtime.repin(sync)` de la tranche 2 (#626), dont elle garde les noms et les refus (`NO_PIN`, `UP_TO_DATE`).

**D4 bis. Une mise à jour se fait en deux temps, et se suit par étapes.** *Préparer*, Debussy servant : copier le registre (D6), réécrire
l'épingle (le tag `vX.Y.Z` de `debussy-cli` dans le `pyproject.toml` de l'instance) et synchroniser (`uv sync`), ce que fait
`Runtime.repin(sync, version)`, puis poser les sources de la console suivante
à côté de celle qui sert et la construire à côté. Puis *basculer* : arrêt d'une seconde, ré-exécution sur le nouveau code, migrations,
puis *épingler* : commit et push de l'épingle par le module Git seul (ADR 0063), les fichiers `pyproject.toml` et `uv.lock` et aucun
autre. Le cycle (`runtime/cycle.py`) dit l'étape (`preparing`, `ready`, `switching`, `pinning`), que la console suit ; la version visée
voyage sur la requête `UPDATE` (2ᵉ ligne) et dans l'enregistrement `RESTARTED`, dont le format reste lisible par l'ancien code (champs
nouveaux, avec défaut). La version se choisit parmi celles que le canal offre au-dessus de celle qui tourne, la dernière par défaut ;
un `pyproject.toml` qui n'épingle pas par un tag est refusé d'emblée (`NO_PIN`), une version que le canal n'offre pas aussi
(`BAD_VERSION`), un checkout qui en demande une également (`BY_COMMITS` : il a des commits, pas de versions).

**D4 ter. Un pas qui échoue défait ce qu'il a fait ; un push refusé se dit sans défaire la mise à jour.** Avant la bascule, l'échec de la
synchronisation remet l'épingle et resynchronise (`repin`) ; l'échec d'un pas qui la suit (la console à côté) re-épingle la version
qui tournait (`repin(sync, avant)`, un retour en arrière est une mise à jour vers un tag plus ancien, D6) et repose les sources de sa
console : Debussy continue comme avant et dit pourquoi. Après la bascule, la mise à jour a eu lieu : un push que le distant refuse n'est pas défait ni
fusionné, le cycle reste réussi et porte `pin`, la raison, que la console montre en avertissement.

**D6 bis. La sauvegarde est faite, la restauration pas encore.** `<runtime>/backups/debussy-<version qui tournait>.sqlite`, une copie
cohérente (l'API de sauvegarde de SQLite sur la connexion ouverte), reprise à chaque mise à jour depuis cette version. Rien ne la
restaure encore, ni ne purge les anciennes. Une restauration ne redonne jamais un numéro de carte (carte 322) : au câblage, le
compteur des cartes est remonté au-dessus du plus grand `cards/<n>` ou `.cards/<n>` présent sur la machine ; une carte qui n'a
laissé que des artefacts n'est pas couverte.

## Amendement du 2026-11-21 — seul le Debussy de l'instance migre son ledger (carte 72)

**D9. Le ledger d'une instance n'est migré que par le Debussy que cette instance épingle, au démarrage ou à la mise à jour.** Une
branche qui ajoute une migration, lancée sur le ledger d'une instance (#610), le migrait sous le Debussy qui tourne, et l'instance
n'a plus démarré. Trois refus, chacun posé après un cas réel, tiennent le plancher :

- `LEDGER_BEHIND` (#753) : toute ouverture du ledger qui n'est pas `build.init_ledger` refuse un ledger en retard sur son code, sans le
  toucher ; seuls `debussy start` et `debussy update` migrent. Le message dit la sortie : un ledger à soi
  (`DEBUSSY_RUNTIME=$(mktemp -d)`).
- `LEDGER_NOT_ITS_DEBUSSY` (#762) : une instance qui installe son Debussy (un `.venv` dans son dossier) refuse qu'un autre code, un
  checkout, migre ou démarre sur son ledger.
- `NOT_ITS_DEBUSSY` (#804, carte 77) : une session dont le CLI n'est pas sous la racine du moteur que le ledger nomme est refusée dès
  qu'une commande tourne ici ; jamais pour le Directeur.

Les trois sont des refus (exit 3). La preuve de bout en bout est celle de la CLI : `debussy card list`, sur un ledger à une migration
de retard, sort en 3 avec `LEDGER_BEHIND` et la sortie de secours, et le ledger reste à la même version
(`core/cli/tests/test_ledger_floor_cli.py`). Le travail d'une carte sur Debussy ne rencontre plus ces refus : son environnement ne porte
plus le contexte de l'instance (ADR 0075), et `debussy test` tourne sur un runtime à lui.

## Ce que le runtime demande à Git

Les verbes d'une intention, jamais une commande composée par l'appelant : les tags que publie le dépôt de Debussy ; sur le dépôt de
l'instance, le distant a-t-il avancé, tirer en avance rapide (refusé sur un arbre modifié ou divergent), commiter l'épingle, pousser
(refusé s'il n'est pas en avance rapide). Le `run(checkout, *args)` du module Git, qui laisse l'appelant parler git, et `PULL`, que la
CLI compose, perdent leurs derniers usages avec le mode dev et la mise à jour lancée par la CLI.

## Options écartées

- **Installation** comme nom : le runtime dit ce qui compte, ce qui tourne ; et le dossier des Data s'appelle déjà ainsi dans le code
  (`<runtime>/`), qui devient simplement le dossier du runtime.
- **L'épingle dans `debussy.toml`** : deux vérités de la version, `uv sync` ne lisant que `pyproject.toml`.
- **Un réveil de l'Instance Master à chaque démarrage** : une session payée à chaque `debussy start` pour un démarrage où rien n'a bougé.
- **Pas de retour arrière, corriger vers l'avant** : laisse une instance cassée jusqu'au nightly suivant ; et **revenir seulement sans
  migration** : la règle tombe justement quand on en a besoin.
- **Le module Git dans le noyau** : l'ADR 0063 le place à côté de Session, avec sa garde ; le runtime s'en sert.

## Amendement du 2026-12-11 — ce qu'une version demande à l'instance : les notes du paquet (carte 455)

Une montée de version qui retire une forme (carte 318 : le bloc `[persona]`) laissait des agents sans visage et un refus « clé inconnue »
qui ne disait pas quoi faire. `debussy update notes [--from V] [--to V]` rend ce que les versions entre `V` et `--to` demandent à
l'instance, à lire par l'agent steward avant et après la montée (`Runtime.notes`).

- **Les notes sont une donnée du paquet** : `debussy/runtime/notes.toml`, cumulatif, empaqueté avec le runtime, écrit dans la pull request qui
  casse et relu avec elle. Ni les releases GitHub (il n'en existe aucune, et une nightly est taguée par un automate), ni les messages de tag.
- **Une note, un geste**, en français comme les refus du core : ce qui est refusé, les gestes un à un, comment vérifier. Jamais une commande git.
- **La clé d'une note** est la première version, dans l'ordre des versions, au-dessus de toutes celles qui n'ont pas le changement. Une
  nightly publiée après une stable porte le numéro de celle-ci : la clé de la nightly qui a cassé (`0.2.0-nightly.20`) classerait la note sous la
  `0.2.0` stable, qui ne l'a pas, et la lui cacherait. Le coût est accepté : un saut d'une nightly à la suivante peut ne pas voir la note, et une
  instance déjà migrée peut la recevoir en trop, sans effet.
- **Un `--to` au-dessus de la version qui tourne** se lit dans le `notes.toml` du tag `v<to>` du dépôt amont, par le module Git (une copie
  partielle gardée sous le runtime, un blob, 30 s au plus par appel). Si l'amont ne répond pas, la commande rend les notes que le paquet connaît
  et dit sur stderr ce qui manque (`partial`), avec le code 0.
- **La règle** (AGENTS.md) : une pull request qui fait refuser ce qu'une version publiée lisait écrit sa note, et son refus renvoie à
  `debussy update notes`.

## Amendement du 2026-12-15 — `debussy start` attend léger : le guetteur

Une fois tout levé, `debussy start` ne faisait plus que regarder, toutes les demi-secondes, ses services et trois fichiers (`RESTART`,
`UPDATE`, `PUBLISH`), en gardant chargées toutes les briques importées pour démarrer : ~70 Mo résidents pour la vie de l'instance.

- **Il devient le guetteur** (`debussy_cli/_wait.py`) dès que rien n'est à faire : un `exec` du même processus (même pid, que
  `debussy.pid` et `debussy stop` connaissent, même terminal, les services restent ses enfants) vers un programme de la seule bibliothèque
  standard, qui n'importe rien de Debussy : ~13 Mo.
- **Le guetteur arrête tout lui-même**, comme `start` l'aurait fait et avec ses mots, qu'il reçoit tout faits : sur un arrêt (Ctrl-C,
  `debussy stop`, un terminal fermé : 0) et sur un service qui s'arrête (1). Un arrêt ne recharge donc rien.
- **Une demande relance `start`** dans le même processus, les services remis en main (`DEBUSSY_START_ADOPT`, retiré de l'environnement
  avant tout lancement) : redémarrer, mettre à jour ou publier demande Debussy entier, et coûte le temps de le recharger (~0,7 s). Le
  guetteur s'éveille quand un fichier de demande *bouge* par rapport à ce que `start` a vu (`stat`), jamais parce qu'il est là : une
  demande que `start` n'a pas pu prendre ne le réveille pas en boucle. Les fichiers du cycle sont nommés par le cycle seul
  (`Cycle.requests`).
- **Les arrêts sont bloqués pendant chaque `exec`**, dans les deux sens, et débloqués là où ils sont traités : un Ctrl-C pendant la
  relance attend, il n'est ni perdu ni fatal (un processus tué là laisserait ses services orphelins).
- **Un `start` relancé reprend les services là où ils tournent** : la remise en main porte leur site (adresses, ports et leur origine,
  porte des runners), jugé quand ils ont démarré, et c'est contre lui qu'un redémarrage juge la définition relue, comme sans guetteur.
  Une définition relue qui demande d'écouter là où il ne faut pas (ADR 0107 : toutes les interfaces, une adresse publique…) est refusée,
  dite, et les services redémarrent sur le site qui tournait, jamais sur l'adresse refusée.
- **Un `start` relancé relit la définition** sur le même runtime, comme un redémarrage la relit. Si elle ne se lit plus, il n'a pas
  d'ancienne définition sur laquelle redémarrer : Debussy continue tel quel, un redémarrage ou une mise à jour demandés échouent et le
  disent, une publication attend qu'un geste la redemande.
- **La remise en main a une version** : les paquets peuvent changer sous un `start` qui tourne (une mise à jour qui échoue après sa
  synchronisation, un checkout tiré). Un `start` qui ne la lit pas ne la prend pas : il arrête tout ce qu'elle nomme, retire le fichier
  de pid, le dit, et sort sur 1 ; `debussy start` relance tout.
