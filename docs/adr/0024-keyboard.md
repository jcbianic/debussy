# ADR 0024 — Le clavier : un seul keymap, une palette, et l'instance qui choisit ses touches

**Statut** : proposé (2026-11-09), en attente du Directeur. Amende l'ADR 0015 (D5 : une table de plus dans `debussy.toml`,
`[shortcuts]`). Vient de sa demande : « un système de raccourcis clavier complet, centralisé et personnalisable au niveau de
l'instance pour assurer toute la navigation dans l'application ».

## Le contexte

La console ne se pilotait qu'à la souris. Le clavier y était épars : deux `defineShortcuts` d'Échap dans `useShell.ts` (fermer le
tiroir, fermer le panneau), un `keydown` à la main sur la page d'une session (fermer la feuille de l'arbre), et une infobulle qui
annonçait `⌘B` pour replier la barre latérale sans qu'aucune touche n'y soit liée. Rien ne disait quelles touches existent, ni ne
permettait à une instance d'en choisir d'autres (un clavier AZERTY, l'habitude d'un autre outil).

## Les décisions

**D1. Une commande, c'est ce que la console fait sur demande.** Aller à une page, montrer une vue de la page (un onglet d'une session),
avancer dans ce qu'elle montre (le lien suivant de l'arbre, la page suivante des sessions), un geste de la console (la palette, replier
la barre latérale ou le panneau, chercher, remonter d'un niveau). Chacune a un **id** stable, par lequel l'instance la nomme, un libellé,
un groupe (« Cette page », « Aller à », « Console ») et ses touches par défaut. Qui la possède la déclare :

- **aller à une page** : chaque page où l'on va a sa commande, dont l'id est son adresse pointée (`/sessions` : `go.sessions`,
  `/observability/host` : `go.observability.host`, `/boards/flux` : `go.boards.flux`). Ce sont les entrées de la barre latérale, celles
  de son pied, les onglets d'Observabilité, et les pages à part (les boards de l'instance, le compte). Une brique donne la touche de son
  entrée avec elle (`NavItem.keys`) ;
- **les commandes d'une page** : la page (un orchestrateur) les déclare tant qu'elle est montée, `useCommands(() => [...])` ;
- **les gestes de la console** : le shell (`CONSOLE_COMMANDS`, `app/utils/keys.ts`), que le layout relie à ce qu'ils font, ou ne liste
  pas quand ils n'ont rien à faire sur cette page (pas de panneau, rien au-dessus dans le fil d'Ariane).

**D2. Un seul clavier, lié une fois.** Le layout réunit les commandes du moment (celles de la page d'abord), les résout avec le choix
de l'instance (D5) en un **keymap**, et le donne à un seul `defineShortcuts` (Nuxt UI) : `useKeymap`. Aucune brique ne lie de touche
elle-même : ESLint le tient (`debussy/one-keymap`, et les présentateurs). Échap n'est pas une commande : il reste ce qui ferme ce qui
est ouvert (le tiroir, le panneau, la feuille, un dialogue), et l'instance ne le choisit pas.

**D3. La grammaire d'un raccourci** : une touche et ses modificateurs, `ctrl`, `alt`, `shift`, `meta` joints par `+` (`meta+k`, `?`,
`ctrl+alt+b`), ou deux touches sans modificateur l'une après l'autre, séparées par une espace (`g s`). `meta` est ⌘ sur macOS et Ctrl
ailleurs (la règle de Nuxt UI). Une touche est un caractère (`?`, `/`, `é`) ou un nom (`escape`, `enter`, `tab`, `backspace`, `delete`,
les flèches, `home`, `end`, `pageup`, `pagedown`, `f1` à `f12`) ; les lettres n'ont pas de casse (`shift+a` pour une capitale). Avec
`alt`, la touche est lue à sa place sur le clavier, pas à son caractère : une lettre, un chiffre, une touche F, une flèche, ou
`escape`, `enter`, `tab`, `backspace`, `delete`. Une suite ne prend ni `-` ni `_`. Un accord avec `ctrl`, `alt` ou `meta` agit même
pendant la saisie dans un champ ; une touche seule ou une suite, jamais (on tape alors du texte).

