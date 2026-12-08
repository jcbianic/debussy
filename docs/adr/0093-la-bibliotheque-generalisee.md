# ADR 0093 — La bibliothèque généralisée : un module, des sortes déclarées par leur propriétaire, le board et la palette tirés

**Amendé par la carte 427** : une sorte `plugin`, épinglée et non copiée, déclarée par `Skills` (`[[plugin]]`, ajoutée en
dernier à `KINDS`). On épingle un dossier nommé d'une source, au commit de sa copie, et seulement s'il contient
`.claude-plugin/plugin.json` (le nom vient du manifeste ; `debussy` est refusé). La sorte ne déclare aucun `offered` : rien
n'est deviné entre deux plugins du même nom dans une source. Le catalogue montre ce qu'apporte le plugin (skills, hooks,
agents, commandes, serveurs, autres). Il ne se fait pas sien et se met à jour avec son diff, comme un skill tiré.

**Amendé par l'ADR 0116 (D2)** : la bibliothèque porte aussi skills, personas avec le cast, et avatars ; elle ne nomme aucun agent.

**Statut** : proposé (2026-11-23), amendé le 2026-11-24 (carte 166), puis le 2026-12-02 (carte 313 : D6, D12 et D13). Carte 127 de l'instance medicis, cadrage validé par le Directeur
(Go), en attente de sa confirmation pour les dix décisions ci-dessous. La carte 166 (cadrage validé) réécrit D5, ajoute D10 et retouche D3,
« Reporté » et « Les mots ». **Amende** l'ADR 0077 (l'amont n'est plus dans la brique Agent, et le lockfile n'a qu'un verrou) et
l'ADR 0088 (D8 : les commandes de source passent sous `debussy library` ; les sortes sont déclarées, plus codées ; `runtime/skills/` devient
`runtime/library/`). Laisse intactes les décisions de 0077 et 0088 qui ne sont pas citées ici.

## Le contexte

La Bibliothèque tire des skills, des avatars et des agents depuis un dépôt, mais tout ce code vit dans la brique Agent : trois copies de la
découverte et des versions (`_offered`, `_path`, `moved`, `keep`), et cinq endroits à toucher pour ajouter une sorte. Un board ou une palette
ne peuvent donc pas être tirés. De plus, deux tirages simultanés (la CLI et le gateway) lisent `library.toml`, chacun modifie sa copie puis
l'écrit : la seconde écriture perd la ligne de la première.

## Les décisions

