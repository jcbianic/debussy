# ADR 0031 — Le clavier : un seul keymap, une palette, et l'instance qui choisit ses touches

**Statut** : proposé (2026-11-09), en attente du Directeur. Vient de ses demandes : « un système de raccourcis clavier complet,
centralisé et personnalisable au niveau de l'instance pour assurer toute la navigation dans l'application », puis « une page qui montre et
permet d'éditer ces raccourcis », et « démarrer un agent d'instance avec ce contexte pour l'éditer ».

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

- **aller à une page** : chaque page où l'on va a sa commande, dont l'id est son adresse pointée (`/observability/host` :
  `go.observability.host`, `/boards/flux` : `go.boards.flux`), **sauf si la destination nomme sa commande** (`command`) : une page qui
  a changé d'adresse garde l'id que les `[shortcuts]` de l'instance citent déjà (les Sessions, devenues un onglet d'Observabilité à
  `/observability/sessions`, gardent `go.sessions` ; l'Instance Master, dont l'adresse porte un fragment, est `go.instance.master`). Ce sont les entrées de la barre latérale (rangées en sections, Boards et Opération), celles de son pied, les onglets
  d'Observabilité (qui déclarent `command` et `keys` dans leur méta), et les pages à part (les raccourcis, le
  compte). Une brique donne la touche de son entrée avec elle (`NavItem.keys`) ;
- **les commandes d'une page** : la page les déclare dans sa méta, `definePageMeta({ commands: { page, list } })` (un id, un libellé,
  une icône, ses touches), comme un onglet d'Observabilité s'y déclare ; tant qu'elle est montée, elle leur donne leurs actes,
  `useCommands(() => ({ id: acte }))`. Une commande sans acte à cet instant (le lien suivant hors de l'arbre) n'est ni liée ni listée ;
- **les gestes de la console** : le shell (`CONSOLE_COMMANDS`, `app/utils/keys.ts`), que le layout relie à ce qu'ils font, ou ne liste
  pas quand ils n'ont rien à faire sur cette page (pas de panneau, rien au-dessus dans le fil d'Ariane).

Déclarées ainsi, toutes les commandes de toutes les pages se lisent du routeur à tout instant : c'est le **catalogue**, que la page
Raccourcis montre (D7) et qu'une session de l'instance reçoit (D8).

**D2. Un seul clavier, lié une fois.** Le layout réunit les commandes du moment (celles de la page d'abord), les résout avec le choix
de l'instance (D5, D6) en un **keymap**, et le donne à un seul `defineShortcuts` (Nuxt UI) : `useKeymap`, qui donne aux pages le keymap et
le catalogue (`useKeyboard`). Aucune brique ne lie de touche elle-même : ESLint le tient (`debussy/one-keymap`, et les présentateurs).
Échap n'est pas une commande : il reste ce qui ferme ce qui est ouvert (le tiroir, le panneau, la feuille, un dialogue), et l'instance
ne le choisit pas.

**D3. La grammaire d'un raccourci** : une touche et ses modificateurs, `ctrl`, `alt`, `shift`, `meta` joints par `+` (`meta+k`, `?`,
`ctrl+alt+b`), ou deux touches sans modificateur l'une après l'autre, séparées par une espace (`g s`). `meta` est ⌘ sur macOS et Ctrl
ailleurs (la règle de Nuxt UI). Une touche est un caractère (`?`, `/`, `é`) ou un nom (`escape`, `enter`, `tab`, `backspace`, `delete`,
les flèches, `home`, `end`, `pageup`, `pagedown`, `f1` à `f12`) ; les lettres n'ont pas de casse (`shift+a` pour une capitale). Avec
`alt`, la touche est lue à sa place sur le clavier, pas à son caractère : une lettre, un chiffre, une touche F, une flèche, ou
`escape`, `enter`, `tab`, `backspace`, `delete`. Une suite ne prend ni `-` ni `_`. Un accord avec `ctrl`, `alt` ou `meta` agit même
pendant la saisie dans un champ ; une touche seule ou une suite, jamais (on tape alors du texte).

