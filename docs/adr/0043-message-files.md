# ADR 0043 — Les pièces jointes d'un message : gardées par la session, lues à leur chemin

**Statut** : proposé (2026-11-10), en attente de la confirmation du Directeur. Vient de la carte 38 : que le Directeur puisse passer à
un agent, dans la conversation, des photos, des vidéos, des fichiers texte. S'appuie sur l'ADR 0013 (le message), l'ADR 0016 (une
règle reste dans sa brique) et l'ADR 0021 (les médias d'une brique, gardés hors du dossier d'une session).

## Les décisions

**D1. Un message peut porter des pièces jointes.** `Tell.files` : des `Attachment` (nom, octets). La brique Session les garde par
`kernel.media` (`<runtime>/media/sessions/<session>/<uid>-<nom>`, un nom assaini) et la table `messages` retient les noms gardés
(`messages.files`, une migration). Un message peut n'être que des fichiers.

**D2. Un run les lit à leur chemin.** Ce qu'un run lit d'un message est son texte, puis, une ligne par pièce, son chemin absolu et son
type (`with_files`, pur, dans le modèle). Claude Code lit une image ou un texte à son chemin ; une vidéo, l'agent en tire des images
avec les outils de la machine : Debussy ne transcrit rien.

**D3. Les limites sont celles de la brique** : 5 fichiers par message, 25 Mo chacun, aucun vide ; un refus est `INVALID`/`FILES`,
rien n'est écrit. La console les lit par `GET /limits` comme celle d'un titre.

**D4. Un dépôt, un appel.** La passerelle prend les fichiers en base64 dans le corps du message (`POST /sessions/{key}/messages`,
`files: [{name, data}]`) : un message est atomique, sans dépendance nouvelle (pas de multipart). La CLI les prend par `--file`,
répétable. `GET /sessions/{key}/files/{name}` rend un fichier, seulement s'il est porté par un message de cette session (jamais un
chemin libre).

**D5. La vue dit comment montrer.** `MessageView.files` : le nom gardé, ce qu'il s'appelait, son type et son genre (`image`, `video`,
`text`, `other`), calculés dans la brique d'après l'extension ; la console dessine une image, un lecteur, ou un lien.

## Écarté

- Une pièce jointe par message séparé : un message et ses fichiers ne feraient plus un acte.
- Un dépôt en deux temps (téléverser, puis nommer) : un fichier orphelin si le message est refusé.
- Que Debussy extraie des images d'une vidéo ou la transcrive : l'agent a les outils, et le choix lui revient.
- Le sens agent → Directeur : les artefacts d'une carte le couvrent.

## Les mêmes fichiers vers l'orchestrateur d'une carte et le master d'un board

**D6.** Un message à l'orchestrateur d'une carte (`POST /cards/{id}/orchestrator`) et un message au master d'un board
(`POST /boards/{id}/master`) portent les mêmes `files` ; la brique Agent les transmet (`AgentTell.files`) à Session. Un dépôt, une
version : le composer de la console (`BaseComposer`, lié à `files`) est le même partout, par le bouton, le glisser-déposer (le
formulaire se signale d'un cadre en pointillés) ou le collage.

## Ce qui n'est pas décidé

Les autres composers (le journal d'une carte, la note d'un board, l'instance) ne joignent pas de fichier : ils n'écrivent pas à un
agent.
