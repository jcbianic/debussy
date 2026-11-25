# ADR 0093 — La bibliothèque généralisée : un module, des sortes déclarées par leur propriétaire, le board et la palette tirés

**Statut** : proposé (2026-11-23), carte 127 de l'instance medicis, cadrage validé par le Directeur (Go), en attente de sa confirmation
pour les neuf décisions ci-dessous. **Amende** l'ADR 0077 (l'amont n'est plus dans la brique Agent, et le lockfile n'a qu'un verrou) et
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
`palettes/`) en tient lieu : une source n'a rien à écrire pour offrir. La `version` d'une ligne est le commit de 40 caractères, pas un semver.
Une source annonce ce qu'elle offre par sorte (`offers` : `{sorte: n}`) ; elle est refusée quand aucune sorte déclarée n'y trouve rien.

**D4. Portée : l'instance seule.** Ce qui est tiré l'est pour l'instance, jamais pour un board. Un board d'une source cite ses agents par
leur mot (`agent = "critic"`), et un agent tiré d'une source répond à ce mot, bien qu'il n'ait pas de ligne `template` (ADR 0088, D7) : la
résolution lit aussi ses lignes `[[agent]]` ; deux agents pour un même mot restent `BAD_AGENT`.

**D5. Le board est une sorte copiée.** `boards/<mot>.toml`, 256 Kio au plus, vérifié par la grammaire du board sans ses agents. L'écran de
confiance montre la grammaire validée, les états et les types, chaque poste avec sa réponse (`instance`, `générique`, `à tirer` avec sa
source, ou `inconnu`), et, tels qu'ils sont écrits, les `[[test]]` et les routines : ce que le board exécutera, que le Directeur accorde en
tirant. Rien n'est refusé pour cela. En revanche le tirage est refusé (`MISSING_AGENT`) tant qu'un poste cite un agent que l'instance ne
déclare pas, car `sync` laisserait le fichier de côté ; le mot d'un template du paquet passe (agent générique). Rien n'est tiré en
cascade. Le board reçoit un id émis (ADR 0076), son fichier est identique octet pour octet à celui de la source, et sa ligne `[[board]]`
porte le commit. Une pastille « la source a bougé » signale un changement de son fichier dans la source ; il n'y a ni diff ni migration des
cartes en cours (reporté). Tirer est l'acte du Directeur seul.

**D6. La palette est une sorte copiée, en données seulement.** `palettes/<mot>.toml`, deux tables `[light]` et `[dark]` qui donnent les
jetons couleur `--sk-*`. Chaque valeur est vérifiée comme une couleur : `#rgb`, `#rrggbb`, `#rrggbbaa` ou `rgb()` ; `url(…)`, `var(…)` et
tout le reste sont refusés (`BAD_PALETTE`, qui nomme la clé et le mode). Chaque jeton est présent dans les deux modes, et `docked` est
opaque (ADR de l'apparence : ce qui est fixé en pied de page cache ce qui défile dessous). Les jetons composés (`accent-fill`, `glow`,
`aura-a`, `aura-b`, `texture`, `float`, `cast`) sont des dégradés, des ombres ou des `var()`, pas des couleurs : la console les calcule
depuis les jetons couleur. Aucun CSS n'est tiré, ni style, ni texture, et la palette n'a pas d'id émis. Un test garde que les jetons de la
palette Orbite sont exactement les jetons couleur et les jetons composés. Seule une pastille signale que la source a bougé.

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

## Ce qui ne change pas

Les skills, avatars et agents se tirent comme avant (l'extraction ne change aucun comportement) ; la page `/library` et ses trois onglets ;
les templates du paquet restent hors de la Bibliothèque (ADR 0088, D11).

## Reporté

Les styles, le CSS et les textures tirés ; une portée par board ; un manifeste ; le semver ; le tirage en cascade des dépendances (`[[requires]]` n'en est pas un, D11) ; la mise
à jour d'un agent ou d'un board déjà tiré (diff, migration) ; une page parente `/library` dans le shell, où chaque couche fournirait l'onglet
de sa sorte : on l'ouvrira quand une extension voudra sa propre sorte.

## Les mots

- **Sorte** (*kind*) : ce que le module sait tirer, déclaré par la brique qui la possède (D2).
- **Amont** (`Upstream`) : le module, qui garde les copies des sources, les copies tirées, le lockfile et les versions.
- **Palette** : les couleurs de la console, en clair et en sombre ; elle peut être tirée dans l'instance, en données (D6).
