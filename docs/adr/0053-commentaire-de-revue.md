# ADR 0053 — Le commentaire de revue : un commentaire porte aussi sur une ligne du diff, envoyé en lot

**Statut** : proposé (2026-11-11), en attente de la confirmation du Directeur. Amendé le 2026-11-19 (carte 68 : la plage de lignes, D2, D4, D5 et les surfaces). Amendé par l'ADR 0103 (carte 319) : D1, un commentaire est validé contre la lecture de la PR sur laquelle il a été écrit. Amendé (carte 332) : D2 — `line` 0 est le fichier. Amendé (carte 126) : D2 — la plage vaut aussi pour le texte d'un fichier déposé (`Comment.end_line`). Vient de la carte 42 (« Evolution Affichage Diff ») : le
Directeur lit le diff de la branche d'une carte et veut le commenter, ligne par ligne, avant d'envoyer le tout d'un coup. Cette décision
pose le verbe et la forme de sa trace ; la saisie et la file sont la console, tranche suivante de la carte.

## Les décisions

**D1. Le diff d'une carte vient de sa branche, et d'elle seule.** `Cards.diff` ne lit que la branche de la carte (`card-<n>` ou
`card-<n>-…`) dans le clone de son board ; sans branche, sans board ou sans clone lisible, il n'y a rien à relire (`branch` vide). Le
repli sur les traces des sessions est retiré : toute ligne montrée est numérotée, tout commentaire a une adresse. Ce que `Sessions.trace`
dit des modifications d'une session reste à Session. *Amendé par l'ADR 0105 : la diff vient de la tête et de la base que la carte résout dans chaque dépôt, plus de `card-<n>` contre `origin/HEAD` à tous les coups ; sans tête, sans base ou sans clone lisible, elle dit laquelle manque, au lieu d'un `branch` vide et muet.*

**D2. Un commentaire porte sur une capture ou sur une ligne du diff** *(Carte 126 : `Comment.end_line` étend la plage au texte d'un artefact `file` : `line ≥ 1`, `end_line ≥ line`, pas au-delà de la fin du fichier, jamais avec une boîte, un verdict ou `line` 0. L'ancre reste le texte de la première ligne. Le journal écrit `end_line` seulement pour une plage, et la ligne se lit `nom:10-14 : commentaire`, le texte seul dans `data.comment` ; les lignes plus anciennes se lisent comme avant. Le message à l'agent dit « lignes 10-14 ». Un lot est de `COMMENT_MAX` = 100 éléments au plus, comme `REVIEW_MAX`. La vue Formatée pose son geste sur les blocs du markdown, comptés sur les `lines` de la brique.)* (ADR 0033, D5, étendu). Le genre `comment` du core, qui ne déplace
rien, garde sa forme pour une capture (`artifact`) ; pour une ligne du diff il porte `path`, `line`, `side`, `anchor`, `commit` et
`comment` (le texte seul ; le texte de la ligne de journal, lui, se lit `chemin:ligne : commentaire`). `side` dit de quel côté la ligne se
compte : `new` (ajoutée ou gardée), `old` (supprimée). Une ligne ou une plage de lignes consécutives d'un seul côté, pas un fichier
entier (amendé, carte 68 : la plage a eu sa seconde utilisation, le Directeur veut commenter un bloc). Une plage porte en plus
`end_line`, écrit seulement quand elle dépasse une ligne (une ligne se lit et s'écrit comme avant) ; le texte de la ligne de journal se
lit `chemin:10-14 : commentaire`. `anchor` est le texte des lignes de la plage, joint par des retours à la ligne.

*Amendé (carte 332) : `line` 0 veut dire le fichier entier, comme `Comment.line` côté artefacts : une seule convention pour les deux
revues. `line` est facultatif et vaut 0 par défaut. Un commentaire de fichier n'a ni `end_line` ni côté `old` (`DIFF_LINE`) ; son fichier
doit être dans la diff (`DIFF_FILE`), la coupe à 400 lignes n'y change rien. Le journal ne lui écrit ni `line`, ni `side`, ni `anchor`
(on garde `commit`), et la ligne se lit `chemin : commentaire`. Dans la vue il porte `line` 0, `end_line` 0 et jamais `outdated` tant que
le fichier est dans la diff ; quand il en sort, il quitte la vue et reste au journal. Le message dit ``- `chemin` (le fichier) : texte``,
en tête de son fichier.*

**D3. Le lot : une ligne par commentaire, une transaction, un message** (ADR 0025, D3 bis). `Cards.review` prend un commentaire ou une
liste, écrit une ligne `comment` chacun, tous ou aucun (une seule `store.transaction()`), puis dit **un seul** message à l'orchestrateur de la
carte, groupé par fichier dans l'ordre du diff (`chemin:ligne` et le texte). Mis en file s'il court, il le réveille sinon, comme pour
`answer` ; un message refusé laisse la revue écrite, le journal est la vérité. Un commentaire n'est pas un verdict : aucun gate, aucun
changement d'état ni d'activité. Si un lot doit renvoyer la carte en travaux, c'est une décision du board, à part.

**D4. Ce qui est vérifié, contre le diff d'à présent.** La brique relit le diff de la branche, lock relâché (un verbe qui touche `git` est à
part), puis écrit. Le chemin doit être un fichier du diff (`DIFF_FILE`) et la ligne une ligne de ce fichier, du bon côté (`DIFF_LINE`) ; une plage, chacune de ses lignes de `line` à `end_line` (`end_line` n'est
pas avant `line`) : un trou, un autre côté ou une fin hors du diff la refusent, et c'est toute la règle (« n'a pas les lignes 10 à 14
(new) ») ; un
lot en compte au plus 100 (`REVIEW`), un commentaire au plus `TEXT_MAX` caractères (`TEXT`). Tous refus *invalid* (exit 2, 422), la place du
commentaire fautif dans le lot est dite. Un diff coupé à 400 lignes par fichier ne porte pas de commentaire au-delà.

