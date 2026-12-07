# ADR 0088 — Les templates venus d'un dépôt : la bibliothèque de l'instance, l'amont, l'avatar et l'agent tirés

**Amendé par l'ADR 0116 (D2, D3)** : le fonds est dans `debussy.library` ; les templates restent à Agent, repliés dans `create`.

**Statut** : proposé (2026-11-21), amendé par l'ADR 0093 et, pour D1, le 2026-11-24 (carte 165), carte 102 de l'instance medicis, cadrage validé par le Directeur, en attente de sa confirmation pour les
onze décisions ci-dessous (D9 à D11 et le remplacement de D6 viennent de la correction du Directeur après validation, le 2026-11-22). **Étend** l'ADR 0077 (tirer, épingler, faire sien : aux avatars et aux agents d'un dépôt, plus seulement aux
skills). **Amende** l'ADR 0067, D4 (un agent tiré d'un dépôt ne porte pas de ligne `template`, sa provenance est sa ligne du lockfile) et
l'ADR 0076 (la provenance d'un agent tiré d'un dépôt n'est plus un mot dans son fichier). Amendé (D12, 2026-11-24, carte 167) : le tirage d'un
agent épingle les skills qu'une source branchée offre ; (D3, D4, 2026-11-25, carte 167, T5) la sorte `persona`, tirée avec son avatar.

## Le contexte

Les templates d'agent vivent dans le paquet Debussy, et les avatars dans l'instance, à la main. Le Directeur veut un dépôt public,
`debussy-templates`, que les instances lisent et dont elles tirent ce qu'elles veulent : des avatars, des agents, plus tard des boards. Le
mécanisme existe déjà pour les skills (ADR 0077) : une source branchée, une ligne tirée à un commit, une mise à jour qu'on lit puis
qu'on applique. Cet ADR le généralise sans le refaire, et écrit les points que le cadrage laissait ouverts.

## Les décisions

**D1. L'avatar est un fichier par template.** Dans le dépôt, `avatars/<mot>.<ext>` : une image, sans métadonnées, sans dossier autour. Il
est tiré au même chemin dans l'instance, ce qui est déjà la convention (`avatars/bach.png`), et le `persona.face` d'un agent le cite tel
quel. Même forme pour les autres : `agents/<mot>.toml`, plus tard `boards/<mot>.toml`. Un dossier qui ne contient qu'un fichier serait une
note de trop.

> **Amendement du 2026-11-24 (carte 165).** Dans le dépôt, un avatar est `avatars/<mot>.<ext>` **ou** `avatars/<collection>/<mot>.<ext>`,
> **un seul niveau** de sous-dossier : la **collection** (« theme » reste écarté, il est pris par la palette et le style de la console). C'est
> une convention de dossiers, comme le catalogue de D3 : ni manifeste ni métadonnées. Seule la sorte `avatar` la connaît ; `Upstream`, `Line` et
> le lockfile ne changent pas. Côté instance, rien ne bouge : l'avatar tiré reste à `avatars/<mot>.<ext>`, et la collection ne se lit que
> dans le `path` de sa ligne `[[avatar]]`. Tirer une collection ajoute les avatars qui manquent à l'instance, saute ceux qu'elle a (jamais
> d'écrasement) et suit D2 pour le reste, tout ou rien. Deux chemins pour le même mot dans la source (deux collections, ou une collection et la
> racine) sont refusés `AMBIGUOUS` en nommant les deux, rien n'est écrit : l'instance est à plat. **Perte assumée** : un avatar tiré avant que
> la source ne le range dans une collection a une ligne qui cite `avatars/<mot>.<ext>`, chemin qui n'existe plus dans la source ; l'image
> reste et rien ne casse, mais son signal de mise à jour ne vient plus. Pour des portraits qui changent rarement, c'est acceptable.

**D2. Des images matricielles seulement, 2 Mio au plus.** Un `.svg` venu de l'extérieur est refusé : il peut porter du script et
s'exécuterait dans la console, le risque que le cadrage a déjà écarté pour le CSS. Le plafond de 2 Mio couvre les portraits actuels
(environ 500 Ko). La taille est lue avant le contenu.

