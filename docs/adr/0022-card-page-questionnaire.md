# ADR 0022 — La page d'une carte : son parcours, ses artefacts par catégorie et par version, le questionnaire

**Statut** : proposé (2026-11-09). Vient du Directeur, devant la page de carte de la v5 : « je ne vois pas de navigation d'étape,
pas d'onglet pour naviguer entre les artefacts (regroupé par catégorie), je ne vois pas le footer de verdict, je ne vois pas non
plus d'artefact de type questionnaire », après avoir choisi, sur un prototype, la variante « Tableau de bord » (le portage de la
page de carte de la v4) et le fil comme seconde vue. Amende l'ADR 0021 (le board déclare la forme et la catégorie d'un type
d'artefact ; la réponse rejoint le journal).

## Le contexte

La page de carte de la v4 tenait en quatre choses : une bande d'étapes, des onglets rangés en groupes (Cadrage, Revue, Livraison,
Observabilité), une barre de verdict en bas, et des questions que l'orchestrateur posait au Directeur, chacune avec ses options et
sa recommandation. Mais ses étapes, ses groupes et ses onglets étaient ceux du board self, écrits dans la console. En v5, le board
déclare ses états, ses artefacts et ses décisions (ADR 0017, 0021) : la page doit se tirer de ce qu'il déclare, et ce qu'elle montre
se calcule dans la brique (ADR 0016).

## Les décisions

**D1. Un type d'artefact déclare sa catégorie et sa forme.** `[[artifacts]]` prend deux clés facultatives : `group`, la catégorie
sous laquelle la console range ses onglets (« Cadrage », « Revue » ; sans elle, aucune) ; `form`, `file` (par défaut : un fichier
montré tel qu'il est) ou `questionnaire`. La catégorie ne veut rien dire pour la carte, comme une colonne.

**D2. Un questionnaire est un artefact.** L'orchestrateur le dépose comme tout artefact (`debussy card artifact`) : un fichier TOML
de `[[questions]]`, chacune avec `id`, `text`, deux `options` au moins, et au choix `context`, `recommend` (l'option qu'il conseille)
et `why`. La carte le lit et le vérifie au dépôt (une erreur est refusée avec sa place) et garde ses questions dans la ligne du
dépôt : la page les lit dans le registre, sans relire le fichier.

**D3. Le Directeur répond question par question, et une réponse ne déplace rien.** `debussy card answer --id N --artifact L
--question Q [--option O] [--note …]` (la console : un bouton par option, une note) écrit une ligne `answer` au journal, signée, et
la transmet à l'orchestrateur, comme une décision (ADR 0021, D7). La dernière réponse à une question compte. Une réponse n'ouvre
aucune condition : c'est un avis que l'orchestrateur lit, comme les questions de la v4 (« un go reste possible »). Une question qui
gate un état reste une décision du board.

**D4. La brique calcule ce que la page dessine.** La carte rend, dans sa vue : son **parcours** (chaque état de son board, dans
l'ordre, avec ses passages lus dans les lignes `state`, le temps passé, et s'il est l'état courant, traversé ou jamais atteint) et
depuis quand elle est où elle est ; ses **artefacts par catégorie puis par type**, chaque type avec ses **versions** (les dépôts depuis
la dernière décision prise sur ce type : la décision ferme la version, le dépôt suivant ouvre la suivante) et le nombre de questions
ouvertes ; chaque **décision attendue** avec les dépôts sur lesquels elle porte et depuis quand ; le temps que le Directeur a pris pour
les décisions prises. La console ne fait que les dessiner.

## Options écartées

- **Une question comme décision dynamique** (une décision dont l'orchestrateur donne les options) : la décision reste ce que le board
  déclare et ce qui ouvre une condition ; la question est un avis, portée par un artefact.
- **Des catégories tirées des colonnes** : une colonne range des états, pas des artefacts ; un cadrage peut servir à plusieurs états.
- **Relire le fichier d'un questionnaire à chaque lecture de la carte** : la page relit la carte souvent ; ce qui touche un fichier est
  un verbe à part. Les questions sont lues une fois, au dépôt.

## Ce qui suit

Le fil (le journal mêlé à la conversation de l'orchestrateur), seconde vue de la page ; les genres de ligne qu'un board déclare
(#165) ; un artefact lien (une PR).
