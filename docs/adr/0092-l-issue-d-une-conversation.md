# ADR 0092 — L'issue d'une conversation : faite ou abandonnée, posée à la clôture

**Statut** : accepté (2026-11-23), carte 125 de l'instance medicis. Amende l'ADR 0039 (D2 : archiver une conversation) et l'ADR 0050
(D1 : « ni table ni migration »). Cite l'ADR 0016 (Session ne nomme personne) et l'ADR 0028 (D3 : l'archivage est celui de Session).

## Le contexte

Pour clore une conversation avec un agent, le seul geste est « Archiver » : la conversation sort des listes, mais rien ne dit si son objectif
a été atteint. Le Directeur veut ranger une conversation en disant « c'est fait » ou « abandonnée », et retrouver cette issue parmi les
archivées. La réouverture d'une conversation close est un autre sujet (carte à part, B2) : elle force à ne plus libérer les noms.

## Les décisions

**D1. L'issue vit sur l'affectation.** La colonne `assignments.outcome` vaut `""`, `done` ou `dropped`. Ce n'est pas la session, pour deux
raisons : la session se renouvelle (`_succeed`) et l'issue s'y perdrait ; et elle ne nomme personne (ADR 0016), donc son `archived_reason`
reste un texte libre, que le vocabulaire des conversations ne type pas.

**D2. Clore est un verbe d'Agent.** `Assignments.close(key, outcome, caller)` archive les sessions de la conversation et de ses
délégations (l'archivage reste celui de Session, ADR 0028 D3), puis pose l'issue. Il est refusé pendant le travail (`WORKING`, comme
`archive`). Les deux étapes n'ont pas de transaction commune (`Ledger.transaction` ne s'imbrique pas et Session ouvre la sienne) : la règle
de D3 rend une panne entre les deux sans effet visible, et un second `close` termine le travail. Le nom reste libéré, comme aujourd'hui.
Board n'a toujours pas de verbe d'archivage.

**D3. Une issue n'existe que tant que la conversation est close.** `AssignmentView.outcome` rend `""` pour une affectation non archivée.
La règle tient dans la vue : une issue écrite pour une conversation encore vivante ne se lit jamais.

**D4. Écrire à une conversation close efface son issue ; elle reste archivée**, comme aujourd'hui (un message à une session archivée la
réveille et elle reste hors des listes). La réouverture n'en fait pas partie : c'est la carte B2.

## Écarté

- L'issue sur la session : perdue au renouvellement, et le vocabulaire des conversations fuirait dans la brique du bas.
- Un `archived_reason` typé : Session devrait connaître les issues des conversations.
- La réouverture d'une conversation close, des noms jamais réutilisés, la désignation par clé : B2, hors de cette carte.