**D3. Le lockfile s'appelle `library.toml`.** Une table par sorte : `[[source]]`, `[[skill]]`, `[[avatar]]`, `[[agent]]`. L'ancien
`skills.toml` est encore lu pendant une version, puis migré à la première écriture (`library.toml` l'emporte si les deux existent).
*Amendé le 2026-11-25, carte 167 (ADR 0096) :* `[[persona]]` entre dans la liste, **en dernier** (les tables d'un fichier existant ne bougent pas). Une
persona se tire **avec son avatar**, chacun avec sa ligne, à la même version, alors que l'agent, lui, ne tire jamais son visage (D6 ne change pas).

**D4. La ligne d'un template se comporte comme celle d'un skill fait sien.** Elle dit d'où vient le fichier (`source`, `path`, `version`)
et sert de point de départ pour repérer une mise à jour (ADR 0077, D3). Elle survit au débranchement de la source, et le fichier de
l'instance reste la référence : Debussy n'y touche jamais de lui-même. *Étendu le 2026-11-25, carte 167 (ADR 0096) :* la même règle vaut pour un
choix de l'instance, qui n'est jamais écrit dans un fichier tiré ; un tirage ne crée donc aucune ligne de `cast.toml`, et « Remplacer » ou « Garder » une
persona ne l'ouvre pas.

**D5. Garder un avatar avance la version de sa ligne, sans toucher au fichier.** Sinon le signal ne s'éteindrait jamais. Ce n'est pas
« ignorer une version », que l'ADR 0077 écarte pour les skills : la version d'une ligne d'avatar dit la dernière version amont que le
Directeur a vue, et rien d'autre. Remplacer écrit l'image de l'amont et avance la version ; garder la laisse. Dans les deux cas le signal
s'éteint, et il revient au prochain changement amont.

**D6. (Remplacée par D9.) La comparaison côte à côte ne s'affiche plus dans « À votre attention ».** Elle y était écrite en attendant la
Bibliothèque de la console. Elle vit maintenant dans l'onglet Mises à jour de la page Bibliothèque, à côté des skills, avec « Remplacer » et
« Garder » qui font ce qu'ils faisaient (D5). Il y a une raison de structure : la règle de lint des couches interdit à la couche instance de
dessiner un composant de la couche agent, et inversement, donc ce composant va dans la couche agent. « À votre attention » ne garde qu'une
ligne pour tous les avatars changés (avec leur nombre et leurs noms), dont l'acte mène à cet onglet.

**D7. Un agent tiré d'un dépôt ne reçoit pas de ligne `template = …`.** Sa provenance est sa ligne `[[agent]]` de `library.toml`. Un
fichier qui en porte déjà une est refusé au tirage, pour ne pas se confondre avec un template du paquet (qui garde sa ligne, ADR 0076).

**D8. Les commandes vont sous `debussy instance`.** `instance avatars …` et `instance agents …`, ce dernier étendu aux templates d'un dépôt.
Une source se branche toujours par `debussy skills source add`. **Amendée :** la page Bibliothèque n'a pas besoin que cette commande soit
renommée, et un renommage visible exige une période d'alias : il reste à faire, dans une petite carte à part.

**D9. Une seule page, `/library`, « Bibliothèque », remplace `/skills`.** Les sources sont déjà communes à toutes les sortes (une seule
table `[[source]]`), donc une seconde page pour les templates obligerait à brancher les sources à deux endroits. La page garde les trois
onglets de la page Skills (Catalogue, Sources, Mises à jour) ; le catalogue a un sélecteur de sorte (Skills, Agents, Avatars), gardé dans
l'URL, et une sorte qui n'existe pas encore n'y paraît pas. Le panneau « Bibliothèque » de la page Instance y mène, comme celui des Boards
mène aux boards. Pas `/instance/library` : l'entrée « Bibliothèque » de la barre latérale s'allumerait en même temps que l'entrée Instance.
Les anciennes adresses (`/skills`, `/skills?tab=libraries`, `/skills/<n>`) redirigent. Dans la console, on dit « Source » pour un dépôt
branché, et « Bibliothèque » seulement pour la page et pour l'ensemble de ce que l'instance tire.

**D10. La liste des commandes de la CLI est écrite dans le runtime, et le domaine vérifie les commandes citées.** La règle « commande citée
que la CLI n'a pas » vivait dans la CLI, or le gateway tourne dans un autre processus et n'a pas le droit de l'importer. `debussy start`
écrit la liste dans `<runtime>/cli-commands.json`, et le domaine vérifie à partir de ce fichier : la règle est écrite une fois et vaut pour
la CLI comme pour le gateway. Un tirage qui cite une commande inconnue est refusé (`BAD_COMMAND`) avant toute écriture. Sans liste, chaque
commande citée est donnée comme non vérifiée, avec « relancez `debussy start` ».

**D12. Le tirage d'un agent épingle les skills qu'une source branchée offre, à la version montrée.** *Amendé le 2026-11-24, carte 167.*
Un skill qu'un agent installe est dans l'un de trois états, que l'écran de tirage dit et que l'aperçu rend (`skills_needed`) : *là*
(l'instance l'a, ou il est déjà épinglé), *à épingler* (une source déjà branchée l'offre : l'écran montre la source et le commit de sa copie)
ou *inconnu* (personne ne l'offre). C'est la règle que le lancement applique pour trouver le dossier d'un skill (`Library._folder_of`),
écrite une fois et lue par l'aperçu, par la page de l'agent et par le lancement. Le tirage renvoie les skills « à épingler » avec la version
montrée (`pins`) ; toutes les vérifications passent avant la moindre écriture (agent : `MOVED`, `BAD_COMMAND`, `EXISTS` ; skills : la copie
de la source tient-elle toujours cette version, sinon `MOVED`, et le skill se télécharge-t-il, sinon `UPSTREAM`), puis les lignes `[[skill]]`
sont écrites d'un coup, puis l'agent et sa ligne `[[agent]]`. Le tirage ne branche jamais de source et n'en ajoute aucune. Un skill
inconnu ne bloque rien : au lancement, `Isolation.missing` le garde, et la page de l'agent le marque (`AgentView.skills_missing`), au lieu que
la session le perde en silence. Cela corrige un trou : l'aperçu comptait « manquant » un skill qu'une source offrait, et le tirage
n'épinglait rien.

**D11. Les templates du paquet restent hors de la Bibliothèque.** Ils ne viennent pas de l'extérieur : ils restent accessibles par la CLI
et par la ligne `unfilled` de l'attention. La Bibliothèque ne montre que ce qui vient d'une source.

**Reportés, avec leur raison.** *Étape 4, la mise à jour d'un agent tiré* : d'après D4, il se comporte comme un skill fait sien, que la page
montre déjà sans acte de mise à jour, avec seulement « sa source a bougé » ; une pastille suffit à la page (un champ, donné par
`Upstream.moved`), le reste (deux diffs, la proposition du `hr`) passe par un autre circuit. *Étape 5, les boards* : une sorte qui n'existe
pas encore n'apparaît simplement pas dans le sélecteur, et la création d'un board vit sur `/instance/boards`, pas dans la Bibliothèque.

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
- Le glossaire : « Skill library » devient « Library », « Avatar » y entre, et « Source » y est dit pour un dépôt branché.
- La page Skills devient la page Bibliothèque (D9) ; la comparaison des avatars y passe (D6) ; la CLI écrit ses commandes dans le runtime (D10).

## Écarté

- **Un dossier par avatar** (image plus métadonnées) : rien ne demande les métadonnées, et le chemin du fichier est déjà ce que l'agent cite.
- **Le SVG.** Voir D2.
- **Une ligne `template` dans l'agent tiré d'un dépôt**, ou une version dans le fichier : la provenance a un seul endroit, le lockfile.
- **Garder comme « ignorer cette version »** : voir D5 et l'ADR 0077.
- **Une seconde page pour les templates, ou `/instance/library`** : voir D9.
- **Tirer le visage avec l'agent, en cascade** : un visage absent est dit, avec la commande qui le tire ; l'agent s'affiche avec son initiale.

## Les risques

- Une source qui réécrit son historique ou disparaît : comme pour un skill (ADR 0077), la copie du fichier de l'instance reste la référence,
  la ligne garde sa provenance, et la mise à jour ne se voit plus. Aucune erreur.
- Un `library.toml` lu par une version qui ne le connaît pas : on garde `skills.toml` lisible pendant une version, puis on le retire.