**D1. Un module `debussy.library`, sur sa propre couche.** Il est extrait d'`agent/` (`lockfile.py`, `upstream.py`). C'est un module, pas
une brique : il ne nomme aucune brique et n'a pas de table. Sa couche est la sienne, entre celle d'Agent et celle de Session : il emploie
le module Git, et dans le contrat `layers` deux modules d'une même couche ne peuvent pas s'importer, donc « à côté de Session » il ne
pourrait pas importer Git. Son service garde le nom `Upstream` (l'amont) ; la classe `Library` d'Agent, qui range les skills, garde le sien.

**D2. La sorte est déclarée par son propriétaire.** Une sorte (*kind*) est ce que le module sait tirer sans en connaître le sens : un
dossier de la source, une forme (un fichier, ou un dossier), une règle de nom, une taille maximale, une vérification et un mode, **épinglé**
(téléchargé dans le runtime, jamais lu par un agent : le skill) ou **copié** (écrit dans l'instance : l'avatar, l'agent, le board, la
palette). La brique qui possède la chose déclare sa sorte à son `wire`. Le module rend un contenu vérifié ; le propriétaire écrit le fichier
(il sait où et sous quel nom, avec quel id émis) ; le module inscrit la ligne. Le module ne connaît ni skill, ni board, ni palette.

**D3. Pas de manifeste ; la version est le commit entier.** La convention de dossiers (`skills/`, `avatars/`, `agents/`, `boards/`,
`palettes/`, `styles/`) en tient lieu : une source n'a rien à écrire pour offrir. La `version` d'une ligne est le commit de 40 caractères, pas un semver.
Une source annonce ce qu'elle offre par sorte (`offers` : `{sorte: n}`) ; elle est refusée quand aucune sorte déclarée n'y trouve rien.

**D4. Portée : l'instance seule.** Ce qui est tiré l'est pour l'instance, jamais pour un board. Un board d'une source cite ses agents par
leur mot (`agent = "critic"`), et un agent tiré d'une source répond à ce mot, bien qu'il n'ait pas de ligne `template` (ADR 0088, D7) : la
résolution lit aussi ses lignes `[[agent]]` ; deux agents pour un même mot restent `BAD_AGENT`.

**D5. Le board est une sorte copiée ; un template de board se tire avec tout son arbre.** `boards/<mot>.toml`, 256 Kio au plus, vérifié
par la grammaire du board sans ses agents. Tirer est l'acte du Directeur seul.

- **a. Le template de board.** Un template de board est un fichier de board qui ne cite rien de propre à une instance : ses postes et ses
  recrues désignent leurs agents par des mots (`agent = "developer"`), jamais par des ids émis. Ce n'est pas un nouveau format, la grammaire
  du board le lit déjà, et il n'y a pas de manifeste. Les briefs et les `[[test]]` restent du texte libre : aucune règle n'y voit un id ou
  un dépôt cité, seuls la discipline de la source et l'écran de confiance en protègent.
- **b. L'emplacement de dépôt.** Une table `[[repositories]]` dont `repository = ""` est un emplacement de dépôt. Elle n'est admise qu'à
  la lecture d'un template, par l'écran de confiance et par le tirage ; partout ailleurs elle est refusée. C'est le seul réglage du
  tirage : le Directeur nomme un dépôt `owner/name` pour chaque emplacement.
  - Le tirage écrit ces valeurs dans le texte du fichier, garde le reste octet pour octet, puis relit le fichier : s'il ne se lit plus,
    il est refusé.
  - Un template sans emplacement donne un board qui travaille sur le Produit de l'instance.
  - Un board de l'instance n'a jamais d'emplacement vide.
- **c. L'arbre se calcule.** Personne ne l'écrit.
  - Le board apporte les mots de ses postes et de ses recrues, et le `skill` de ses artefacts.
  - Un agent à tirer apporte ses skills et son avatar.
  - Chaque nœud reçoit une réponse : `instance` (l'instance l'a déjà), `générique` (le mot d'un template d'agent du paquet, que l'instance
    n'a pas : l'agent générique le sert), `à tirer` (avec sa source et sa version) ou `inconnu` (avec sa raison). Un mot est servi par
    l'agent de l'instance s'il existe, sinon par celui d'une source, sinon par l'agent générique.
  - L'écran de confiance montre, comme avant, la grammaire validée, les états et les types, les `[[test]]` et les routines tels qu'ils
    sont écrits. Il montre en plus les droits entiers de chaque agent à tirer, agent par agent et sans résumé : outils accordés et
    refusés, chemins gardés, commandes citées. C'est le pouvoir que le Directeur accorde en tirant.
- **d. Le tirage prend l'arbre en un seul geste.**
  - Tout est vérifié d'abord, et rien n'est écrit si une vérification échoue : `MOVED` pour une source qui a bougé depuis l'écran,
    `BAD_COMMAND` pour une commande citée qui n'existe pas, `MISSING_AGENT` pour un agent inconnu (qu'aucune source n'offre, par exemple
    l'id d'une autre instance), `BAD_AGENT` pour un mot que serviraient deux agents, et un emplacement de dépôt resté sans valeur.
  - Puis tout est écrit de bas en haut : les skills, les avatars, les agents, enfin le board.
  - Chaque étape est idempotente : tirer de nouveau un arbre déjà tiré en partie ne réécrit rien de ce qui est là. Une panne au milieu
    laisse des dépendances utilisables et visibles, jamais un board orphelin.
  - Un skill ou un avatar inconnu est signalé, sans bloquer le tirage.
  - Board orchestre la cascade par les verbes de tirage qu'Agent expose, et ne touche aucun fichier d'Agent.
