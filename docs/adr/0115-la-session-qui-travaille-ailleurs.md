# ADR 0115 — La session qui travaille ailleurs : un harnais cloud, piloté par le siège

**Statut** : suspendu (2026-12-04), motif « hors abonnement ». Proposé le 2026-12-03 (Farrenc), carte 334, « sessions Claude Cloud
qui déposent leurs artefacts sur le siège local ». Seuls D5, réduit à l'atelier, et le motif du dernier échec (D8, dans `card show`) sont construits (voir « Suspendu »). Le reste du texte
est celui de la proposition : il n'est pas en vigueur.

## Le contexte

Toute session tourne sur une machine de l'instance : celle du siège, ou l'atelier d'un Directeur (ADR 0106). Le Mac du siège porte donc
la charge, et le nombre de sessions en parallèle est celui qu'il tient. Le Directeur veut faire tourner une session chez Anthropic
(Claude Managed Agents) sans rien perdre de ce qu'il voit d'une session locale : la trace, les étapes, le coût, la transcription, les
réveils, et les artefacts déposés sur la carte par le même chemin.

Deux choses du code d'aujourd'hui s'y opposent. Un harnais est un CLI lancé sur une machine (ADR 0090, D1) : la plateforme n'en a pas.
Et la porte de `POST /cli` refuse les verbes de la machine à un run d'atelier en lisant `session.runner`
(`core/gateway/debussy_gateway/cli.py`) : une session qui tournerait ailleurs avec le runner du siège (`''`) passerait.

**Rien ne part par défaut, et rien ne part sans borne.** Une session cloud demande un agent qui la déclare, un board qui laisse partir
un dépôt, une clé, un budget de session ; il en manque une, le lancement est refusé avec son motif.

## Les décisions

**D1. Un troisième harnais, `managed`** (Claude Managed Agents), dans la brique Session comme les deux autres : son adaptateur
`session/managed.py`, son lecteur de flux, pur, `session/managed_stream.py`, et sa pompe `session/_pump.py` (D3). Il est donné à `wire`
comme Vibe ; `Harnesses`, `Sessions` et la console ne changent pas. Un harnais devient le CLI **ou la plateforme** d'agent sur lequel une
session tourne.

**D2. Un harnais est `cloud` quand ses sessions tournent sur la plateforme de son fournisseur**, hors de toute machine de l'instance.
Son adaptateur le dit dans `Traits.cloud` (ADR 0090, amendement du 2026-11-30 : un harnais se dit par ses traits, jamais par son nom).
Trois règles lisent ce trait, et lui seul : le plafond cloud (D8), l'exigence d'un dépôt partant (D9), la naissance au siège (D10).
`managed` est `cloud` ; `claude` et `vibe` ne le sont pas.

