# Product — feuille de route (brouillon à discuter)

Statut : **brouillon du département Product, 2026-10-02, non ratifié.** Les
priorités (L2) restent celles du Director ; ce document est une proposition et
la grille avec laquelle Product tranchera une fois discutée. 2026-10-07 : étoile
polaire `activation-2nd-session` → `weekly-active-writers` (Director ;
définition `instance/guildery/departments/data/kpi-framework-v2.md`).

## Constat (sources : stratégie L1, issues, git log, journal)
- **La stratégie dit A1 d'abord** (l'écrivain sans projet, « priorité absolue
  d'acquisition »). Étoile polaire (Director, 2026-10-07) : les écrivains actifs
  chaque semaine (≥ 5 min d'écriture dans la semaine ISO, heure de Paris) ;
  secondaires : actifs ≥ 3 jours, minutes actives ; indicateur d'entrée : 2e jour
  d'écriture ≤ 7 j après l'inscription.
- **Le travail récent est ailleurs.** 1.3.9 → 1.6.0 (ex-1.5.0, ex-1.4.0) : marges et Prima Lectio
  (A2), Writing Journey public (A4). Dernier changement de l'Atelier (la porte
  d'A1) : #1772, le 8 septembre. Les issues A1 dorment : #1849 (entrée sur la
  home pour un visiteur sans projet), #1848 (une lecture Prima Lectio en session
  anonyme), #1186, #1181, #1183, #1574.
- **L'étoile polaire ne se lit qu'à la main** : requête v2 de Data sur la prod,
  pas encore au tableau de bord admin (#2310, en 1.6.0, ex-1.5.0, depuis le 2026-10-08).
- **L'acquisition payante arrive** : pixel Reddit/GA4 (#1994/#2009, 1.3.11),
  recherche d'accroches (#2006), vérification CAPI (#1791), revue juridique des
  mentions (#1792, sans porteur).
- **Risque** : payer pour amener des A1 vers une porte d'entrée qui n'a pas bougé
  depuis un mois, sans savoir s'ils reviennent.

## Horizons
| Horizon | Thème | Contenu | Condition de sortie |
|---|---|---|---|
| Maintenant | Finir l'engagé | 1.3.11 fiabilité, 1.3.12 mobile (#1952–#1955) | grills répondus, aucune feature ajoutée |
| En parallèle | **Mesurer** (Data) | écrivains actifs hebdo, ≥ 3 jours, minutes actives ; activation J+7 en indicateur d'entrée | chiffre lisible avant toute campagne |
| 1.4.0 (Director 2026-10-12) | **Rebranding** | identité visuelle (jalon « 1.4.0-rebranding »), aucun changement fonctionnel | « C'est lui conditionne la pub » (Director) |
| 1.6.0 (ex-1.5.0 et 1.4.0, renumérotée 2026-10-12 puis 2026-10-25) | **Preuve** (A4) | Journey public, durci (#1974, #1986–#1988) ; + #2310, l'étoile polaire au tableau de bord admin (enabler, Director 2026-10-08) | ce que la page affirme et n'affirme pas : tranché (#1975, fermée 2026-10-25), écrit dans les docs et la FAQ (#2204) |
| 1.7.0 (ex-1.6.0 ; direction validée 2026-10-08, numéro à confirmer) | **Première semaine** (A1) | visiteur → 1er exercice → retour : #1849, #1848, #1186, #1183, #1574 ; un rappel de retour | écrivains actifs hebdo et activation lisibles au tableau de bord (#2310, livrée en 1.6.0) avant la mise en prod, pour lire l'effet |
| Ensuite | **Boucle coach** (A2) | ce qui fait écrire plusieurs jours par semaine : #1438 (la liste de travail s'accumule), #1100, #1439 ; #2413, posture figée à la mise en file (grill 1.4.3 q20 A, ex-1.3.16, migration) | selon ce que la mesure montre |

Hors carte tant que la mesure n'existe pas : certification phases 1–4
(#1026–#1029), entités avancées (#1169, #983, #1178), cercles ancrés (#1229),
corrections suggérées par les lecteurs (#1977), note de contexte (#1336) → mineure « boucle
coach », pas 1.7.0.

Patch suivant 1.4.3 (ex-1.3.16 ; grill q20 A) : #1769, le commentaire sur plusieurs paragraphes
dans la marge, après un allègement de ses deux fichiers et découpé par Tech en deux PR.

Avant 1.6.0 (L2 § v1.6.0) : 1.4.5, la bannière de maintenance #2601, puis 1.4.6, le patch « fiabilité »
(ex-1.4.5 puis 1.4.4) ; la bannière est sortie d'abord (ask répondue B le 2026-10-22), les deux sont dans main
(v1.4.6 publiée le 2026-10-25).

## Comment Product tranchera
1. **Toute feature nomme son persona et son effet sur les écrivains actifs hebdo
   (ou sur l'activation, pour une feature de première semaine).** Sinon
   c'est un correctif ou un enabler, et il passe par la règle bugs → refactors.
2. **En arbitrage, A1 passe devant A2/A3** ; A4 est une couche, pas une étape.
3. **Une mineure = un thème.** Un patch = fiabilité, sans feature.
4. **Rien de payant avant le rebranding (1.4.0) en prod** (Director 2026-10-12 : « C'est lui conditionne
   la pub »), tenu : la pub payante part le 18 ou le 19 octobre (Director 2026-10-17, « On lance le 18 octobre
   ou le 19 »), avant « Première semaine » (1.7.0) ; grill 1.6.0 q20 C (ex-1.5.0) ne tient plus. Après ce lancement :
   « pas de campagne payante élargie sans mesure des écrivains actifs » reste une proposition à ratifier,
   avec Marketing et Data.
5. **Backlog** : une issue `decision:product` sans mouvement depuis 6 mois est
   proposée à la fermeture, avec une ligne de raison.

## À décider avec le Director
- ~~A1 en 1.5.0 plutôt qu'un Journey étendu ?~~ Oui, Director 2026-10-08 : « Première semaine », désormais 1.7.0 (L2 § v1.7.0) ; #2310, d'abord sa première étape, passe dans le relevé, désormais 1.6.0 (Director, 16:37Z ; renumérotations du 2026-10-12 et du 2026-10-25).
- ~~La campagne Reddit attend-elle la mesure (règle 4) ?~~ Non pour ce lancement : le Director la lance le 18 ou le 19/10 (2026-10-17). L'élargir sans mesure reste à trancher (règle 4).
- #1977 et #1336 (grill 1.3.11 q20) : mineure « boucle coach » ?
- Mettre à jour L2 : les sections 1.3.10 sont livrées ; 1.6.0 (le relevé, ex-1.5.0, ex-1.4.0) y est, 1.7.0 (direction, ex-1.6.0) aussi, renumérotées le 2026-10-12 puis le 2026-10-25.
