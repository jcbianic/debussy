# ADR 0057 — La pause d'une carte : mise de côté par le Directeur, douce, dans la brique Card seule

**Statut** : proposé (2026-11-14), en attente de la confirmation du Directeur. Vient de sa demande (carte 88) : suspendre *une* carte
sans toucher au reste du board. Prolonge la pause de Debussy (`PAUSE`), celle d'un board (ADR 0048) et celle d'un état (ADR 0037), qui
restent telles quelles ; amende l'ADR 0022 (D4 : les genres du core gagnent `paused` et `resumed`) et l'ADR 0023 (D1 : un dixième mot
d'activité).

## Les décisions

**D1. La pause d'une carte est un drapeau que Card garde, et une ligne signée de son journal.** Une table `card_pause`
(`SCHEMA_V12`) a une ligne par carte mise de côté : depuis quand, pourquoi, et ce qui a été dit à son orchestrateur pendant ce temps.
Le journal est la mémoire (lignes `paused` et `resumed`, avec la raison) ; la table est la lecture bon marché de la passe et du board.
Idempotente : une seconde pause garde la première, une seconde reprise ne fait rien et n'écrit rien.

**D2. Le Directeur seul la pose et la lève.** Une session, celle de l'orchestrateur de la carte comprise, est refusée (`DIRECTOR_ONLY`,
code 3). L'identité est déclarée, jamais prouvée (ADR 0018) : le garde-fou protège d'une erreur, non d'une session hostile. Une carte
archivée ne se met pas en pause (`ARCHIVED`) ; archiver garde la pause, désarchiver la rend telle quelle.

**D3. La pause est douce, et elle vit dans Card seule.** Un run en cours finit, rien n'est tué ; Card ne démarre rien pour la carte
(ni la passe, ni un verbe) et ne dit rien à son orchestrateur. **Limite assumée :** Session ne connaît aucune carte (ADR 0016) et ne
retient rien. Un message adressé directement à la session de l'orchestrateur (`Sessions.tell`), un message déjà en file, la fin d'une
sous-session qui réveille son owner la font encore tourner ; la carte reste « En pause » à l'écran pendant ce run. Ce que la pause
garantit : *Card* ne démarre ni ne réveille rien. Un test nomme cette limite pour qu'elle ne passe pas pour un oubli.

**D4. Ce qui s'écrit pendant la pause est gardé, puis dit une fois.** Un verbe d'écriture (décision, réponse, commentaire, revue,
ligne de journal, demande, renommage, message du Directeur, message d'une lane) est écrit au journal comme d'habitude, mais n'est
pas dit : son texte est gardé dans la ligne de la carte. À la reprise, l'orchestrateur reçoit **un seul message** qui les regroupe,
dans l'ordre ; une seconde reprise ne redit rien. Un message du Directeur à une carte en pause répond `held`. Il est refusé
(`PAUSED`) s'il porte des fichiers, ou si l'orchestrateur de la carte n'est pas encore né : il n'y a rien pour le garder.

**D5. Une carte en pause ne tient aucune place, et reprend par son numéro.** Elle n'est ni active ni en attente de `Turns` : la
capacité du board se libère pour les autres. À la reprise elle rentre dans la file comme une carte née pleine, par son numéro, sans
retrouver la place d'avant (ADR 0034, D3 : pas de passe-droit). Reprise sous un board (ou un état) encore en pause, elle reste en
file, et la raison dite est celle du board (ou de l'état).

**D6. Le mot `paused` vient juste après `done`.** Une carte en pause dit « En pause » même si elle demande ou attend le Directeur : elle
sort de « À vous » et du badge ; elle n'est ni `stalled` (ADR 0046) ni `late`. Calculé par le board (`activity`, `Works.paused`), jamais
gardé comme mot (ADR 0023, D1) ; sa vue porte `paused_since` et `paused_reason`.

**D7. Le temps de pause est l'attente du Directeur.** La chronologie range l'intervalle `paused` → `resumed` (ou jusqu'à maintenant)
dans sa part « attente du Directeur », sans quatrième part. Ses chiffres, par board et par agent, paraîtront plus longs ; le retard
(`late`) ne bouge pas. Les lignes `paused` et `resumed` sont de la vie de la carte, non de son travail : aucune intervention (ADR 0042,
D9).

## Ce qui n'est pas décidé

Une reprise programmée ; une pause en lot ; retenir dans Session les messages directs et les fins de sous-session (un mécanisme dans
Session, qui ne connaît pas la carte).
