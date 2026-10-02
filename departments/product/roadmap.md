# Product — feuille de route (brouillon à discuter)

Statut : **brouillon du département Product, 2026-10-02, non ratifié.** Les
priorités (L2) restent celles du Director ; ce document est une proposition et
la grille avec laquelle Product tranchera une fois discutée.

## Constat (sources : stratégie L1, issues, git log, journal)
- **La stratégie dit A1 d'abord** (l'écrivain sans projet, « priorité absolue
  d'acquisition ») et une étoile polaire : 2e session dans les 7 jours, 3e dans
  les 30.
- **Le travail récent est ailleurs.** 1.3.9 → 1.4.0 : marges et Prima Lectio
  (A2), Writing Journey public (A4). Dernier changement de l'Atelier (la porte
  d'A1) : #1772, le 8 septembre. Les issues A1 dorment : #1849 (entrée sur la
  home pour un visiteur sans projet), #1848 (une lecture Prima Lectio en session
  anonyme), #1186, #1181, #1183, #1574.
- **L'étoile polaire n'est pas mesurée** : le département Data vient de commencer
  l'instrumentation.
- **L'acquisition payante arrive** : pixel Reddit/GA4 (#1994/#2009, 1.3.11),
  recherche d'accroches (#2006), vérification CAPI (#1791), revue juridique des
  mentions (#1792, sans porteur).
- **Risque** : payer pour amener des A1 vers une porte d'entrée qui n'a pas bougé
  depuis un mois, sans savoir s'ils reviennent.

## Horizons
| Horizon | Thème | Contenu | Condition de sortie |
|---|---|---|---|
| Maintenant | Finir l'engagé | 1.3.11 fiabilité, 1.3.12 mobile (#1952–#1955) | grills répondus, aucune feature ajoutée |
| En parallèle | **Mesurer** (Data) | étoile polaire : 2e session à J+7, 3e à J+30, par persona d'entrée | chiffre lisible avant toute campagne |
| 1.4.0 | **Preuve** (A4) | Journey public, durci (#1974, #1986–#1988) | #1975 tranché : ce que la page affirme et n'affirme pas |
| 1.5.0 (proposé) | **Première semaine** (A1) | visiteur → 1er exercice → retour : #1849, #1848, #1186, #1183, #1574 ; un rappel de retour | mesure de la 2e session en place pour lire l'effet |
| Ensuite | **Boucle coach** (A2) | ce qui fait revenir la 3e fois : #1438 (la liste de travail s'accumule), #1100, #1439 | selon ce que la mesure montre |

Hors carte tant que la mesure n'existe pas : certification phases 1–4
(#1026–#1029), entités avancées (#1169, #983, #1178), cercles ancrés (#1229),
corrections suggérées par les lecteurs (#1977), note de contexte (#1336) → mineure « boucle
coach », pas 1.5.0.

## Comment Product tranchera
1. **Toute feature nomme son persona et son effet sur la 2e session.** Sinon
   c'est un correctif ou un enabler, et il passe par la règle bugs → refactors.
2. **En arbitrage, A1 passe devant A2/A3** ; A4 est une couche, pas une étape.
3. **Une mineure = un thème.** Un patch = fiabilité, sans feature.
4. **Pas de campagne payante élargie sans mesure de la 2e session** (proposition
   à ratifier, avec Marketing et Data).
5. **Backlog** : une issue `decision:product` sans mouvement depuis 6 mois est
   proposée à la fermeture, avec une ligne de raison.

## À décider avec le Director
- A1 en 1.5.0 plutôt qu'un Journey étendu ?
- La campagne Reddit attend-elle la mesure (règle 4) ?
- #1977 et #1336 (grill 1.3.11 q20) : mineure « boucle coach » ?
- Mettre à jour L2 : les sections 1.3.10 sont livrées, 1.4.0 et 1.5.0 n'y figurent pas.
