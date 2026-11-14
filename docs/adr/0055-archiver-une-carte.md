# ADR 0055 — Archiver une carte : ce qu'on en garde, et qui l'archive

**Statut** : proposé (2026-11-12), décisions du Directeur au grill de la carte 63. Le cadrage et le plan parlaient d'un « 0050 » :
ce numéro était pris (la conversation avec un agent) ; 0055 est le premier libre. Amende l'ADR 0040 (voir son amendement).

## Contexte

Une carte finie reste sur son board, repliée, avec toutes ses sessions, tous ses artefacts et tout son journal. `Cards.archive` existe
mais personne ne le fait. Le Directeur veut que l'instance range les cartes finies toute seule et qu'il en reste l'essentiel, lisible.

## Les décisions

**D1. Une table d'instance, `[archive]`, opt-in.** `debussy.toml` dit `agent` (l'archiviste) et `after` (le délai passé à un état de
fin avant qu'il soit prévenu : `<n>m|h|d`, de 1 minute à 365 jours, 7 jours par défaut ; une grammaire à elle, `master_after` s'arrêtant
à 7 jours). Sans la table, rien ne change. Elle vaut pour **tous les boards** de l'instance, pas pour Meta seul. L'archiviste est un
agent que l'instance (ou le core) déclare, de la fonction `stage-master` ; un autre est refusé à la lecture du fichier, car le message
à un agent qui ne peut tenir le poste serait avalé en silence.

**D2. L'archiviste tient d'office le poste de stage master des états de fin.** Aucun balayage nouveau ni table : la passe de
`Cards.sweep` qui prévient les stage masters (ADR 0040) prévient l'archiviste d'une carte restée `after` à un état de fin, une fois par
entrée. Un état de fin qui nomme son propre `master` garde le sien : l'état dit plus que l'instance. Succès et échec sont traités
pareil. Au rattrapage (toutes les cartes déjà finies, à l'écriture de `[archive]`), au plus **3 cartes par passe**, les plus anciennes
d'abord : une constante de Card, pas une option. Pas de relance d'une carte prévenue et jamais archivée : l'archivage est idempotent,
la carte reste repliée à son état.

**D3. Ce qu'on garde : le journal, un récap et ses chiffres.** Le **récap** est écrit par l'archiviste (`debussy card recap`) : ses
mots, puis un bloc de chiffres que Debussy calcule (coût, durée, temps en travail, attente du Directeur et système, runs, artefacts
par type), jamais l'agent. Le journal reste entier. Le fichier vit dans le runtime (`<runtime>/media/cards/<id>/`), **hors de tout
dépôt versionné** ; une ligne `recap` du journal, genre du core, dit qui et quand ; le dernier fait foi. Distinct de la passation d'un
master (ADR 0042, D5), qui est la mémoire d'un poste à son successeur.

**D4. L'élagage des artefacts est un opt-in, et il ne se défait pas.** Ne garder que la dernière version de chaque type d'artefact est
une suppression : `debussy card prune` retire les fichiers des versions précédentes (un lien n'a pas de fichier et n'est jamais touché).
Il prend une carte **finie ou archivée**, **avec son récap**, sinon il est refusé. Un dépôt reste, avec « gardé : commenté » dans la ligne
`pruned` du journal, quand le **Directeur** l'a commenté : son commentaire parlerait d'une image qui n'est plus là. Un commentaire de
session (ADR 0033) ne protège rien. Relancé, il ne retire rien et n'écrit rien. `[archive] prune = true` (faux par défaut) gouverne
l'élagage **automatique** : c'est lui qui dit à l'archiviste d'élaguer. Le geste manuel, `card prune`, reste libre, que l'instance ait
choisi l'opt-in ou non : le Directeur l'a posé ainsi, à côté de l'automatique.

**D5. La brique exige le récap avant l'élagage ; archiver sans récap reste permis.** Le récap se garde avant tout ce qui ne se défait
pas : `Cards.prune` le demande. `Cards.archive`, lui, n'en demande aucun, le geste manuel du Directeur devant rester possible : l'ordre
« récap, élagage, archivage » est celui du message de l'archiviste, tenu par la brique pour ce qui est irréversible. Ni Session, Agent ni
Board ne nomment une commande de Card : le texte dit à l'archiviste est écrit par Card.

## Ce qui n'est pas décidé

L'élagage (D4) ; la note d'un sujet de l'instance master ; le board Meta de mauricio ; une relance d'une carte prévenue et non archivée.

## Amendement (2026-11-13, carte 74 « Agent du Core »)

*Proposé, à confirmer par le Directeur.*

**D6. Les consignes de l'archiviste sont de son agent.** Le Core écrivait deux textes pour lui : son premier brief (`prompts.archivist`,
« tu es l'archiviste… ») et, à chaque carte, la suite de gestes avec leurs commandes (relire, écrire le récap, élaguer, archiver : `_archiving`).
Ce sont des consignes (ADR 0017, A12) : elles passent dans un template `archivist` du paquet Debussy, que l'instance tire (ADR 0032, D6 bis),
et `[archive] agent` nomme un agent de l'instance, plus « de l'instance ou du Core ». Le message du Core garde la **donnée** (la carte, son titre,
l'état où elle est restée et depuis quand, livrée ou fermée, et si l'instance demande l'élagage : `[archive] prune`) et le pointeur
`Relis-la : card show`. L'ordre « récap, élagage, archivage » (D5) n'est plus écrit par le Core mais tenu par lui, comme avant, pour ce qui est
irréversible : `Cards.prune` refuse sans récap. Une instance qui n'a pas tiré le template a un archiviste générique, qui reçoit la donnée sans
savoir quoi en faire : l'attention le dit, comme pour tout poste non pourvu. D1 à D5 sont inchangés.