- **e. Ce qui ne change pas.** Le board reçoit un id émis au tirage (ADR 0076) ; son fichier est celui de la source, octet pour octet hors
  les valeurs des emplacements ; sa ligne `[[board]]` porte le commit. Une pastille « la source a bougé » signale un changement de son
  fichier dans la source ; il n'y a ni diff ni migration des cartes en cours (reporté).

**D6. La palette est une sorte copiée, en données seulement.** `palettes/<mot>.toml`, deux tables `[light]` et `[dark]` qui donnent les
jetons couleur `--sk-*`. Chaque valeur est vérifiée comme une couleur : `#rgb`, `#rrggbb`, `#rrggbbaa` ou `rgb()` ; `url(…)`, `var(…)` et
tout le reste sont refusés (`BAD_PALETTE`, qui nomme la clé et le mode). Chaque jeton est présent dans les deux modes, et `docked` est
opaque (ADR de l'apparence : ce qui est fixé en pied de page cache ce qui défile dessous). Les jetons composés (`accent-fill`, `glow`,
`aura-a`, `aura-b`, `texture`, `float`, `cast`) sont des dégradés, des ombres ou des `var()`, pas des couleurs : la console les calcule
depuis les jetons couleur. Aucun CSS n'est tiré (le style est une autre sorte, D12), et la palette n'a pas d'id émis. Un test garde que les jetons de la
palette Orbite sont exactement les jetons couleur et les jetons composés. Seule une pastille signale que la source a bougé.

*Amendé (carte 313).* Une palette peut donner, dans un mode, les jetons composés, en couleurs. `glow` y est la couleur de la lueur, et une
couleur transparente l'éteint. Ceux qu'elle ne donne pas, la console les compose comme avant.

