# ADR 0035 — La chronologie d'une carte : son journal raconté dans le temps, en cinq temps

**Statut** : proposé (2026-11-09), à confirmer par le Directeur. Vient de sa demande : « le journal a besoin d'être totalement repensé,
et d'avoir une visualisation probablement plus alignée sur ce que faisait la V4 dans le détail d'une carte » ; ses choix : la carte
d'abord, une phase par état du board, trois temps comme la V4, le journal du board inchangé pour l'instant.
*Amendé le 2026-11-22 (le Directeur, carte 108)* : cinq temps au lieu de trois (D2), les jobs de la carte en lignes de ses phases (D3) et lus dans la file (D4) ; le titre dit « cinq temps ».
*Amendé le 2026-12-13 (carte 513)* : le total s'arrête à l'entrée de la carte dans l'état de fin où elle repose, et le temps qui suit se lit à part (D1, D2).

## Contexte

Le journal d'une carte est la seule vérité sur elle (le glossaire). Depuis l'ADR 0025, la page d'une carte est un tableau de bord :
son **parcours** dit combien de temps elle a passé à chaque état, dans l'ordre du board, et le **Directeur** a attendu en tout ; son
journal est une liste de lignes par jour. Mais on n'y voit ni où le temps est passé (le travail des sessions, l'attente du
Directeur, le reste), ni ce qui a coincé, ni ce que coûte chaque passage. La V4 le montrait dans le journal d'une carte : « où est
passé le temps » (travail, attente du Directeur, système), une frise de ses phases, chacune aussi longue que sa durée, dépliée en ce
qui s'y est passé, et ses frictions. La V4 tirait ses phases d'une ligne `phase` que l'orchestrateur écrivait.

## Décisions

**D1. Une phase par état traversé.** La chronologie (`Cards.timeline`, `debussy card timeline`, `GET /cards/{id}/timeline`) découpe
la vie de la carte par les lignes `state` de son journal : une phase va de la ligne qui l'a mise dans un état à la suivante, la
dernière jusqu'à la fin de la carte (maintenant, ou quand elle a été archivée). Amendé (carte 513) : le **total** ne court que jusqu'à
l'entrée de la carte dans son état de fin (le premier de la dernière suite d'états de fin) ; ce qui suit (post-mortem, nettoyage) est
compté à part (`after_s`), les phases ouvertes depuis cette entrée portant `after`. Le board en donne le libellé. Rien de nouveau à écrire
pour l'orchestrateur : ce qu'il fait déjà (déplacer la carte) suffit.

**D2. Cinq temps, qui font toujours le total** (arrêté à l'entrée dans la fin, hors `after_s`), sur la carte et sur chaque phase (amendé le 2026-11-22 : il y en avait trois, sans la file
ni l'exécution des jobs). À chaque instant la carte est dans **un seul** temps, le premier qui s'applique, dans cet ordre :
1. **attente du Directeur** (`wait`) : tant que la carte attend une décision `by = "director"` (ce que son board dit, `Boards.awaited`,
   rejoué après chaque ligne du journal), du dépôt qu'elle demande jusqu'à ce qu'elle soit prise, et tant qu'il l'a mise de côté
   (ADR 0059) ;
2. **travail** (`work`) : un run d'une des sessions que la carte possède, ou de leurs sous-sessions, tourne, hors de cette attente, et
   **cette session n'attend pas l'un de ses propres jobs au premier plan** ;
3. **exécution des jobs** (`job_run`) : au moins un job de la carte tourne, hors de ce qui précède ;
4. **file des jobs** (`job_queued`) : au moins un job de la carte attend sa place dans la file, hors de ce qui précède. Ce n'est pas
   l'attente d'une place sur le board (ADR 0034 et 0036), qui reste dans le système ;
5. **système** (`system`) : le reste (capacité du board pleine, sessions au repos, carte laissée de côté).

*La règle de blocage* : un job qui n'est pas détaché (`--detach`) bloque la session qui l'a demandé, de sa demande (`requested`) à sa fin
(`ended`, ou maintenant), et elle seule. Le travail est, sur les runs, le temps de chaque run moins celui où sa session est bloquée,
jamais celui d'une autre : une délégation qui travaille pendant le job au premier plan de son handler, ou pendant un job détaché, reste
du travail ; un handler bloqué sur son `debussy test` n'en fait plus. Le total tient par construction : les cinq se mesurent chacun en
retirant ce qui précède.

*Une erreur, bornée* : un Bash coupé par son délai alors que le run continue est compté en job, puisque le job n'est pas détaché. Le cas
est hors contrat : `card-handler.toml` impose `--detach` au-delà de deux minutes.

Le coût d'un run se répartit sur les phases au prorata de son temps dans chacune. Le séjour de l'ADR 0078 est le temps dans l'état moins
l'attente du Directeur (`total − wait`) : la chronologie à cinq temps ne le déplace pas d'une seconde.

Les chiffres d'un récap sont ceux de la règle à sa date ; la chronologie se recalcule.

**D3. Ce qui s'est passé dans une phase**, dans l'ordre du temps : les lignes du journal (sauf la ligne `state` qui l'ouvre et dit qui
a déplacé la carte), les runs qui y ont commencé, les attentes du Directeur qui y ont commencé, et (amendé le 2026-11-22) les jobs que
ses sessions ont demandés à la file pendant la phase, une ligne chacun, vivants ou finis, avec deux durées jamais additionnées : son attente en
file (de la demande au départ) et son exécution (du départ à la fin). Un job demandé dans une phase et exécuté dans la suivante reste dans la
première, et une ligne dit s'il fut demandé au premier plan. **Frictions** : un run en échec ou perdu, une attente du Directeur de plus de
20 minutes, une décision dont l'option n'est pas verte, et, pour un job, deux frictions : il a fini en échec, délai dépassé, mémoire ou perdu
(`job_failed` ; un job annulé n'en est pas une), ou il a attendu plus de 20 minutes en file (`long_queue`).

**D4. La règle est dans la brique Carte, la console la dessine** (ADR 0016). `card/timeline.py` est pur (ni fichier, ni processus) ;
le service rassemble le journal, les runs (`Sessions.tree` de chaque session que la carte possède, celles de ses agents et celles
qu'on lui a données à la main), les attentes et, depuis l'amendement du 2026-11-22, une quatrième source : les jobs des sessions de la
carte, vivants et finis, que `build.py` lit dans la file (le port `history`, sans verrou du ledger) et que la Carte ne sait pas nommer. La lecture est un verbe à part, faite du seul ledger ; elle demande les runs des
sessions de la carte : la console ne la lit que lorsque son onglet est ouvert, la relit quand le journal ou les runs de ses sessions
changent, et toutes les 10 secondes tant que la carte vit.

**D5. Un onglet du tableau de bord, « Chronologie », à côté du journal.** Il ne remplace ni le parcours (les visites à chaque état,
dans l'ordre du board, ADR 0025) ni le journal (les lignes, par jour) : le parcours dit combien de temps la carte a passé à chaque
état ; la chronologie la suit dans le temps, visite après visite, et partage ce temps en cinq ; le journal dit ce qui a été écrit.

## Ce qui suit

Le journal du board (ADR 0017, A11) reste tel quel pour l'instant ; il pourrait un jour rassembler les chronologies de ses cartes, une
vue de la brique Carte, qui est au-dessus du Board.
