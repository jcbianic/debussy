# ADR 0025 — La page d'une carte : son parcours, ses artefacts par catégorie et par version, le questionnaire

**Statut** : accepté (2026-11-09, le Directeur : « ok on squash-merge »). Vient du Directeur, devant la page de carte de la v5 : « je ne vois pas de navigation d'étape,
pas d'onglet pour naviguer entre les artefacts (regroupé par catégorie), je ne vois pas le footer de verdict, je ne vois pas non
plus d'artefact de type questionnaire », après avoir choisi, sur un prototype, la variante « Tableau de bord » (le portage de la
page de carte de la v4) et le fil comme seconde vue. Amende l'ADR 0022 (un type d'artefact d'un type de carte déclare sa forme et
sa catégorie ; `reply` rejoint les genres de ligne du core).

## Le contexte

La page de carte de la v4 tenait en quatre choses : une bande d'étapes, des onglets rangés en groupes (Cadrage, Revue, Livraison,
Observabilité), une barre de verdict en bas, et des questions que l'orchestrateur posait au Directeur, chacune avec ses options et
sa recommandation. Mais ses étapes, ses groupes et ses onglets étaient ceux du board self, écrits dans la console. En v5, le board
déclare ses états, ses artefacts et ses décisions (ADR 0017, 0021) : la page doit se tirer de ce qu'il déclare, et ce qu'elle montre
se calcule dans la brique (ADR 0016).

## Les décisions

**D1. Un type d'artefact déclare sa catégorie et sa forme.** `[[types.artifacts]]` (ADR 0022) prend deux clés facultatives : `group`, la catégorie
sous laquelle la console range ses onglets (« Cadrage », « Revue » ; sans elle, aucune) ; `form`, `file` (par défaut : un fichier
montré tel qu'il est) ou `questionnaire`. La catégorie ne veut rien dire pour la carte, comme une colonne.

**D2. Un questionnaire est un artefact.** L'orchestrateur le dépose comme tout artefact (`debussy card artifact`) : un fichier TOML
de `[[questions]]`, chacune avec `id`, `text`, deux `options` au moins, et au choix `context`, `recommend` (l'option qu'il conseille)
et `why`, et `after = { question = "<id>", option = "<id>" }` (D2 bis). La carte le lit et le vérifie au dépôt (une erreur est
refusée avec sa place) et garde ses questions dans la ligne du dépôt : la page les lit dans le registre, sans relire le fichier.

**D2 bis (amendement, carte 10). Une question peut suivre une option : le graphe de niveau 1.** `after` nomme une question **d'avant**
et une de ses options : la question n'est posée que si cette option a été choisie. Le dépôt refuse, avec sa place, une question ou une
option qui n'existe pas, une question qui dépend d'elle-même ou d'une question qui vient après (donc aucun cycle : l'ordre du fichier
est celui du graphe). Une question est posée si sa condition est remplie **et** que la question dont elle dépend est elle-même posée ;
une réponse libre (sans option) ne remplit aucune condition. La vue d'une question rend `after` et `asked` (sa condition est
remplie par les réponses d'à présent) ; une question non posée n'est pas ouverte : elle ne compte pas dans les questions ouvertes
et ne fait pas attendre le Directeur. La console cache ou montre les questions selon le brouillon (le « n / N » compte les questions
posées) et n'envoie que celles-là. **Le domaine refuse** (`QUESTION`, invalide) une réponse à une question non posée,
les réponses du lot comptant avec les précédentes : c'est le plus simple, et un envoi de la console ne s'y heurte jamais. Une
réponse donnée avant que son option parente change reste au journal, sans effet : la question cachée n'est plus ouverte.

