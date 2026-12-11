# ADR 0096 — La persona et la distribution : qui joue un agent est un choix de l'instance, hors du fichier de l'agent

**Amendé par la carte 456** : la section « La migration (carte 167, T4) » décrit un verbe que la carte 318 (d55b5ae86) a retiré. Une migration des fichiers de l'instance (`agents/`, `boards/`, `cast.toml`, `debussy.toml`) est une carte de l'intendant, qui applique le diff et le valide (`debussy board check`, `debussy agent list`). Ce n'est jamais un verbe du cœur : `test_the_core_has_no_migration_verb_but_the_ledgers` le tient.

**Amendé par l'ADR 0116 (D2)** : le fichier de persona et `cast.toml` passent à `debussy.library`, indexés par un id opaque ; l'agent garde `edit(persona=)`.

**Statut** : proposé (2026-11-24), carte 167 de l'instance medicis. Le Go du Directeur porte sur le cadrage ; ce ticket (T2) livre la lecture.
L'écriture (T3), la migration (T4, livrée) et la sorte de la Bibliothèque (T5) complètent cet ADR dans leurs propres pull requests.
**Amendé par l'ADR 0105 (D1)** : associer une persona à un agent est une clé de son édition (`Assignments.edit`, `AgentEdit.persona`,
`PATCH /agents/{id}`, `debussy agent edit --persona MOT | --no-persona`) ; `cast`, `PUT /agents/{id}/persona` et `agent cast` disparaissent.

## Le contexte

Le nom, le visage et la personnalité d'un agent sont écrits dans son fichier, `[persona]`. Changer qui joue un rôle oblige donc à
réécrire l'agent ; pour un agent tiré d'une source (ADR 0088), c'est modifier un fichier qu'une mise à jour remplacera. Le Directeur
l'a refusé trois fois : tirer une persona sans tirer l'agent, associer comme il l'entend, et ne jamais voir son association défaite par
une mise à jour.

## Les décisions

**D1. La règle : aucun choix de l'instance n'est écrit dans un fichier tiré. Elle ne couvre que la distribution.** Qui joue quel agent
est un choix de l'instance : il vit dans un fichier à elle. Le titre, les skills, l'apprentissage changent le rôle lui-même : ils restent
dans le fichier de l'agent, comme un écart volontaire. Sortir tout le rôle du fichier obligerait à recopier le format de l'agent dans
l'instance. *Prix* : un agent tiré dont on a changé le rôle aura un écart à trancher à sa mise à jour.

