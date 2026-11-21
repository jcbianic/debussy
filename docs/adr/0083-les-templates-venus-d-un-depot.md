# ADR 0083 — Les templates venus d'un dépôt : la bibliothèque de l'instance, l'amont, l'avatar et l'agent tirés

**Statut** : proposé (2026-11-21), carte 102 de l'instance medicis, cadrage validé par le Directeur, en attente de sa confirmation pour les
huit décisions ci-dessous. **Étend** l'ADR 0077 (tirer, épingler, faire sien : aux avatars et aux agents d'un dépôt, plus seulement aux
skills). **Amende** l'ADR 0067, D4 (un agent tiré d'un dépôt ne porte pas de ligne `template`, sa provenance est sa ligne du lockfile) et
l'ADR 0076 (la provenance d'un agent tiré d'un dépôt n'est plus un mot dans son fichier).

## Le contexte

Les templates d'agent vivent dans le paquet Debussy, et les avatars dans l'instance, à la main. Le Directeur veut un dépôt public,
`debussy-templates`, que les instances lisent et dont elles tirent ce qu'elles veulent : des avatars, des agents, plus tard des boards. Le
mécanisme existe déjà pour les skills (ADR 0077) : une source branchée, une ligne tirée à un commit, une mise à jour qu'on lit puis
qu'on applique. Cet ADR le généralise sans le refaire, et écrit les huit points que le cadrage laissait ouverts.

## Les décisions

**D1. L'avatar est un fichier par template.** Dans le dépôt, `avatars/<mot>.<ext>` : une image, sans métadonnées, sans dossier autour. Il
est tiré au même chemin dans l'instance, ce qui est déjà la convention (`avatars/bach.png`), et le `persona.face` d'un agent le cite tel
quel. Même forme pour les autres : `agents/<mot>.toml`, plus tard `boards/<mot>.toml`. Un dossier qui ne contient qu'un fichier serait une
note de trop.

**D2. Des images matricielles seulement, 2 Mio au plus.** Un `.svg` venu de l'extérieur est refusé : il peut porter du script et
s'exécuterait dans la console, le risque que le cadrage a déjà écarté pour le CSS. Le plafond de 2 Mio couvre les portraits actuels
(environ 500 Ko). La taille est lue avant le contenu.

**D3. Le lockfile s'appelle `library.toml`.** Une table par sorte : `[[source]]`, `[[skill]]`, `[[avatar]]`, `[[agent]]`. L'ancien
`skills.toml` est encore lu pendant une version, puis migré à la première écriture (`library.toml` l'emporte si les deux existent).

**D4. La ligne d'un template se comporte comme celle d'un skill fait sien.** Elle dit d'où vient le fichier (`source`, `path`, `version`)
et sert de point de départ pour repérer une mise à jour (ADR 0077, D3). Elle survit au débranchement de la source, et le fichier de
l'instance reste la référence : Debussy n'y touche jamais de lui-même.

**D5. Garder un avatar avance la version de sa ligne, sans toucher au fichier.** Sinon le signal ne s'éteindrait jamais. Ce n'est pas
« ignorer une version », que l'ADR 0077 écarte pour les skills : la version d'une ligne d'avatar dit la dernière version amont que le
Directeur a vue, et rien d'autre. Remplacer écrit l'image de l'amont et avance la version ; garder la laisse. Dans les deux cas le signal
s'éteint, et il revient au prochain changement amont.

**D6. La comparaison côte à côte s'affiche dans la ligne « À votre attention ».** L'image de l'instance et celle de l'amont, côte à côte,
avec « Remplacer » et « Garder ». La section Bibliothèque de la console est l'étape suivante ; le cadrage dit que la mise à jour d'un
avatar passe d'abord par ce panneau de l'instance.

**D7. Un agent tiré d'un dépôt ne reçoit pas de ligne `template = …`.** Sa provenance est sa ligne `[[agent]]` de `library.toml`. Un
fichier qui en porte déjà une est refusé au tirage, pour ne pas se confondre avec un template du paquet (qui garde sa ligne, ADR 0076).

**D8. Les commandes vont sous `debussy instance`.** `instance avatars …` et `instance agents …`, ce dernier étendu aux templates d'un dépôt.
Une source se branche toujours par `debussy skills source add` ; la renommer reviendra avec la section Bibliothèque.

## Les mots

- **Source** : un dépôt branché (ou un dossier de son dépôt, ADR 0077 D6).
- **Bibliothèque de l'instance** : tout ce qu'elle doit à l'extérieur, c'est-à-dire ses lignes tirées, de toute sorte.
- **L'amont** (`Upstream`) : le mécanisme, qui garde les copies des sources, les copies tirées dans le runtime, le lockfile et les versions.
- **Ligne tirée** : un élément tiré à un commit, une ligne de `library.toml`.
- **Pin** reste l'épingle de version de Debussy (glossaire) : on ne l'emploie pas pour une ligne tirée, qui a une `version`.

## Ce que ça change

- Le lockfile et son nom (D3) ; la sorte `avatar` et la sorte `agent` à côté de `skill` ; un dossier du runtime par sorte, ceux des skills
  (`skills/sources`, `skills/pulled`) ne bougent pas, donc les copies existantes servent toujours.
- Une source qui n'offre que des avatars est acceptée ; un tirage depuis une session est refusé (seul le Directeur écrit).
- Le glossaire : « Skill library » devient « Library », et « Avatar » y entre.

## Écarté

- **Un dossier par avatar** (image plus métadonnées) : rien ne demande les métadonnées, et le chemin du fichier est déjà ce que l'agent cite.
- **Le SVG.** Voir D2.
- **Une ligne `template` dans l'agent tiré d'un dépôt**, ou une version dans le fichier : la provenance a un seul endroit, le lockfile.
- **Garder comme « ignorer cette version »** : voir D5 et l'ADR 0077.
- **Tirer le visage avec l'agent, en cascade** : un visage absent est dit, avec la commande qui le tire ; l'agent s'affiche avec son initiale.

## Les risques

- Une source qui réécrit son historique ou disparaît : comme pour un skill (ADR 0077), la copie du fichier de l'instance reste la référence,
  la ligne garde sa provenance, et la mise à jour ne se voit plus. Aucune erreur.
- Un `library.toml` lu par une version qui ne le connaît pas : on garde `skills.toml` lisible pendant une version, puis on le retire.