**D2 ter (amendement, carte 61). Une question a quatre éléments, bornés au dépôt.** Le titre (`text`, une ligne, 300 caractères
au plus, sans numéro en tête), la description (`context`, **obligatoire**, `CONTEXT_MAX` = 600 caractères au plus ; la cible, environ
250, est écrite dans la grammaire `QUESTIONNAIRE` seulement, aucune règle ne la lit), le contexte élargi (`background`, facultatif,
Markdown, `BACKGROUND_MAX` = 4000) et les options. Le titre et la description se suffisent, contexte élargi replié : le Directeur
répond souvent plus tard, sans la session ni le cadrage sous les yeux. **Seul le dépôt vérifie ces bornes** : `held` ne revalide
rien, et une ligne d'avant se relit et s'affiche telle quelle, avec un `context` vide ou trop long. La console a un présenteur
unique, `CardQuestionHead` (question à l'étape et question répondue) : titre, description, puis le contexte élargi dans un
`BaseDisclosure` replié ; le Récapitulatif garde le seul titre. La commande `c` (`card.question.context`) déplie ou replie tous les
contextes élargis du **dépôt courant** ; elle n'a d'acte que si ce dépôt en contient un, sinon `c` reste « Nouvelle carte ». L'état
déplié est celui de la page (clés `<dépôt>:<question>`), jamais persisté.

**D3. Le Directeur répond question par question, et une réponse ne déplace rien.** `debussy card answer --id N --artifact L
--question Q [--option O] [--note …]` (`POST /cards/{id}/answers` ; la console : un bouton par option, une note) écrit une ligne
`reply` au journal, signée, et la transmet à l'orchestrateur, comme une décision (ADR 0021, D7). `reply` est un genre du core : un type
de carte ne peut pas le déclarer (ADR 0022, D4), et reste libre de déclarer ses propres genres, une question en texte libre par
exemple. La dernière réponse à une question compte. Une réponse n'ouvre
aucune condition : c'est un avis que l'orchestrateur lit, comme les questions de la v4 (« un go reste possible »). Une question qui
gate un état reste une décision du board.

**D4. La brique calcule ce que la page dessine.** La carte rend, dans sa vue : son **parcours** (chaque état de son board, dans
l'ordre, avec ses passages lus dans les lignes `state`, le temps passé, et s'il est l'état courant, traversé ou jamais atteint) et
depuis quand elle est où elle est ; ses **artefacts par catégorie puis par type**, chaque type avec ses **versions** (un dépôt = une version,
ses fichiers ensemble ; une décision prise sur ce type la clôt, le dépôt suivant ouvre la suivante, décision ou non entre les deux) et le nombre de questions
ouvertes ; chaque **décision attendue** avec les dépôts sur lesquels elle porte et depuis quand ; le temps que le Directeur a pris pour
les décisions prises. La console ne fait que les dessiner.

**D3 bis (amendement, carte 10). Les réponses partent en lot, et un questionnaire incomplet fait demander la carte.**
`Cards.answer` accepte une réponse ou plusieurs (`POST /cards/{id}/answers` : un objet ou une liste ; `debussy card answer --batch FILE`) :
une ligne `reply` par question, écrites ensemble ou pas du tout, et **un seul** message à l'orchestrateur. Une réponse libre (une
note, sans option) vaut réponse à toute question, avec ou sans options. Tant qu'une question de la version courante d'un questionnaire
(le dernier dépôt de son type) n'a pas de réponse, la carte demande : activité `asks` (ADR 0023, D15 et D16 : une réponse est due, avant le verdict ; une séance interactive est
attendue, pas un verdict), datée de la plus ancienne question ouverte ; elle cesse quand tout est répondu. Ce n'est **pas** un gate : aucun
déplacement n'en dépend, et l'ADR 0044 ou le board restent seuls à en poser.

## Options écartées

- **Une question comme décision dynamique** (une décision dont l'orchestrateur donne les options) : la décision reste ce que le board
  déclare et ce qui ouvre une condition ; la question est un avis, portée par un artefact.
- **Le questionnaire comme genre de ligne déclaré** (ADR 0022) : une ligne n'a qu'un texte ; un questionnaire pose plusieurs questions,
  chacune avec ses options et une recommandation, et la réponse doit dire laquelle.
- **Des catégories tirées des colonnes** : une colonne range des états, pas des artefacts ; un cadrage peut servir à plusieurs états.
- **Relire le fichier d'un questionnaire à chaque lecture de la carte** : la page relit la carte souvent ; ce qui touche un fichier est
  un verbe à part. Les questions sont lues une fois, au dépôt.

## Ce qui suit

Le fil (le journal mêlé à la conversation de l'orchestrateur), seconde vue de la page ; un artefact lien (une PR).