*Amendement (carte 497).* Une touche qui est un caractère, ni lettre ni chiffre, déclarée sans modificateur (`{`, `]`, `?`) répond à son
caractère, que ⌥ (macOS) ou AltGr (Windows, Linux : `ctrl+alt` avec `AltGraph`) le produise ou non. Nuxt UI écarte toute touche faite avec ⌥
(`defineShortcuts`) : sur un clavier AZERTY `{` `}` `[` `]` ne répondaient donc pas. `useKeymap` lit ce seul cas, ⌥ posé (`symbolUnderAlt`),
et `defineShortcuts` reste seul pour tout le reste : rien ne se déclenche deux fois. Il se tait pendant la saisie dans un champ.

**D4. Où on les voit.** La palette (`⌘K`, `?`, ou le bouton de l'en-tête, qui montre son raccourci) liste les commandes du moment,
groupées (cette page, aller à, la console), cherchables par leur libellé, chacune avec son raccourci : c'est le moyen d'aller partout au
clavier, et l'aide du clavier. Une infobulle montre le raccourci lié, jamais un raccourci écrit en dur : celle du bouton qui replie la
barre latérale, et celle de chaque entrée de la barre, repliée ou non. La page Raccourcis (D7) les montre tous.

*Amendement (carte 99).* La palette liste aussi les cartes qui correspondent à la saisie, dans un dernier groupe « Cartes » sous les
commandes : numéro (`99`, `#99`), titre ou brief, sur tous les boards, les archivées en dernier et marquées, huit au plus (`GET
/cards/search`, `useCardSearch`). Elles ne sont pas refiltrées par la recherche de la palette ; Entrée ouvre la carte. Les commandes
restent en tête, et sans saisie la palette est celle d'avant.

**D5. L'instance choisit ses touches dans `debussy.toml`**, des tables `[shortcuts]` : par id de commande, une chaîne, une liste, ou
`false` pour aucune. Une table imbriquée vaut un id pointé :

    [shortcuts]
    palette = ["meta+k", "?"]
    "go.account" = false

    [shortcuts.go]
    instance = "g d"            # go.instance
    boards.flux = "g f"         # go.boards.flux

Ce n'est pas la définition : ni le noyau ni `Settings` ne la lisent. C'est le module de l'instance qui la tient (`debussy.instance`,
`shortcuts.py`, derrière `Keeper.shortcuts`, `set_shortcuts`, `start_shortcuts`). Il la lit **à chaque demande**, de sorte qu'un
changement s'applique tout de suite, sans redémarrage : la console la relit à chaque navigation (`GET /instance/shortcuts`). Il la
normalise (`Meta+K` → `meta+k`, les modificateurs dans l'ordre `ctrl`, `alt`, `shift`, `meta`) et refuse ce qui ne se lit pas : un id qui
n'en est pas un, une valeur d'un autre type, un raccourci hors de la grammaire, une même touche donnée à deux commandes
(`BAD_SHORTCUTS`). Une table qui ne se lit pas n'arrête pas Debussy : la console garde ses propres touches, et `debussy instance show`, la
page Instance et la page Raccourcis disent pourquoi.

**D6. La résolution est celle de la console** (`keymap`, pur) : le choix de l'instance remplace les touches d'une commande (il peut
n'en laisser aucune) ; une touche que l'instance donne à une commande est retirée des touches par défaut des autres (l'instance gagne) ;
une touche que deux commandes réclament par défaut va à la première (celles de la page passent avant celles de la console). Un id
qu'aucune commande ne porte n'a pas d'effet ; la session qui édite les raccourcis reçoit le catalogue et se fait dire ceux qu'elle ne
connaît pas. Le noyau ne tient pas la liste des commandes : ce sont les gestes et les pages de la console, qu'il ne nomme pas.

**D7. La page Raccourcis** (`/instance/shortcuts`, la couche de l'instance, liée depuis la page Instance et la palette) montre le
catalogue par section (aller à, la console, puis chaque page), chaque commande avec les touches qui agissent (celles de l'instance
marquées) et un champ pour le choix de l'instance : ses raccourcis séparés par des virgules, « aucun » pour aucun, vide pour ses touches
par défaut (que le champ montre tant qu'il est vide). « Enregistrer » (`⌘S`) écrit le choix : `PUT /instance/shortcuts` réécrit les tables
`[shortcuts]` à la fin du fichier et garde le reste tel quel ; il refuse d'écrire quand le fichier choisit ses raccourcis ailleurs que dans
ces tables (une clé pointée en tête, `SHORTCUTS_ELSEWHERE`), plutôt que d'y laisser deux vérités.

**D8. Demander à l'instance.** Le panneau de la page Raccourcis ouvre un sujet de l'instance (`POST /instance/shortcuts/sessions`),
comme ceux de la page Instance (un sous-agent de son master, ADR 0028, rôle `instance`, dans le dossier de l'instance), mais sur ce
sujet : sa consigne est celle de l'instance, puis la grammaire, le catalogue que la console lui passe (id, libellé, page, touches par
défaut, celles que l'instance choisit) et comment vérifier (`debussy instance show`) ; son premier message, ce qu'écrit le Directeur. Elle
édite `debussy.toml` et le committe ; la console relit les tables à la navigation suivante.

**D9. Les touches par défaut**, mnémoniques en français, sans chiffre ni crochet seuls (qui demandent Maj ou AltGr sur un clavier
AZERTY) :

*Amendement (carte 497).* Deux exceptions assumées à « ni crochet seul » : `[` `]` (les artefacts, #901) et `{` `}` (la carte voisine de la
colonne), des paires qui prolongent un geste, et que l'instance redéfinit dans `[shortcuts]`. Elles répondent sur AZERTY grâce à l'amendement de D3.

| Commande | Id | Touches |
|---|---|---|
| Palette des commandes et des raccourcis | `palette` | `meta+k`, `?` |
| Chercher dans la page (son premier champ de recherche) | `search` | `/` |
| Remonter d'un niveau (le fil d'Ariane) | `up` | `u` |
| Barre latérale : replier, déplier (le tiroir, en étroit) | `sidebar` | `meta+b` |
| Panneau de la page : replier, déplier (l'ouvrir, en étroit) | `rail` | `meta+shift+b` |
| Sessions (onglet d'Observabilité, `/observability/sessions`) | `go.sessions` | `g s` |
| Le premier board | `go.boards.<id>` | `g b` |
| Observabilité | `go.observability` | `g o` |
| Instance Master (le dernier de la section Opération : `/instance#instance-sessions`, jamais la page courante) | `go.instance.master` | `g m` |
| Instance | `go.instance` | `g i` |
| Compte | `go.account` | `g c` |
| Les autres onglets d'Observabilité, les autres boards, « Gérer les boards » (`/instance/boards`), les raccourcis | `go.…` | — (la palette) |
| Session : la conversation, l'arbre | `session.chat`, `session.tree` | `c`, `a` |
| Session, dans l'arbre : le lien suivant, le précédent | `session.link.next`, `session.link.previous` | `j`, `k` |
| Sessions : la page suivante, la précédente | `sessions.page.next`, `sessions.page.previous` | `n`, `p` |
| Raccourcis : enregistrer | `shortcuts.save` | `meta+s` |

*Amendement (carte 543).* Une page peut donner, par `useCommands`, l'acte d'une commande de la console (`CONSOLE_COMMANDS`) que sa méta ne
déclare pas : le layout le prend quand il n'en a pas un de son propre, et c'est lui qui lie la touche. Ainsi `j` / `k` (`thread.next` /
`thread.prev`) servent le panneau des conversations quand il est ouvert, sinon les fils de la marge de la page de l'artefact. Aucune commande
nouvelle, aucune touche nouvelle : la règle « une page déclare ses commandes dans sa méta » vaut pour celles qui lui sont propres.

## Ce qui est écarté, ce qui suit

- Une préférence par personne (un cookie, comme le skin) : demandé au niveau de l'instance, versionné avec elle ; elle viendra avec son
  premier besoin.
- Lire les tables dans la définition, appliquées au redémarrage (la première version de cet ADR) : une page qui édite des raccourcis qui
  n'agissent qu'après un redémarrage ne sert pas ; et une faute dans un raccourci ne doit pas empêcher Debussy de démarrer.
- Saisir un raccourci en le pressant dans son champ : le texte suffit aujourd'hui, et le domaine dit ce qui ne se lit pas.
- Les sessions dans la palette (chercher par la passerelle ; les cartes y sont depuis la carte 99), et se déplacer de ligne en ligne dans une liste (`j`, `k`
  sur le tableau des sessions, sur les colonnes d'un board) : chacune quand une page le demande, par sa méta et `useCommands`.