**D7. Un seul verrou sur `library.toml`.** Toute écriture passe par `edit(kind, change)` : elle prend un `fcntl.flock` sur
`<runtime>/library.lock` (dans le runtime, jamais dans le dépôt de l'instance), relit le fichier, applique le changement, écrit dans un
fichier temporaire et le renomme. Le travail lent (clone, téléchargement) se fait avant, hors verrou ; chaque appelant passe son changement,
jamais une liste lue plus tôt. Les tables inconnues sont conservées à l'écriture, pour qu'une version qui connaît une sorte de plus ne soit
pas défaite par une qui l'ignore.

**D8. `runtime/library/`.** Seuls les dossiers `sources/` et `pulled/` quittent `runtime/skills/` ; au premier accès, un `os.rename`
atomique les déplace s'ils existent et que la cible est absente, et rien n'est supprimé. `runtime/skills/context` (l'isolation, chez Agent)
et `runtime/skills/plugins` (l'adaptateur Claude, chez Session) restent où ils sont : ils ne sont pas la Bibliothèque.

**D9. `debussy library source`.** Les commandes `add`, `list`, `remove` et `update` des sources passent de `debussy skills source` à
`debussy library source`, puisqu'une source est commune à toutes les sortes. `skills source` reste une version comme alias caché, qui
écrit un avis de dépréciation sur stderr ; puis il disparaît. Il n'y a pas de `debussy board pull` : la commande viendra quand un second usage la demandera.

**D10. La sorte `persona`.** *Ajouté le 2026-11-25, carte 167 (ADR 0096).* La brique Agent la déclare à son `wire`, comme l'avatar : le dossier
`personas/`, un fichier `<mot>.toml` chacune, 64 Kio au plus, **copiée** dans l'instance, sa ligne `[[persona]]` écrite en dernier dans `library.toml`.
Le module la compte dans `offers` (`{persona: n}`) et en tient une source pour non vide ; la brique vérifie le fichier par la grammaire de
`persona_of` et tire avec elle l'avatar que son `face` cite, offert par la même source.

**D11. `[[requires]]`, une dépendance limitée.** *Ajouté le 2026-11-25, carte 167.* Un agent dit dans quelles sources chercher ses skills :
des blocs `[[requires]] sources = [...]` de son fichier. Un bloc est satisfait quand l'une de ses sources est branchée (OU) ; tous les blocs
doivent l'être (ET). Un skill qu'aucune source branchée n'offre est `to_plug` (avec les sources des blocs non satisfaits, un bouton « Brancher X »
chacune dans l'aperçu) quand un bloc ne l'est pas, `unknown` sinon. La clé ne porte ni version ni cascade et ne branche jamais rien : brancher
reste l'acte séparé du Directeur, après lequel l'aperçu est relu et le skill passe à « à épingler ».

**D12. Le style est une sorte copiée, en données seulement.** `styles/<mot>.toml` donne une `base`, l'un des styles de la console, et des
valeurs prises dans une liste blanche, chacune typée et bornée : les polices (nommées parmi celles que la console connaît), les rayons, la
taille, la graisse et la casse des titres, la densité, l'élévation, le verre, la texture et sa taille. Aucune chaîne CSS n'est admise : une
clé inconnue ou une valeur hors de ses bornes est refusée (`BAD_STYLE`, qui nomme la clé). La console vérifie de nouveau les valeurs avant
de les écrire sur `<html>`. Un style tiré devient le choix `library:<mot>` dans Apparence. Comme la palette, il n'a pas d'id émis, et
seule une pastille signale que la source a bougé. *Skin* n'est pas une sorte : c'est le rayon de la Bibliothèque qui regroupe les palettes
et les styles.

*Amendé (carte 313).* La grammaire gagne cinq clés : `title-tracking` (em, de −0,05 à 0,1), `label-tracking` (em, de 0 à 0,3), `font-label`
(`ui` ou `mono`, la police des étiquettes), `stroke` (px, de 1 à 3) et `round` (px, de 0 à 99, l'arrondi des pastilles). Elle gagne aussi
deux mots : la texture `dots` (des pois de la couleur de texture, au pas de `texture-size`) et l'élévation `print` (une ombre dure décalée
de 3 px). Chaque style que livrait le core s'écrit ainsi tel quel sur la base `orbite`.

**D13. Le core n'embarque qu'une apparence.** *Ajouté (carte 313).* La console livre le style Orbite et deux palettes : Orbite, et Contraste,
gardée pour l'accessibilité (AAA, lisible sans source branchée). `BASES = ("orbite",)` : un style tiré se pose sur Orbite. Strip, Partition,
Estampe, Clavier et le style Contraste se tirent de debussy-templates. Un choix mémorisé qui n'existe plus retombe sur Orbite, et l'ancien
cookie d'un choix unique (avant la séparation palette/style, `debussy-skin`) n'est plus lu. Le mécanisme de tirage (D6, D12) ne change pas.

## Ce qui ne change pas

Les skills, avatars et agents se tirent comme avant (l'extraction ne change aucun comportement) ; la page `/library` et ses trois onglets ;
les templates du paquet restent hors de la Bibliothèque (ADR 0088, D11).

## Reporté

Le choix, au tirage, de l'agent qui sert un mot ; un CSS libre, des images ou des polices venues d'une source ; la vérification des
contrastes ; une portée par board ; un manifeste ; le semver ; la mise à jour d'un agent ou d'un board déjà tiré (diff, migration) ; une page parente `/library` dans le shell, où chaque couche fournirait l'onglet
de sa sorte : on l'ouvrira quand une extension voudra sa propre sorte.

## Les mots

- **Sorte** (*kind*) : ce que le module sait tirer, déclaré par la brique qui la possède (D2).
- **Amont** (`Upstream`) : le module, qui garde les copies des sources, les copies tirées, le lockfile et les versions.
- **Palette** : les couleurs de la console, en clair et en sombre ; elle peut être tirée dans l'instance, en données (D6).
- **Template de board** : un fichier de board qui ne cite rien de propre à une instance, son équipe désignée par des mots (D5 a).
- **Emplacement de dépôt** : une table `[[repositories]]` laissée vide dans un template de board, remplie par le Directeur au tirage (D5 b).
- **Skin** : le rayon de la Bibliothèque qui regroupe les palettes et les styles ; ce n'est pas une sorte (D10).
- **Style** : le reste de l'apparence de la console (polices, rayons, densité, textures) ; il peut être tiré dans l'instance, en données
  bornées, sans CSS (D12).
