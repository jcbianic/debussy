# ADR 0052 — Le commentaire de revue : un commentaire porte aussi sur une ligne du diff, envoyé en lot

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Vient de la carte 42 (« Evolution Affichage Diff ») : le
Directeur lit le diff de la branche d'une carte et veut le commenter, ligne par ligne, avant d'envoyer le tout d'un coup. Cette décision
pose le verbe et la forme de sa trace ; la saisie et la file sont la console, tranche suivante de la carte.

## Les décisions

**D1. Le diff d'une carte vient de sa branche, et d'elle seule.** `Cards.diff` ne lit que la branche de la carte (`card-<n>` ou
`card-<n>-…`) dans le clone de son board ; sans branche, sans board ou sans clone lisible, il n'y a rien à relire (`branch` vide). Le
repli sur les traces des sessions est retiré : toute ligne montrée est numérotée, tout commentaire a une adresse. Ce que `Sessions.trace`
dit des modifications d'une session reste à Session.

**D2. Un commentaire porte sur une capture ou sur une ligne du diff** (ADR 0033, D5, étendu). Le genre `comment` du core, qui ne déplace
rien, garde sa forme pour une capture (`artifact`) ; pour une ligne du diff il porte `path`, `line`, `side`, `anchor`, `commit` et
`comment` (le texte seul ; le texte de la ligne de journal, lui, se lit `chemin:ligne : commentaire`). `side` dit de quel côté la ligne se
compte : `new` (ajoutée ou gardée), `old` (supprimée). Une ligne, pas une plage ni un fichier entier : la plage attend sa seconde
utilisation, et sans repli il n'y a plus de cas qui justifie le fichier entier.

**D3. Le lot : une ligne par commentaire, une transaction, un message** (ADR 0025, D3 bis). `Cards.review` prend un commentaire ou une
liste, écrit une ligne `comment` chacun, tous ou aucun (une seule `store.transaction()`), puis dit **un seul** message à l'orchestrateur de la
carte, groupé par fichier dans l'ordre du diff (`chemin:ligne` et le texte). Mis en file s'il court, il le réveille sinon, comme pour
`answer` ; un message refusé laisse la revue écrite, le journal est la vérité. Un commentaire n'est pas un verdict : aucun gate, aucun
changement d'état ni d'activité. Si un lot doit renvoyer la carte en travaux, c'est une décision du board, à part.

**D4. Ce qui est vérifié, contre le diff d'à présent.** La brique relit le diff de la branche, lock relâché (un verbe qui touche `git` est à
part), puis écrit. Le chemin doit être un fichier du diff (`DIFF_FILE`) et la ligne une ligne de ce fichier, du bon côté (`DIFF_LINE`) ; un
lot en compte au plus 100 (`REVIEW`), un commentaire au plus `TEXT_MAX` caractères (`TEXT`). Tous refus *invalid* (exit 2, 422), la place du
commentaire fautif dans le lot est dite. Un diff coupé à 400 lignes par fichier ne porte pas de commentaire au-delà.

**D5. L'ancre : le commentaire reste lisible quand le diff bouge.** La brique écrit, avec la ligne, le texte de la ligne commentée et le
commit court de la branche (`anchor`, `commit`) ; l'appelant ne les dit pas. La vue du diff porte par fichier ses commentaires
(`CardChange.comments`, calculés dans la brique) ; un dont la ligne a disparu du diff relu, ou dont le texte a changé, est `outdated` : la
console le dessine à la fin du fichier « sur une ancienne version », avec sa ligne citée. Un commentaire dont le fichier a quitté le diff
reste au journal, que le Directeur relit.

**D6. Le droit.** Même garde que `comment` et `answer` (ADR 0047) : une session dont la maison est une autre carte est refusée
`NOT_YOURS` (exit 3, 409), sans trace au journal de cette carte.

## Les surfaces

CLI : `debussy card review --id N --batch FILE` (une liste JSON de `{path, line, side, text}`), ou `--path P --line L [--side old] TEXTE`
pour un seul. Gateway : `POST /cards/{id}/review`, un objet ou une liste, réponse `{count, told, why}`.