**D2. `personas/<mot>.toml`.** Une persona est un fichier de l'instance dont l'identité est son mot, le nom du fichier
(`[a-z][a-z0-9-]{0,31}`), jamais un id émis (ADR 0076, amendé). Clés : `name` (requis, une ligne, 60 caractères au plus), `face` (le
chemin relatif d'une image du dépôt), `personality` (un texte). Toute autre clé est refusée (`BAD_PERSONA`, en disant où).

**D3. `cast.toml`, la distribution.** À la racine de l'instance, à côté de `library.toml`. Une ligne par agent, `<id d'agent> = "<mot>"`,
des clés de premier niveau et rien d'autre : le fichier est la distribution. Absent, il vaut une distribution vide ; qui ne se lit pas ne
distribue personne et le dit. Je m'écarte ici de l'exemple de l'avis 3 de l'architecte (une table `[cast]`) par frugalité.

**D4. Une persona tient un seul agent à la fois** (décision 1 de la PO). Le nom sert à reconnaître un agent : deux agents du même nom
tromperaient le Directeur. *Prix* : pour réutiliser une persona il faut la dupliquer. Le doublon sera refusé à l'écriture (T3) ; écrit
à la main, il est signalé sans rien bloquer : les deux agents ont la persona et se lancent.

**D5. La persona du jour** (décision 2 de la PO). L'affichage et chaque lancement prennent la persona que `cast.toml` associe ce jour-là,
même pour une affectation reprise. Versions, coûts et apprentissages restent attachés à l'id de l'agent. *Prix* : une conversation
reprise change de nom en cours de route, et le passé s'affiche sous le nouveau nom. Une seule règle de résolution, `Personas.of` :
1. une ligne pour l'agent et un fichier de persona qui se lit : cette persona ;
2. une ligne dont le mot n'a pas de fichier, ou dont le fichier ne se lit pas : aucune persona. On ne retombe pas sur l'ancien bloc,
   car la ligne exprime un choix ; c'est signalé ;
3. pas de ligne : l'ancien bloc `[persona]` de l'agent, s'il a `name`, `face` ou `personality` ; sinon aucune ;
4. une ligne dont l'id n'a pas de fichier d'agent (orpheline) est ignorée et signalée ;
5. deux lignes sur le même mot : les deux agents l'ont, c'est signalé.

**D6. L'agent porte `title` et `description`.** Au premier niveau de `agents/<id>.toml` (60 et 280 caractères au plus), hors version et
hors kit, comme l'était `[persona].title`. Écrits au premier niveau et dans `[persona]`, c'est `BAD_AGENT`. L'écriture du Directeur
(`set_title`) va au premier niveau, sauf dans un fichier dont `[persona]` en porte déjà un : il se modifie là, pour ne rien doubler avant la
migration.

**D7. Le nom affiché**, dans cet ordre : le nom de la persona du jour, sinon `title`, sinon le mot du modèle (la provenance, ADR 0088),
sinon « agent sans nom ». La règle qui départage deux agents de même nom ne change pas. Le visage est celui de la persona du jour : sans
persona, la console dessine l'initiale. La consigne (« Tu t'appelles X. » et la personnalité) vient de la persona du jour seule.

**D8. L'ancien bloc `[persona]` est lu une version de plus**, seulement là où `cast.toml` n'a pas de ligne. Le refuser, avec un message
qui cite la commande de migration, est pour la version suivante, hors de cette carte.

**D9. Ce que l'affectation garde.** `Agent.kept()` ne garde plus la persona ; `from_kept` jette la clé des lignes anciennes, qui
deviennent de l'histoire. L'empreinte ne bouge pas : `VERSIONED` n'a jamais compté la persona, et ni `title` ni `description` n'y
entrent.

**D10. Ce que l'attention de l'instance dit.** Une sorte `miscast`, ton `info`, sans acte : les personas en cause (jamais un id) et, pour un
fichier illisible, la raison.

## Les verbes (carte 167, T3)

Le Directeur seul écrit (`DIRECTOR` pour tout autre appelant), et `Personas` est le seul écrivain de `cast.toml` et de `personas/` : jamais un
fichier d'agent, un avatar ni `library.toml`.

- **Associer, changer, dissocier** (`Assignments.cast`, `PUT /agents/{id}/persona`, `debussy agent cast --persona MOT | --none`) : une seule
  clé de `cast.toml` est remplacée, ajoutée ou retirée, le reste du fichier intact octet pour octet (`set_cast`, vérifié par `tomllib` comme
  `set_skills`). Refusé `HELD` quand un autre agent, qui a un fichier, joue déjà la persona (il est nommé) ; `NO_PERSONA`, `NO_FILE`.
- **Renommer** (`POST /personas/{mot}/rename`) est un seul acte : le nouveau fichier, puis la ligne, puis le retrait de l'ancien ; si la ligne
  échoue, le nouveau fichier est retiré. Vers un mot pris : `EXISTS`, rien ne bouge.
- **Retirer** une persona qu'un agent joue est refusé `HELD`, avec le nom de l'agent. Une persona libre se retire.
- **Écrire** (`POST` et `PUT /personas`) : un mot vide crée la persona, son mot tiré du nom (`word_of`, `-2` sur un doublon) ; le fichier est
  vérifié par la grammaire de `persona_of` avant d'être écrit.
- **Deux processus** écrivent ces fichiers (la gateway et une CLI) : chaque lecture-modification-écriture est sous un `flock` du runtime
  (`cast.lock`) et s'écrit par un fichier temporaire.
- **`create(name)`** écrit `agents/<id>.toml` vide, une persona de ce nom et sa ligne : un seul acte, dans des fichiers de l'instance, aucun tiré.
- Une persona tirée peut être modifiée ici : c'est un écart volontaire que « Remplacer » écrasera ; le formulaire le dit.
- Après le tirage d'un agent, la Bibliothèque propose « Lui associer une persona » (un lien vers `/agents/<id>?persona=pick`) et n'associe rien.

## La sorte `persona` de la Bibliothèque (carte 167, T5)

Une source offre des personas dans son dossier `personas/` (un fichier `<mot>.toml` chacune). La brique Agent déclare la sorte (ADR 0093, D2 :
le mot est un `KIND` du module, la sorte est **copiée**, 64 Kio au plus) et `Personas` la tire, avec les mêmes verbes que l'avatar.

- **Voir avant de tirer.** `Personas.offered()` lit dans la copie de la source le nom et la personnalité de chaque persona : la personnalité
  entre dans la consigne d'un agent, elle se lit donc avant le tirage. C'est l'écran de confiance d'une persona, sans verbe d'aperçu.
- **Tirer avec son avatar.** `Personas.pull(mots, appelant, version)` vérifie chaque fichier par la grammaire de `persona_of`. Son `face` doit
  être `avatars/<fichier>` offert par **la même source** (sinon `BAD_PERSONA`, rien n'est tiré) et une image raster. Le fichier s'écrit à
  `personas/<mot>.toml` (`EXISTS` s'il est là : rien n'est écrasé), l'avatar s'il manque à l'instance (celui de l'instance est gardé s'il y
  est), puis les lignes `[[persona]]` et `[[avatar]]`, **à la même version**. Une `version` donnée (celle de l'écran) qui a bougé donne `MOVED`.
  Toutes les vérifications passent avant la première écriture.
- **`cast.toml` n'est jamais ouvert** par le tirage, par « Remplacer » ni par « Garder » : la règle de cet ADR (aucun choix de l'instance n'est
  écrit dans un fichier tiré) a pour pendant qu'un tirage n'écrit aucune ligne de distribution. Une persona tirée est libre jusqu'à ce que le
  Directeur l'associe.
- **Remplacer / Garder.** Comme pour un avatar : « Remplacer » écrit le fichier de la source sur celui de l'instance (le nouveau `face`, s'il
  manque, est tiré à la même version) et avance la ligne ; « Garder » avance la ligne et laisse le fichier. La distribution est intacte
  octet pour octet, et le nouveau nom s'affiche partout à la lecture suivante.
- **Renommer, retirer.** Renommer une persona tirée déplace le `name` de sa ligne (le `path` dans la source ne change pas) ; la retirer retire
  sa ligne, l'avatar reste. `PersonaView` dit `state` (`own`, `pulled`, `offered`), `source`, `version` et `update`.
- **Le signal** « la source a bougé » d'une persona tirée passe par l'item `template_changed` de l'attention, dont `names` compte aussi les
  personas (leurs mots).
- Côté surface : `GET /personas/offered`, `POST /personas/pull`, `POST /personas/{mot}/replace|keep`, `GET /personas/{mot}/upstream` ;
  `debussy instance personas list|pull|upgrade|keep` ; la sorte Personas du catalogue, l'onglet Mises à jour et la boîte « Brancher une
  source » de la page Bibliothèque.

## La migration (carte 167, T4)

> Amendé par la carte 456 (voir l'en-tête) : ce verbe n'existe plus ; ce qui suit est l'historique de la décision.

`debussy instance personas migrate [--json]` (`Personas.migrate`, le Directeur seul : `DIRECTOR` depuis une session) fait passer à la
distribution chaque agent qui porte encore `[persona]`. Elle ne commite rien (le core ne connaît pas git) et n'a pas de route : c'est un acte
d'une fois, en CLI, comme le passage de `skills.toml` à `library.toml`.

- **L'ordre pour un agent : la persona, puis la ligne, puis l'agent.** Une interruption laisse donc toujours un état qui se reprend : une
  relance voit la ligne et n'ôte que le bloc ; un fichier de persona écrit sans sa ligne est repris tel quel s'il a le même contenu et qu'aucun
  agent ne le tient, sinon le mot suivant (`-2`) est essayé. Jamais de `ravel-3` pour une reprise.
- **La persona** n'est écrite que si `cast.toml` n'a pas de ligne pour l'agent (une ligne est un choix) et que le bloc a un `name`, un
  `face` ou une `personality`. Son mot vient de `word_of`. `face` est recopié tel quel.
- **L'agent** perd la table `[persona]` ; `title` et `description` montent au premier niveau, avant la première table (`identity.without_persona`,
  pur). Le résultat doit se relire, par `tomllib`, comme « avant, moins `persona`, plus `title` et `description` ».
- **Ce qu'elle refuse de toucher** : une table en ligne (`persona = { … }`), un titre écrit aux deux niveaux, une description sur plusieurs
  lignes, un bloc qui a une personnalité ou un visage sans nom. L'agent est rapporté `manual: <pourquoi>`, n'est pas touché, aucune persona
  n'est écrite pour lui, et les autres continuent. Il l'est encore à chaque relance, tant qu'il n'est pas fait à la main.
- **Idempotence** : quand aucun agent n'a plus de bloc, le rapport est vide (`nothing to migrate`) et aucun fichier n'est ouvert en écriture.
- **À lancer après la mise à jour de Debussy, jamais avant** : un Debussy ancien refuse `title` et `description` au premier niveau.

## La compatibilité

Un Debussy ancien refuse `title` et `description` au premier niveau d'un agent : on migre après la mise à jour de Debussy, jamais avant,
et le dépôt des modèles attend le tag qui contient ce ticket.

## Ce qui est écarté

- **La persona dans `library.toml`** : « l'association est un choix de l'instance, pas une provenance ».
- **La persona dans `debussy.toml`** : c'est la configuration ; un fichier par sujet, écrit par un seul module.
- **`persona = "<mot>"` dans l'agent** : c'est écrire un choix de l'instance dans le fichier tiré, ce que D1 refuse (avis 2).
- **Une table `[cast]`** : rien d'autre n'a à vivre dans ce fichier (D3).