**D4. La palette** (`⌘K`, ou `?`) liste toutes les commandes du moment, groupées (cette page, aller à, la console), cherchables par leur
libellé, chacune avec son raccourci : c'est le moyen d'aller partout au clavier, et l'aide du clavier. Une infobulle montre le raccourci
lié, jamais un raccourci écrit en dur (celle de la barre latérale, celles de ses entrées repliées).

**D5. L'instance choisit ses touches dans `debussy.toml`**, une table `[shortcuts]` : par id de commande, une chaîne, une liste, ou
`false` pour aucune. Une table imbriquée vaut un id pointé :

    [shortcuts]
    palette = ["meta+k", "?"]
    "go.account" = false

    [shortcuts.go]
    instance = "g d"            # go.instance
    boards.flux = "g f"         # go.boards.flux

Le noyau la lit avec le reste de la définition (`kernel.instance`, `Instance.shortcuts`), la normalise (`Meta+K` → `meta+k`, les
modificateurs dans l'ordre `ctrl`, `alt`, `shift`, `meta`) et refuse ce qui ne se lit pas : un id qui n'en est pas un, une valeur
d'un autre type, un raccourci hors de la grammaire, une même touche donnée à deux commandes (INVALID, `BAD_INSTANCE`, comme tout champ
illisible : `debussy instance show` et la page Instance le disent). Lue au démarrage comme toute la définition, un redémarrage
l'applique : `changes` la compte parmi les champs, la page Instance la montre (« Raccourcis ») et la marque quand le fichier a changé.
La passerelle la sert avec l'instance (`GET /instance`) ; la console ne lit rien d'autre.

**D6. La résolution est celle de la console** (`keymap`, pur) : le choix de l'instance remplace les touches d'une commande (il peut
n'en laisser aucune) ; une touche que l'instance donne à une commande est retirée des touches par défaut des autres (l'instance gagne) ;
une touche que deux commandes réclament par défaut va à la première (celles de la page passent avant celles de la console). Un id
qu'aucune commande ne porte ici n'a pas d'effet : les commandes d'une page n'existent que sur sa page, et la console ne distingue pas
une faute de frappe d'une commande d'une autre page. Le noyau ne tient pas la liste des commandes : ce sont les gestes et les pages de
la console, qu'il ne nomme pas.

**D7. Les touches par défaut**, mnémoniques en français, sans chiffre ni crochet seuls (qui demandent Maj ou AltGr sur un clavier
AZERTY) :

| Commande | Id | Touches |
|---|---|---|
| Palette des commandes et des raccourcis | `palette` | `meta+k`, `?` |
| Chercher dans la page (son premier champ de recherche) | `search` | `/` |
| Remonter d'un niveau (le fil d'Ariane) | `up` | `u` |
| Barre latérale : replier, déplier (le tiroir, en étroit) | `sidebar` | `meta+b` |
| Panneau de la page : replier, déplier (l'ouvrir, en étroit) | `rail` | `meta+shift+b` |
| Sessions | `go.sessions` | `g s` |
| Le premier board | `go.boards.<id>` | `g b` |
| Observabilité | `go.observability` | `g o` |
| Instance | `go.instance` | `g i` |
| Compte | `go.account` | `g c` |
| Les onglets d'Observabilité, les boards de l'instance, les autres boards | `go.…` | — (la palette) |
| Session : la conversation, l'arbre | `session.chat`, `session.tree` | `c`, `a` |
| Session, dans l'arbre : le lien suivant, le précédent | `session.link.next`, `session.link.previous` | `j`, `k` |
| Sessions : la page suivante, la précédente | `sessions.page.next`, `sessions.page.previous` | `n`, `p` |

## Ce qui est écarté, ce qui suit

- Une préférence par personne (un cookie, comme le skin) : demandé au niveau de l'instance, versionné avec elle ; elle viendra avec son
  premier besoin.
- Changer les touches depuis la console : la session de l'instance édite son `debussy.toml`, et un redémarrage l'applique.
- Les sessions et les cartes dans la palette (chercher par la passerelle), et se déplacer de ligne en ligne dans une liste (`j`, `k`
  sur le tableau des sessions, sur les colonnes d'un board) : chacune quand une page le demande, par `useCommands`.