**D3. La pompe est un CLI pour le superviseur.** Le superviseur (`_supervise.py`, `local.Supervised`, inchangés) lance
`python -I _pump.py <configuration>` comme il lance `claude -p` : le texte du run arrive sur l'entrée standard, chaque événement de la
plateforme sort sur la sortie standard (le `.jsonl` du run, d'où se lisent la trace et la transcription), le code de sortie est écrit à
la fin. La pompe crée la session de la plateforme, ou reprend celle de l'id natif ; elle ouvre le flux d'événements avant de relire
l'historique, écarte ce qu'elle a déjà écrit (par l'`id` de l'événement), envoie le message, et sort quand la session est au repos sans
rien attendre d'elle, ou terminée. Un arrêt reste un SIGTERM : la pompe le traduit en interruption de la session de la plateforme,
attend son repos et sort en 143. Ses codes : 0 fini, 143 arrêté, 3 budget de session atteint, 4 échec de la plateforme, 1 pompe
empêchée (clé refusée, API injoignable au départ), le motif sur l'erreur standard et dans sa dernière ligne.
Elle n'utilise que la bibliothèque standard (pas de SDK) et n'importe rien de Debussy, comme `_supervise.py`. Avec le lecteur, c'est le
seul fichier qui parle à l'API ; ses tests la jouent contre un faux serveur (`DEBUSSY_ANTHROPIC_API`). Si le flux se révèle fragile, ce
choix se révise.

**D4. L'outil `debussy` : la session de la plateforme joint le siège par sa pompe, jamais directement.** Elle reçoit un seul outil de
Debussy, un outil personnalisé de la plateforme, dont l'entrée est `argv` et, au besoin, `files` (chemin relatif : texte) et `stdin`,
rien d'autre. La pompe valide cette entrée, écrite par un modèle distant : une clé de plus (`env`, `cwd` ou une autre) n'est pas
exécutée, et le résultat est une erreur avec son motif. Puis elle l'exécute comme le lanceur : `POST /cli` avec le jeton du run en
`Bearer` et les fichiers en `files`, que la porte écrit dans un dossier jetable et borne (`unfolded`, `check_files`, aucun chemin qui
remonte) ; une seule règle, celle de la porte. La sortie et le code reviennent à la session de la plateforme. Le jeton et l'URL du siège
ne quittent jamais le Mac : aucun port n'est ouvert, aucun tunnel, et le seul trafic part du siège vers la plateforme.
**Au plus une fois.** Un appel de l'outil s'exécute une fois au plus, quoi qu'il arrive au flux. La pompe écrit `start <id>` avant
d'appeler `/cli` et `done <id>` après avoir rendu le résultat (`<dossier du harnais>/sessions/<id natif>.tools`). Un appel `done` n'est
jamais rejoué. Un appel `start` sans `done` (la pompe est morte pendant l'appel) ne l'est pas non plus : la pompe suivante répond une
erreur, « résultat perdu à la reprise ; l'appel a peut-être abouti, relis la carte avant de le refaire ». À la reprise, la pompe règle
les appels en attente avant d'envoyer le message.

**D5. Le refus des verbes de la machine se lit sur le jeton** (amende 0106 D12). Un run est **ailleurs** quand son travail n'est pas sur
la machine du siège : à un atelier, ou sur un harnais `cloud`. Le jeton le dit à la porte : `Bearer.away`, que `Sessions.bearer` calcule
(un runner non vide, ou un harnais `cloud`) et qui est sa seule source. La porte refuse `run`, `test` et `card artifact --run` à un run
ailleurs (exit 3), avec un motif pour l'atelier et le cloud : « cette commande lance du travail sur la machine du siège ; un run qui
travaille ailleurs ne la demande pas ». La lecture de `sessions.get` à chaque commande disparaît. Les tests d'une session cloud tournent
dans son conteneur.

**D6. Le Kit devient un agent de la plateforme, un par contenu** (amende 0090 D3, D4, D6, D7). Les instructions, le contexte, le
modèle et l'effort (l'alias de Debussy traduit en id d'Anthropic) et les outils entiers du Kit font un agent de la plateforme. Il est créé,
ou mis à jour, quand un Kit au contenu nouveau se présente, jamais à chaque run ; ses ids sont gardés dans le dossier du harnais, sous
le sha256 du Kit traduit. Le flux rend les outils de la plateforme dans le vocabulaire de Claude Code (0090 D4). Ne tiennent pas : les
refus par motif, les connecteurs et la relève au seuil de contexte (`unheld = ("pattern", "connector", "relief")`), ni les hooks et les
skills de l'instance ; l'écart se mesure sur la vraie session (T8), comme pour Vibe (0090 D10). L'id natif est celui de la session de la
plateforme (`own_id`), que la pompe écrit dans sa première ligne (0090 D6). Le coût est le `list_cost` de la plateforme, cumulé sur la
session (`per_run=False`, 0090 D7).

**D7. Un dossier, une clé, un compte** (amende 0090 D8, D9). Le dossier du harnais est `.managed-instance/` (`DEBUSSY_MANAGED_DIR`),
ignoré par git : la clé d'Anthropic et le jeton GitHub dans son `.env` (0600), les ids des agents de la plateforme, et par session son
`<id natif>.jsonl` (tous ses runs) et son `.tools` (D4). Le compte gagne un troisième adaptateur, `account/managed.py` : une clé collée,
montrée par ses quatre derniers caractères, vérifiée par la plus petite lecture gratuite de l'API, jamais dans le ledger. Il ne lit aucun
quota : le coût cloud n'entre pas dans l'onglet Quota. La clé n'est dans l'environnement de personne : la pompe la lit dans le dossier et
ne l'envoie qu'en en-tête, et la clé d'Anthropic du shell est retirée de l'environnement de la pompe et des commandes du compte (une
instance ne tourne que sous son compte, 0090 D8).

**D8. Le budget de session et le plafond cloud** (complète 0049).
- Le **budget de session** est ce qu'une session cloud peut coûter en tout, en dollars, appliqué par la plateforme, qui l'arrête là.
  L'instance le règle (`DEBUSSY_MANAGED_BUDGET`), et l'adaptateur seul le lit. Il n'a pas de défaut : sans lui, rien ne part (`ready` le
  dit). Une session arrêtée par son budget fait échouer son run avec le motif (« budget de session atteint : X $ sur Y $ »), que la carte
  montre ; la session de la plateforme reste en pause, et le motif le dit aussi. Ce n'est pas le budget de 0049 D5, qui retient des
  messages ; celui-là compte aussi le coût cloud, qui arrive par `Summary.cost` comme un autre, sur les runs du siège (D10).
- Le **plafond cloud** est le nombre de runs `cloud` en cours à la fois (`DEBUSSY_CLOUD_CAP`, 1 par défaut, borné de 1 à 99 comme
  `DEBUSSY_CAP` : hors des bornes, `wire` refuse de démarrer et nomme la variable). Un run `cloud` compte contre lui, et non contre le
  plafond du siège : c'est le Mac qu'on décharge. Au-delà, le message attend (barrière souple) ; il n'est pas refusé.
- La variable du budget porte le nom du harnais parce que son adaptateur seul la lit ; celle du plafond porte le nom du trait parce que
  Session la lit. Les deux sont des variables de l'instance dans cette tranche, sans écran ni ligne du ledger ; elles passeront au ledger
  avec leur écran (0049 D1, D2). Aucun chiffre n'est fixé avant la mesure de T8.

**D9. Rien ne part sans dépôt partant.** Un dépôt d'un board est **partant** quand son fichier le dit : `outgoing = true` dans son
`[[repositories]]`, faux par défaut. Il peut alors partir chez le fournisseur d'un harnais `cloud`, avec les sessions des cartes du
board. Le Kit porte les dépôts partants du propriétaire de la session (`Kit.outgoing`, des `owner/name`) : la brique Agent les obtient par
un rappel que `build.py` branche sur Card (comme `paused`), et Card les lit de son board par son port. L'adaptateur les monte dans la
session de la plateforme avec le jeton GitHub du dossier, qui ne va ni dans le conteneur ni dans le flux. Sans dépôt partant, le
lancement d'une session cloud est refusé avec son motif (« le board n'autorise aucun dépôt à partir »). Un harnais local ignore
`Kit.outgoing`, et l'agent de la plateforme ne le compte pas dans son contenu (D6). Un template de board qui le porte est refusé : rien ne
part chez qui le tire. Un board sans `[[repositories]]` (le Product seul) déclare le sien dans une table pour le marquer.

