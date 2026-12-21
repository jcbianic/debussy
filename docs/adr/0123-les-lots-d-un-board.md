# ADR 0123 — Les lots d'un board

**Statut** : proposé (2026-12-19) ; T2 construit. Carte 568 de l'instance medicis. Architecte : Farrenc. Précédents : ADR 0029 (les groupes d'issues), ADR 0063, ADR 0065, ADR 0078, ADR 0110, ADR 0111.

## Le problème

Un board qui publie par versions (`1.9.0`) n'a aucun objet pour dire « cette carte part dans cette version ». Les mots voisins sont pris : la *cible* (ADR 0078) est un chiffre indicatif, la *release* est celle du Plan (ADR 0110) et celle que calcule une carte. Le mot retenu est **lot**.

## Les décisions

**D1. Un lot est un objet du board.** Il porte un nom (40 caractères au plus, une ligne, sans `/` (un mot de son adresse), les blancs repliés comme Card les replie : une règle, écrite une fois par Card ; unique sur son board une fois replié par `fold`, la première graphie gardée), un objectif (600 au plus) et un état : `open`, puis `landed`. Il est tenu au ledger par Board (table `board_lots`, migration 136), jamais dans le fichier du board : c'est la définition du Directeur, comme les groupes d'issues. Il ne se renomme pas et ne se retire que vide (`unlot`), pour que `cards.lot` ne soit jamais orphelin. Il n'y a pas d'état « fermé ». Un lot atterri n'accepte plus de carte. Faire atterrir un lot, ou le rouvrir, est réservé au Directeur (`refused("DIRECTOR")`, exit 3) ; déclarer un lot ou changer son objectif reste ouvert à une session. Chaque geste (création, objectif, atterrissage, réouverture, retrait) écrit une ligne `lot` au journal du board, `data.act` valant `created`, `goal`, `landed`, `opened` ou `removed`. Le lot est facultatif dans le core : un board qui veut l'exiger le dit dans ses consignes.

**D2. La carte porte son lot, comme son thème (ADR 0111)** (T2). `cards.lot`, `Change.lotted`, vérifié parmi les lots ouverts de son board ; le Directeur a le dernier mot (`DIRECTOR_LOT`) ; le handler est prévenu : un changement de lot coûte un reciblage, que l'agent fait. Debussy ne recible rien.

**D3. La ligne entre trois mots.** Le **lot** relève de l'exécution, sur un board. La **release du Plan** (ADR 0110) est une intention, à travers les boards ; les relier viendra plus tard. La **cible** (ADR 0078) est un chiffre indicatif de coût ou de délai. Le type de carte `lot` d'une instance est distinct ; il sera renommé en T3.

**D4. Debussy ne matérialise rien (ADR 0063).** Ni branche, ni milestone, ni tag. `landed` est le geste du Directeur, pas un fait de git. Chaque instance écrit sa règle de matérialisation dans ses consignes.

**D5. Le port de Card vers Board gagne `lots`** (T2), contre la pente de l'ADR 0065 : comme `issue_group`, c'est la lecture d'une définition du board, au ledger seul. Ce verbe remonte avec la passe quand elle passera à Board.

**D6. La page d'un lot** (carte 598, T1). Chaque lot a sa page, `/boards/<id>/lots/<lot>` (le nom encodé une fois, `boardLotPath`) : son nom, son état, son objectif, ses gestes (atterrir après confirmation, rouvrir, changer l'objectif) et ses cartes groupées par colonne puis par état. Elle compose ce qui existe : la lecture du board pour la tête (la clé `board-<id>`, donc la bande des lots voit un geste aussitôt) et la lecture des cartes de `?lot=` pour le corps. Elle n'est pas un second kanban, elle ne planifie pas (D3) et elle ne déplace aucune carte. Trois entrées : la flèche de la puce pressée de la bande (le clic sur la puce garde le filtre de la carte 584), le nom d'une ligne de `Lots`, le lot du rail d'une carte. Un lot inconnu du board est une notice, pas une erreur. Le steward de lot et sa conversation viennent d'autres tickets de la carte 598.

## Écarté

La release du Plan comme support ; `[[lots]]` dans le fichier du board ; un artefact sur la carte ; le thème ; un état « fermé » ; le milestone GitHub.

## Tranches

T1 (construite) : le board déclare ses lots (`board lot`, `board unlot`, `board show`). T2 (construite, PR suivante) : la carte porte son lot, avec le rail et la tuile de la console. T3 (carte séparée, board Medicis) : Inklyne s'en sert.
