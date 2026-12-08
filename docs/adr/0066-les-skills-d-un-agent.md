# ADR 0066 — Les skills d'un agent : les siens, installés depuis les bibliothèques de l'instance

**Amendé par la carte 427** : un agent installe un plugin entier comme un skill (le même geste et la même clé `skills`, un
espace de noms par catalogue). Sa session reçoit un `--plugin-dir` par plugin installé, le dossier épinglé lui-même, après
le plugin `debussy`. Claude Code y lit les skills (`<plugin>:<skill>`), les hooks et les agents du plugin. L'isolation tient :
seul l'agent qui l'installe le reçoit. `--setting-sources ""` et les hooks de l'instance ne changent pas. L'usage d'un skill
`<plugin>:<skill>` compte pour le plugin.

**Amendé par l'ADR 0116 (D2)** : le catalogue des skills vit dans `debussy.library` ; Agent garde l'installation et l'isolation, et le fonds le refuse par un port.

**Statut** : accepté (2026-11-17), carte 2 « Agent : ajout des Skills ». Le Directeur : « je ne veux pas que les agents aient accès
aux skills du repo. Je veux qu'ils aient leurs propres skills. On "installe" depuis des listes de skills chargées dans l'instance. »
Option A retenue après l'essai réel de Claude Code (`docs/research/skills-isolation.md`).
**Amendé par l'ADR 0105 (D1)** : installer et désinstaller un skill sont des clés de l'édition d'un agent (`AgentEdit.install`,
`uninstall` ; `PATCH /agents/{id}` ; `debussy agent edit --add-skill | --remove-skill`), à la place de `install_skills`,
`POST /agents/{id}/skills[/remove]` et `agent skill add|remove`.

## Les décisions

1. **Une bibliothèque est une source** : un dépôt Git (`owner/repo` ou une adresse) ou un dossier ; chaque `SKILL.md` qu'elle contient est
   un skill. L'instance branche ses sources dans `skills.toml` (`[[source]] source = "…"`), à la racine de son dépôt, non commité. Un dépôt Git est
   cloné (superficiellement) dans le runtime (`<runtime>/skills/sources/`), par le module Git (ADR 0063). Une source sans skill est refusée.
   Le catalogue est l'union des sources, la première à tenir un nom l'emportant.
2. **Installer, c'est écrire `skills = […]` dans le fichier de l'agent** (`agents/<id>.toml`) : l'acte du Directeur. Un nom absent du
   catalogue est refusé (`NO_SKILL`) avant toute écriture. Le champ fait déjà partie de la version de l'agent : l'effet est pour les affectations nées après.
3. **Isolation** : la session d'un agent est lancée avec `--setting-sources ""` (ni les skills du dépôt de travail, ni ceux du compte,
   ni les réglages du projet), un `--plugin-dir` assemblé par Debussy (un plugin `debussy`, qui ne contient que les skills installés, gardé
   par son contenu dans `<runtime>/skills/plugins/`) ; ses skills sont `debussy:<nom>` pour Claude Code. Les skills intégrés de Claude
   Code restent visibles : on ne les gère pas.
   *Amendé (carte 72)* : les hooks de l'instance reviennent. Debussy lit `settings.json` du dossier Claude de l'instance, n'en garde que la
   clé `hooks` et la passe en JSON à `--settings '{"hooks": …}'` (aucun fichier écrit) ; ni `enabledPlugins`, ni `permissions`, ni `env`,
   ni `model`. Les chemins des hooks sont absolus, pas `$CLAUDE_PROJECT_DIR`. Fichier absent, illisible, sans hooks ou à hooks vides :
   aucun `--settings`.
4. **Le `CLAUDE.md` du dépôt est rendu** : retirer la source `project` retire aussi les `CLAUDE.md`. Le core les relit (celui du dossier et
   ceux au-dessus, ses `@imports` résolus, relatifs, cinq niveaux) et les donne par `--append-system-prompt-file`. Les `CLAUDE.md` de
   sous-dossiers, chargés à la demande par Claude Code, ne le sont plus.
5. L'usage d'un skill par un agent se lit des sessions de ses affectations (appels, dernier usage, jamais utilisé), sans nouveau
   registre.
   *Amendé (carte 204)* : à côté de l'usage, chaque skill installé dit s'il peut être appelé. Cet état ne se lit pas des sessions mais des fichiers, à chaque lecture, sans registre : le fichier de l'agent (l'outil `Skill` parmi ses outils, `allowed_tools` non écrit valant tous, ni interdit en entier par l'agent ni par l'instance) et la tête du `SKILL.md` que sa session recevrait (`skills/<nom>`, sinon la copie tirée à sa version, sinon la copie de sa source lue à ce commit, jamais téléchargée). `disable-model-invocation: true` le réserve à l'humain ; `user-invocable` ne compte pas. Le cœur rend un code, `no_tool` avant `human_only`, vide quand le skill est appelable ou que rien ne se lit ; le CLI et la console le disent. L'état décrit le fichier d'aujourd'hui : une affectation garde l'agent de sa naissance, outils compris. L'installation d'un skill non appelable est annoncée, jamais refusée : un skill réservé à l'humain sert encore quand le Directeur le tape.

## Ce que ça change

`Agent.args` ne porte plus `skills` dans `--agents` quand la brique isole (toujours, une fois installée dans une instance) : les skills y
sont le plugin, non la liste d'un agent de Claude Code.