**D5. L'ancre : le commentaire reste lisible quand le diff bouge.** La brique écrit, avec la ligne, le texte de la ligne commentée (ou des lignes de la plage) et le
commit court de la branche (`anchor`, `commit`) ; l'appelant ne les dit pas. La vue du diff porte par fichier ses commentaires
(`CardChange.comments`, calculés dans la brique) ; un dont la ligne a disparu du diff relu, ou dont le texte a changé (pour une plage : une de ses lignes manque ou a changé), est `outdated` : la
console le dessine à la fin du fichier « sur une ancienne version », avec sa ligne citée. Un commentaire dont le fichier a quitté le diff
reste au journal, que le Directeur relit.

**D6. Le droit.** Même garde que `comment` et `answer` (ADR 0047) : une session dont la maison est une autre carte est refusée
`NOT_YOURS` (exit 3, 409), sans trace au journal de cette carte.

## Amendement (carte 545) : publier sur la PR

**D7. Les commentaires du Directeur seulement, toujours en `COMMENT`.** `debussy card publish` publie, en une revue de GitHub, les
commentaires de la carte écrits par un Directeur sur des lignes de la diff (une ligne `comment` avec un `path`) et que nulle publication
n'a encore portés. La revue d'une session sur sa propre carte n'est jamais publiée. La revue n'approuve ni ne demande de changement : c'est
toujours `COMMENT`.

**D8. Sur leurs lignes ou dans le corps.** Un commentaire dont les lignes sont dans la diff lue à la tête de la PR, inchangées, part sur
elles (`RIGHT` pour `new`, `LEFT` pour `old`, `start_line` pour une plage). Les autres (commentaire de fichier, ligne que la branche a
quittée, fichier hors de la diff) vont dans le corps : `chemin:10-14 (« première ligne de l'ancre ») : texte`. Une pièce jointe reste dans
Debussy, et le corps le dit.

**D9. La tête doit être celle que la diff a lue : `MOVED`.** Le SHA de la PR (`headRefOid`) doit commencer par le commit de la lecture du
dépôt ; sinon la publication est refusée (code 3), sans rien écrire. Cela évite des commentaires posés sur d'autres lignes que celles relues, et
le 422 de GitHub quand la tête locale n'est pas poussée.

**D10. Un commentaire peut compter 1 000 caractères** (`TEXT_MAX`, contre 300) : il est publié tel quel. L'ancre d'une ligne d'artefact
est coupée à la même borne.

**Limites assumées.** Plusieurs PR sur un même dépôt : un commentaire sans `on_pull` part avec la première PR publiée. Le corps d'une revue
est limité par GitHub à 65 536 caractères : trop de commentaires dans le corps font échouer la publication, sans perte. Si GitHub a
accepté la revue juste avant que le processus soit tué ou que le délai de 2 min la coupe (`timeout`), les commentaires restent à publier et la publication suivante la double : le Directeur le voit sur la PR et solde avec `--settle` s'il reste un début sans fin.

## Les surfaces

CLI : `debussy card review --id N --batch FILE` (une liste JSON de `{path, line?, side?, text}`), ou `--path P [--line L] [--side old] TEXTE`
pour un seul (sans `--line` : le fichier), `--end-line E` pour une plage (pas avec `--batch`, dont les objets portent `end_line`). Le message à
l'orchestrateur dit `chemin:10-14`, et « (lignes supprimées) » du côté `old`. Gateway : `POST /cards/{id}/review`, un objet (`line` et `end_line` en option) ou une liste, réponse `{count, told, why}`.
