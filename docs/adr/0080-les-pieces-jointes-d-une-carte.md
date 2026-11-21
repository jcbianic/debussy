# ADR 0080 — Les pièces jointes d'une carte : gardées là où leur texte est gardé

**Statut** : proposé (2026-11-21), en attente de la confirmation du Directeur. Vient de la carte 94 (« Surface d'écriture ») : que le
Directeur joigne une capture ou un fichier en créant une carte, puis à ses verdicts, à ses réponses et à ses commentaires, et que le
handler parte du même matériau que lui. Prolonge l'ADR 0043 (les pièces jointes d'un message), l'ADR 0060 (les médias d'une carte) et
l'ADR 0062 (le journal).

## Les décisions

**D1. Une pièce jointe est gardée là où son texte est gardé.** Un texte qui part comme message à une session (une conversation, une
consigne à un steward, une première session) garde l'ADR 0043 tel quel : des `Attachment` transmis à Session, relus dans la
conversation. Un texte que la *carte* garde garde aussi ses fichiers : le brief vit sur la ligne `cards`, donc ses fichiers aussi
(`cards.brief_files`, les noms gardés séparés par un retour à la ligne, comme `messages.files`) ; une note de décision, une réponse, un
commentaire vivent dans le journal, donc leurs fichiers vont dans les données de leur ligne (`data.attached`, sans migration : la clé `files`
est celle de la ligne `measured`). Les octets
sont dans les médias de la carte (`<runtime>/media/cards/<n>/`, `kernel.media`), à côté de ses artefacts : `purge` les efface avec la
carte, `prune` n'y touche pas.

**D2. L'agent les lit à leur chemin** (ADR 0043, D2). Le brief du handler porte, sous le texte du Directeur, la liste de Session
(`with_files`, exporté, non recopié) : un chemin et un type par fichier. Le handler lit des chemins de `<runtime>/media/cards/`, hors
de son dossier, comme il lit déjà ceux de `media/sessions/` : son agent ne restreint pas `Read`. Une carte mise de côté garde un message
en texte, sans octets ; avec les chemins écrits dans le texte, elle garde aussi les fichiers, et la relève d'un handler les retrouve
dans son brief.

**D3. Un seul type pour un fichier reçu : `Attachment`.** Il se lit en JSON comme du base64 (`val_json_bytes`, `ser_json_bytes`) et reste
des octets en Python : les requêtes du domaine portent `files: list[Attachment]`, même imbriquées dans un lot, et la passerelle n'a plus
de type `Upload` à elle. Effet de bord : `POST /sessions`, dont `Tell.files` aurait pris le texte base64 pour les octets, garde ceux
d'origine.

**D4. Les bornes sont celles de Session, par texte** : 5 fichiers, 25 Mo chacun, aucun vide (`check_files`, exporté). Un refus est
`INVALID` / `FILES`, et rien n'est écrit ni gardé.

**D5. La carte sert ses fichiers.** `GET /cards/{id}/files/{name}`, sur le modèle de `/sessions/{key}/files/{name}` : seul est servi un
nom que la carte porte (verbe `Cards.attachment`), avec les en-têtes isolés d'un dépôt. `CardView.brief_files` et `Line.files` du
journal disent les noms ; la console tire le lien de l'adresse que sa page donne.

**D5 bis. Les verdicts et les réponses.** `Decide`, `Write` et `Comment` portent `files`, et `Answers` en porte une seule liste pour tout
l'envoi, que porte la ligne `closing` (un envoi avec fichiers l'écrit même sans mot ; le commentaire d'une boîte de dag porte les siens).
Une seule couture privée de `Cards` les garde : elle applique `check_files`, écrit dans les médias à l'intérieur de la transaction de
l'envoi et, si quelque chose lève ensuite, efface ce qu'elle a écrit : un envoi refusé ne laisse ni ligne ni fichier. Le message au
handler passe par `with_files` ; `Cards.attachment` sert aussi les noms d'une ligne.

**D6. La création de carte avec fichiers passe par la console seule.** Pas de `--file` sur `debussy card create` : on attend une
seconde utilisation (`card tell` n'en a pas non plus).

## Écarté

- Un mot nouveau : on garde « pièce jointe ». L'artefact reste ce qu'un agent dépose, d'un type que le board déclare ; une pièce jointe
  accompagne un texte du Directeur et n'a pas de type.
- Des fichiers déposés comme artefacts à la création : un artefact a un type et un auteur agent, la pièce jointe n'est ni l'un ni l'autre.