**D10. Une session cloud naît au siège**, dans cette tranche. Sa pompe tourne au siège, sous la clé de l'instance. Demandée pour un
atelier (la carte d'un Directeur qui a le sien), elle est refusée avec son motif par `Harnesses.ready`, qui lit le trait ; elle ne
retombe pas sur le siège (0106 D5 : aucune dépense ne passe sur le compte du siège pour un Directeur qui a son atelier). La plateforme
n'est pas un atelier : le registre (`debussy.runners`) ne la connaît pas.

**D11. Ce que le Directeur a tranché** (cadrage de la carte 334, 2026-12-03).
- **Le coût.** Le Directeur dit que c'est basé sur l'abonnement. Le contrôle de facturation qui devait précéder le code (T0 du plan)
  devient une vérification de T8, avant la fin de la tranche : le coût réel d'une vraie session, lu côté facturation, est confronté au
  `list_cost` et à l'abonnement. Si la dépense en sort, la tranche s'arrête là et le Directeur décide. D'ici là, le budget de session
  obligatoire et le plafond cloud à 1 bornent l'erreur.
- **L'activation par agent seulement** : un agent `harness = "managed"` (0090 D5). Le choix par carte, qui toucherait Card, est repoussé.
- **Le jeton GitHub en lecture seule**, à grain fin, sur le seul dépôt partant. Une session cloud ne pousse rien : elle dépose ses
  artefacts par l'outil `debussy`.
- **Le budget de session et le plafond cloud en variables de l'instance** (D8).
- **Les dépôts partants dans le fichier du board** (D9), aucun par défaut.

**D12. La plateforme est épinglée par sa mesure** (comme Vibe, 0090 D10). L'API est en bêta : l'adaptateur nomme la version mesurée,
ses flux enregistrés sont les fixtures du lecteur, et le lecteur ignore un type d'événement qu'il ne connaît pas. Jusqu'à T8, les
fixtures sont dérivées de la documentation, non observées, et le disent ; changer de version refait la mesure.

## Les limites

- **Ce qui part chez Anthropic** : les dépôts partants, les instructions de l'agent, et ce que la session lit par l'outil `debussy` (le
  texte des cartes) ; l'historique y reste jusqu'à sa suppression. Le double verrou (un agent `managed`, un dépôt partant) borne le code,
  pas le texte des cartes que l'agent lit.
- **Déclaré, non prouvé** (ADR 0018) : la session cloud a un shell dans son conteneur ; l'outil `debussy` passe par la même porte et les
  mêmes droits qu'une session locale (`NOT_YOURS`, ADR 0047), ni plus ni moins.
- **Le Mac dort, ou le siège redémarre** : la session de la plateforme attend au prochain appel de l'outil, sans échouer ni avancer. Le
  run local est perdu ; le `tell` suivant lance une pompe qui reprend l'id natif et règle ce qui attend.
- **Les fichiers passent par les jetons du modèle** : acceptable pour des artefacts texte bornés par la porte.
- **La parité est partielle** (D6) : une session cloud est moins encadrée qu'une session locale.

## Repoussé

Le choix par carte ; pousser une branche et ouvrir une pull request depuis le cloud (un jeton en écriture, le serveur MCP de GitHub) ;
le budget et le plafond au ledger, avec leur écran ; une session cloud pour un atelier ; plusieurs dépôts partants sur un board (le fichier
les admet, la tranche n'en prouve qu'un) ; les fichiers rendus par la plateforme ; le coût cloud dans l'onglet Quota ; un vocabulaire des
outils propre à Debussy (0090 D4 : la plateforme nomme ses outils presque comme Claude Code, la dette ne coûte rien de plus).

## Les options écartées

- **Claude Code sur le web, l'atelier sur une VM, le relais en boîte aux lettres** : écartés au cadrage. L'atelier sur VM reste le plan B
  si « cloud » veut seulement dire « pas sur mon Mac ».
- **La session de la plateforme appelle la porte elle-même** : il faudrait exposer le siège et mettre le jeton du run dans le conteneur.
- **La plateforme comme atelier** (un `Remote` vers elle) : un atelier est une machine qui fait tourner Debussy et prend ses ordres ; la
  plateforme ne fait ni l'un ni l'autre.
- **La pompe lance le lanceur dans un dossier où elle a écrit les fichiers du modèle** : elle écrirait sur le disque du siège des
  chemins choisis par un modèle distant. Les envoyer en `files` laisse la porte seule les borner.
- **Le SDK d'Anthropic dans la pompe** : une dépendance pour cinq appels, dans un fichier qui n'importe rien.
- **Un agent de la plateforme créé à chaque run** : il en naîtrait un par run.
- **Un seul mot, `away`, pour le run et le harnais** (le plan de la carte) : un run d'atelier est ailleurs, mais il ne part pas chez un
  tiers et ne compte pas contre le plafond cloud. Deux questions, deux mots : `away` pour le run à la porte, `cloud` pour le harnais.
- **Une table `[cloud] repositories`** (le plan de la carte) : une table pour une clé, et des ids à valider contre les dépôts ; le drapeau
  `outgoing` dit la chose sur le dépôt même.

## Les gardes

Écrites avec leurs tickets, chacune avec la preuve d'un critère de la carte : D5, les refus à la porte (`334:C3`, T2) ; D4, l'au plus
une fois (`334:C2`) et les entrées refusées (`334:C4`, T5b) ; D7, le grep de la clé (`334:C8`, T3 et T8) ; D8, le budget atteint
(`334:C7`, T6) ; D9, le lancement refusé sans dépôt partant (T7). `HARNESS_NAMED` gagne `session/managed.py` et `account/managed.py` ;
les règles de D2 lisent le trait, jamais le nom.

## Les mots

Le glossaire gagne *Away* / ailleurs (un run), *cloud* (un harnais, à l'entrée *Harness*), *Pump* / pompe, *Debussy tool* / outil
debussy, *outgoing* / dépôt partant (à l'entrée *Repository*) et *Session budget* / budget de session. On évite *remote*
(`session/remote.py` est la branche atelier de `Harnesses`), *hosted* (la brique Host), *relay* (le relais de la console), *bridge*,
*proxy*, et *empreinte* pour le contenu d'un Kit (*Fingerprint* est celle du certificat de la porte des ateliers). L'agent et la session
de la plateforme se disent toujours « de la plateforme » : ce ne sont ni un agent ni une session de Debussy.

## Suspendu (2026-12-04, carte 334 recadrée)

- **Le motif : hors abonnement.** Managed Agents se facture à l'usage, sur une clé d'API ; le Directeur veut que rien ne sorte de son
  abonnement. D1 à D4 et D6 à D12 ne sont pas construits. Leur code (la pompe, `managed.py`, `managed_stream.py`, `account/managed.py`,
  le trait `cloud`, le plafond cloud, `outgoing`) reste sur la branche `card-334`, en archive ; la PR 1192 est fermée sans fusion.
- **D5 est construit sans le trait `cloud`** (branche `card-334-away`) : `Bearer.away` ne vient que du runner, et le refus des verbes
  de la machine le lit (amendement de 0106 D12, qui porte la règle). Le motif du dernier run en échec (D8) est construit dans
  `card show` seul, sans budget de session.
- **Les amendements annoncés de 0049, 0075 et 0090 ne s'appliquent pas.** Celui de 0106 D12 se réduit au refus lu sur le jeton.
- **Les gardes et les mots** : seules `334:C1` (le refus) et `334:C2` (`card show`) existent ; le glossaire ne gagne que *Away*.
- **Ce qui le ferait revenir** : une session hors du Mac qui reste dans l'abonnement et garde le flux (la note de mesure de la carte
  334 dit si Claude Code sur le web le permet), ou un Directeur qui accepte une clé d'API. L'atelier sur VM, nommé ici en plan B,
  reste ouvert (ADR 0106).
