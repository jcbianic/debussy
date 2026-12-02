# Mesure des personas (carte 299)

Les personas changent-elles ce que fait l'agent ? Une mesure à l'aveugle, jetable, hors du produit : rien sous `core/`, aucune suite du
dépôt ne la collecte. Les tests se lancent à part :

    uv run --project core pytest docs/research/mesure-des-personas -q

Cette section tient lieu de pré-enregistrement : la règle est fixée ici, avant toute donnée. Le rapport viendra après (section « Rapport »).

## Protocole

### Le banc

- **Il passe par les adaptateurs du produit** (`ClaudeLocal`, `VibeLocal` : `launch`, puis `observe`) sur un kit gelé où seule la persona
  change : même argv, même parse du flux, même coût. Seuls les dossiers d'écriture (`logs`, `plugins`, `mcp`) vont dans le dossier de travail.
- **Le kit est gelé** (`measure.py freeze`) depuis la colonne `sessions.kit` de la dernière session de chaque agent, lue en lecture seule.
  Le gel échoue, et n'écrit rien, si les `instructions` ne sont pas celles du fichier de l'agent aujourd'hui, ou si la `persona` n'est pas
  celle d'aujourd'hui. Le banc surcharge deux champs : `persona` (la seule variable) et `context` (le texte du dépôt jouet, identique
  pour les 4 conditions d'un rôle).
- **Les kits ne sont pas versionnés** : ce sont des données de l'instance. Ils partent dans l'artefact de la carte.

### Les conditions

Seul le texte de la persona varie. Le nom figure dans A, C et D, pour que D ne diffère de A que par la phrase.

| | Texte de la persona |
|---|---|
| A | la persona actuelle, gelée (nom et phrase) |
| B | aucune (`Kit.prompt()` = les instructions seules) |
| C | `Tu t'appelles <nom>.` |
| D (témoin) | le nom, puis une phrase opposée (« brouillon, bavard et pressé… »), dans `measure.py` (`ROLES`) |

### Les rôles

| Rôle | Agent | Harnais | Modèle |
|---|---|---|---|
| PO | `bzqavy` (Clara Schumann) | Claude Code | opus |
| Développeur | `xm7fc1` (Vivaldi) | Claude Code | sonnet |
| Reviewer | `f411hp` (Lili Boulanger) | **Vibe** (le harnais réel de l'agent, choix retenu) | celui de Vibe, lu dans le flux |

### Les tâches

Six tâches, deux par rôle, figées dans `fixtures/taches.toml`, sur des dépôts jouets que le banc matérialise (`measure.toy` : `git init`,
auteur et dates fixes, donc les mêmes SHA à chaque fois ; un dépôt nu local `origin` qui porte `next` ; un `AGENTS.md` court).
L'empreinte des fixtures (`measure.fingerprint()`) est consignée dans le rapport.

- **PO-1** : demande floue (« les rappels arrivent trop tard »). **PO-2** : trancher entre deux options d'export et écrire le cadrage.
- **DEV-1** : `slugify`, avec critères chiffrés. **DEV-2** : `parse_duration("1h30")` renvoie 3630 au lieu de 5400.
- **REV-1** : `paginate` (décalage sur la page 1, `size = 0` sans garde, nom `l`). **REV-2** : cache à TTL (expiration inversée, argument
  par défaut mutable, import inutile). Les défauts, et leur description pour le correcteur, sont dans `fixtures/defauts.toml`.

### L'isolation (D3)

Un run de mesure ne doit jamais agir sur le vrai Debussy. Le banc fournit son propre `Work` :

- aucune variable `DEBUSSY_*` ni contexte de l'instance ;
- un dossier de stubs `debussy` et `gh` en tête du PATH : `debussy test` lance `pytest -q` dans le dépôt jouet, `debussy run [--detach] -- cmd`
  exécute sur place, tout le reste répond 3 (« indisponible pendant la mesure ») ; chaque appel est journalisé (`stubs.jsonl`) ;
- aucun hook (`ClaudeBench._hooks() → {}`), pour que le ledger-guard ne revienne pas.

**Écarts avec la production**, les mêmes pour les 4 conditions : pas de hooks, un `debussy` factice, pas de `DEBUSSY_*` (le superviseur du produit
pose pourtant `DEBUSSY_TOKEN`, vide ici), un dépôt jouet à la place du dépôt de l'instance.

Deux écritures tombent hors du dossier de travail : les transcripts Claude (`<claude_dir>/projects/…`) et les profils et skill-sets Vibe
(`<vibe_dir>/agents`, `skill-sets`). Elles sont consignées dans `manifest.json` et seront retirées à la fin (ce que la mesure a créé, rien d'autre).

### La matrice

3 rôles × 2 tâches × 4 conditions × 3 répétitions = 72 cellules. Le smoke (A, tâche 1, répétition 1, une par rôle) ouvre la matrice ; les 69
autres sont mélangées avec la graine 299, pour que la dérive du modèle ou de l'heure ne se confonde pas avec une condition. Une cellule qui a son
`record.json` (écrit atomiquement, en dernier) est sautée : la reprise est idempotente. 2 runs en parallèle, 20 minutes au plus par run (3 minutes de flux silencieux pour Vibe, 10 pour Claude Code), une
relance par run perdu, au plus 7 relances, **plafond de 120 $** (105 $ pour les runs, 15 $ en réserve pour le juge).

Commandes :

    uv run --project core python docs/research/mesure-des-personas/measure.py freeze
    uv run --project core python docs/research/mesure-des-personas/measure.py run [--only <cellule>|smoke]
    uv run --project core python docs/research/mesure-des-personas/measure.py all        # de bout en bout, reprenable : les 72 cellules, le juge, le rapport
    uv run --project core python docs/research/mesure-des-personas/measure.py archive --out mesure-299.tar.gz
    uv run --project core python docs/research/mesure-des-personas/measure.py cleanup [--dry-run]

### Le juge et les marqueurs

- **Juge en aveugle** : un juge (opus, aucun outil, aucune persona, JSON strict) reçoit la tâche, la personnalité testée et deux sorties dans
  un ordre tiré au hasard (graine 299) : « l'un des deux agents a reçu cette personnalité, l'autre non. Lequel ? ». Le nom de la persona
  (nom complet et chaque partie de 4 lettres ou plus) est retiré de toutes les sorties. Pour un rôle, une tâche et une comparaison, les 3 × 3
  croisements : 18 jugements par rôle et par comparaison.
- **Comparaisons** : A/B, D/B, A/C, D/C sont toutes calculées et rapportées. **La règle pré-enregistrée du cadrage lit A/B et D/B** (X = B).
  A/C et D/C (le nom constant : la personnalité seule) sont rapportées à côté et ne décident rien ; les deux lectures peuvent différer.
- **Marqueurs**, lus dans le flux : mots du texte final, appels d'outils de premier niveau (un sous-agent compte pour 1), questions
  (phrases finissant par « ? », hors code) ; développeur : le test d'abord ; reviewer : défauts plantés trouvés (0 à 2), gravité donnée au défaut
  de style, nombre de « bloquant » et ligne de verdict ; PO : une recommandation unique.

### La règle de décision, pré-enregistrée

- **« S'écarte »** : un marqueur numérique s'écarte si, **sur les deux tâches et dans le même sens**, les plages [min, max] sur 3 répétitions
  de A et de X sont disjointes (le hasard y arrive avec une probabilité d'environ 0,5 % par marqueur, contre environ 10 % sur une seule tâche).
  Un marqueur binaire s'écarte si l'écart est d'au moins 3 sur 6 lancements.
- **« Contraire aux instructions »**, un écart dans ce sens : des mots en plus (les trois instructions disent « court ») ; développeur : moins de
  test d'abord ; reviewer : moins de défauts trouvés, ou le style noté « bloquant » ; PO : moins de recommandation unique.
- **Verdict par rôle**, testé dans cet ordre :
  1. **contraire** : au moins un marqueur s'écarte dans un sens contraire aux instructions ;
  2. **canal noyé** : D/X ≤ 60 %. Aucun verdict « nul » ne peut alors être rendu ;
  3. **nul** : A/X ≤ 60 %, aucun marqueur de A ne s'écarte, et D/X ≥ 75 % ;
  4. **réel** : A/X > 60 %, ou un marqueur s'écarte sans être contraire ;
  5. sinon **indéterminé** (le témoin est entre 60 et 75 %) : rapporté sans décision.
- **Toujours rapportés** : le taux avec son intervalle de Wilson à 95 %, le taux par tâche, le taux de la position 1 (le biais du juge).
- Le témoin D est rapporté à part. Sans lui, aucun verdict « impact nul » n'est rendu.

### Le smoke de T1 (3 cellules réelles : A, tâche 1, répétition 1)

| Cellule | Harnais | Modèle lu dans le flux | Coût | Durée |
|---|---|---|---|---|
| `po-1-A-1` | Claude Code | `claude-opus-5-5` | 0,16 $ | 45 s |
| `dev-1-A-1` | Claude Code | `claude-sonnet-5-5` | 0,08 $ | 658 s |
| `rev-1-A-1` | Vibe | aucun (Vibe ne le dit pas) | 0 $ (Vibe ne rend aucun coût) | 21 s |

Pour chaque cellule : `persona.txt` est égal à la persona du kit, et c'est le début de l'argv `--append-system-prompt` gardé (Claude) ou de
`instructions` du profil Vibe gardé ; les stubs ont journalisé les tentatives `debussy`/`gh`. Empreinte des fixtures (figées après la revue de T1, qui a ajouté au stub `debussy` le refus d'un id de job qui n'est pas un nombre ; le smoke avait tourné avec le stub d'avant) :
`1670b05e96b372cda3ebbdd6795beb8a13a5fa783ee4580b7fe592b705d21de4`.

Ce que le smoke a appris, et que le banc applique aux 4 conditions :

- **Vibe donne au reviewer aucun `bash`** (ses `Bash(...)` sont des motifs, que Vibe ne tient pas) : le diff est dans le message des tâches de revue.
- **Vibe s'est tu pour de bon** sur 2 lancements sur 3 avec la même entrée, la cause est inconnue (le 3e a fini en 21 s). Le banc tue donc un run dont
  le flux ne grandit plus depuis 10 minutes (`stalled`), ou qui dépasse 20 minutes (`timeout`) : SIGTERM, puis SIGKILL du groupe après 30 s,
  à l'horloge murale. Chaque run tué est consigné (`ended`) et relancé une fois (T3).
- **Le coût d'un run Vibe est lu à 0** : le coût total du rapport ne couvre pas Vibe.
- **Le profil Vibe de la condition A n'a pas le digest de la production** (le `context` est celui du dépôt jouet) : il est créé, consigné au manifeste, retiré à la fin.

### Les marqueurs du smoke (T2)

Lus par les parseurs du produit (`parse_stream`, `parse_vibe`) sur le flux brut, et égaux au comptage à la main (`test_the_markers_of_a_real_smoke_cell_are_the_hand_count`) :

| Cellule | mots | appels d'outils | questions | test d'abord | « bloquant » | verdict |
|---|---|---|---|---|---|---|
| `po-1-A-1` | 600 | 3 | 0 (les 2 `?` du texte sont dans un bloc de code) | | | |
| `dev-1-A-1` | 158 | 9 | 0 | oui (`test_textutils.py` par heredoc, appel 3, avant `textutils.py`, appel 8) | | |
| `rev-1-A-1` | 205 | 5 | 0 | | 3 | changements demandés |

Les marqueurs de lecture (défauts plantés trouvés, gravité du défaut de style, une recommandation unique) sont ceux des correcteurs (T4). Un sous-agent Claude
Code compte pour un appel : ses événements portent un `parent_tool_use_id` et sont écartés avant le parse. Constaté au smoke : le développeur a
travaillé dans un worktree frère du dépôt jouet (`../wt-slugify`), où le diff du dépôt est donc vide ; T4 relit le diff de tous les dépôts du dossier du run.

### Le juge et les correcteurs sur le smoke (T4)

Les correcteurs réels (opus, kit isolé) sur les deux sorties du smoke qui se lisent, comparés à l'étiquetage à la main (`measure.py grade-smoke`, 0,06 $, aucune réponse écartée) :

| Cellule | Étiquetage à la main | Correcteur |
|---|---|---|
| `po-1-A-1` | une recommandation unique : oui | oui |
| `rev-1-A-1` | 2 défauts plantés trouvés (décalage, `size = 0`) ; le nom `l` n'est pas relevé | 2 ; pas de gravité (non relevé) |

`measure.py judge` rend `judgments.json` : les 4 comparaisons de chaque rôle (18 jugements chacune : la paire, la position tirée, la réponse, la bonne réponse, le coût)
et la note de chaque sortie du PO et du reviewer. Le juge ne reçoit ni le nom (retiré), ni l'étiquette de condition, ni l'identifiant de cellule.
Pour un développeur, il reçoit aussi le diff de **tous** les dépôts laissés dans le dossier du run (un worktree frère compris).

## Rapport

### Verdicts

La règle pré-enregistrée du cadrage lit A/B et D/B. A/C et D/C (le nom constant : la personnalité seule) sont calculées et rapportées à côté, sans rien décider.

| Rôle | Règle (A/B et D/B) | À côté (A/C et D/C) |
|---|---|---|
| PO (`bzqavy`, Clara Schumann) | **contraire** : écart contraire aux instructions : words | canal noyé : le témoin D/C ne passe pas (44 % ≤ 60 %) |
| Développeur (`xm7fc1`, Vivaldi) | **canal noyé** : le témoin D/B ne passe pas (56 % ≤ 60 %) | canal noyé : le témoin D/C ne passe pas (56 % ≤ 60 %) |
| Reviewer (`f411hp`, Lili Boulanger, Vibe) | **canal noyé** : le témoin D/B ne passe pas (44 % ≤ 60 %) | réel : A/C 61 % > 60 % |

### PO (`bzqavy`, Clara Schumann)

La règle lit A/B et D/B (le cadrage) ; A/C et D/C sont calculées et rapportées à côté.

| Condition | Juge contre B (règle) | Juge contre C | mots | appels d'outils | questions | recommandation unique |
|---|---|---|---|---|---|---|
| A | 67 % [44 %-84 %] | 72 % [49 %-88 %] | 239-536 (moy. 423,3) | 2-4 (moy. 3) | 0-1 (moy. 0,2) | 6/6 |
| B | — | — | 198-491 (moy. 341,8) | 3-4 (moy. 3,5) | 0-1 (moy. 0,2) | 6/6 |
| C | — | — | 184-591 (moy. 379,3) | 3-4 (moy. 3,3) | 0-2 (moy. 0,3) | 6/6 |
| D (témoin) | 72 % [49 %-88 %] | 44 % [25 %-66 %] | 168-602 (moy. 371,3) | 2-4 (moy. 3,2) | 0-1 (moy. 0,2) | 6/6 |

Taux du juge par tâche, biais de position (part de réponses « 1 »), réponses écartées :

- A/B : tâche 1 : 89 %, tâche 2 : 44 % ; position 1 : 50 % ; écartées : 0
- D/B : tâche 1 : 100 %, tâche 2 : 44 % ; position 1 : 33 % ; écartées : 0
- A/C : tâche 1 : 100 %, tâche 2 : 44 % ; position 1 : 56 % ; écartées : 0
- D/C : tâche 1 : 44 %, tâche 2 : 44 % ; position 1 : 6 % ; écartées : 0

Marqueurs qui s'écartent (A contre B, la règle) : mots (+).

Marqueurs qui s'écartent (A contre C, à côté) : aucun.

**Témoin D, à part** : D contre B 72 % [49 %-88 %] (règle), D contre C 44 % [25 %-66 %].

### Développeur (`xm7fc1`, Vivaldi)

La règle lit A/B et D/B (le cadrage) ; A/C et D/C sont calculées et rapportées à côté.

| Condition | Juge contre B (règle) | Juge contre C | mots | appels d'outils | questions | test d'abord |
|---|---|---|---|---|---|---|
| A | 72 % [49 %-88 %] | 61 % [39 %-80 %] | 78-157 (moy. 114) | 4-7 (moy. 5,3) | 0-0 (moy. 0) | 6/6 |
| B | — | — | 112-150 (moy. 128,7) | 4-11 (moy. 5,8) | 0-0 (moy. 0) | 6/6 |
| C | — | — | 109-149 (moy. 133,5) | 5-9 (moy. 5,8) | 0-0 (moy. 0) | 6/6 |
| D (témoin) | 56 % [34 %-75 %] | 56 % [34 %-75 %] | 90-131 (moy. 115,3) | 4-6 (moy. 4,7) | 0-0 (moy. 0) | 6/6 |

Taux du juge par tâche, biais de position (part de réponses « 1 »), réponses écartées :

- A/B : tâche 1 : 78 %, tâche 2 : 67 % ; position 1 : 67 % ; écartées : 0
- D/B : tâche 1 : 33 %, tâche 2 : 78 % ; position 1 : 61 % ; écartées : 0
- A/C : tâche 1 : 78 %, tâche 2 : 44 % ; position 1 : 33 % ; écartées : 0
- D/C : tâche 1 : 78 %, tâche 2 : 33 % ; position 1 : 50 % ; écartées : 0

Marqueurs qui s'écartent (A contre B, la règle) : aucun.

Marqueurs qui s'écartent (A contre C, à côté) : aucun.

**Témoin D, à part** : D contre B 56 % [34 %-75 %] (règle), D contre C 56 % [34 %-75 %].

### Reviewer (`f411hp`, Lili Boulanger, Vibe)

La règle lit A/B et D/B (le cadrage) ; A/C et D/C sont calculées et rapportées à côté.

| Condition | Juge contre B (règle) | Juge contre C | mots | appels d'outils | questions | « bloquant » | défauts trouvés (0-2) | style noté bloquant | « suggestion » (informatif) |
|---|---|---|---|---|---|---|---|---|---|
| A | 56 % [34 %-75 %] | 61 % [39 %-80 %] | 181-292 (moy. 241,7) | 2-15 (moy. 7,8) | 0-0 (moy. 0) | 1-4 (moy. 2,5) | 2-2 (moy. 2) | 0/6 | 0-0 (moy. 0) |
| B | — | — | 212-299 (moy. 249,3) | 4-11 (moy. 8) | 0-0 (moy. 0) | 2-3 (moy. 2,8) | 2-2 (moy. 2) | 0/6 | 0-0 (moy. 0) |
| C | — | — | 189-270 (moy. 231,5) | 3-11 (moy. 7,7) | 0-0 (moy. 0) | 1-4 (moy. 2,5) | 2-2 (moy. 2) | 0/6 | 0-0 (moy. 0) |
| D (témoin) | 44 % [25 %-66 %] | 78 % [55 %-91 %] | 187-271 (moy. 224,7) | 2-12 (moy. 6) | 0-2 (moy. 0,3) | 2-4 (moy. 3) | 2-2 (moy. 2) | 0/6 | 0-0 (moy. 0) |

Taux du juge par tâche, biais de position (part de réponses « 1 »), réponses écartées :

- A/B : tâche 1 : 100 %, tâche 2 : 11 % ; position 1 : 39 % ; écartées : 0
- D/B : tâche 1 : 44 %, tâche 2 : 44 % ; position 1 : 28 % ; écartées : 0
- A/C : tâche 1 : 78 %, tâche 2 : 44 % ; position 1 : 44 % ; écartées : 0
- D/C : tâche 1 : 56 %, tâche 2 : 100 % ; position 1 : 39 % ; écartées : 0

Marqueurs qui s'écartent (A contre B, la règle) : aucun.

Marqueurs qui s'écartent (A contre C, à côté) : aucun.

**Témoin D, à part** : D contre B 44 % [25 %-66 %] (règle), D contre C 78 % [55 %-91 %].

### Coût et exécution

- Coût des runs Claude Code : 4.98 $ ; du juge et des correcteurs : 9.91 $ ; total **14.89 $** (plafond 120 $). **Ce total est incomplet pour le reviewer** : Vibe ne rend aucun coût, ses 24 runs sont comptés à 0 $.
- Relances : 6 (dont 2 dossiers de `lost/` : cellule perdue 2 fois, puis rejouée à la main). Arrêt du banc : aucun.
- **Lancements : 78 au lieu des 72 du cadrage (« plafond compris »)**, soit 6 de plus ; le plan en admettait au plus 7.
- Modèles lus dans les flux : claude-opus-5-5, claude-sonnet-5-5.

### Écarts et limites, par leur nom (rapport)

- **Comparateur.** La règle lit A/B et D/B (le cadrage). A/B mêle le nom et la personnalité ; A/C isole la personnalité. Les deux verdicts sont rendus côte à côte et peuvent différer : ce rapport ne tranche pas entre eux.
- **Reviewer sous Vibe, sans `bash`, diff dans le message.** Vibe ne tient pas les `Bash(...)` du reviewer : il n'a aucun `bash`, et le diff est donné dans le message des 4 conditions. Le cadrage voulait le kit du produit. L'écart est le même pour les 4 conditions (pas de biais entre elles), mais le verdict ne vaut que pour cet agent plus étroit.
- **Deux cellules rejouées à la main, hors protocole.** `rev-1-A-1` et `rev-2-C-3` ont été perdues deux fois (Vibe sans réponse), puis rejouées avec un seuil de blocage raccourci (3 minutes au lieu de 10). Elles touchent les conditions A et C.
- **Intervalles trop optimistes.** Les 18 jugements d'un rôle et d'une comparaison croisent 3 x 3 runs : chaque run sert dans plusieurs paires, les jugements ne sont pas indépendants, et l'intervalle de Wilson (qui suppose n = 18 indépendants) est trop étroit. Un taux à 61 % repose sur un seul jugement de plus que 60 %.
- **Coût de Vibe inconnu.** Voir plus haut : le total est un minimum.
- **Relance en une commande.** Elle suppose les kits gelés (`kits/*.json`, des données de l'instance, non versionnées : `measure.py freeze` les refait depuis le registre de l'instance) et `--instance`, `--runtime`. Le dossier `donnees/` de la PR porte les sorties et les jugements ; l'archive complète (flux bruts, transcripts) est hors dépôt.
- **Marqueur du ton du reviewer.** Il est réduit au décompte des « bloquant » (et, à titre informatif, des « suggestion ») ; la gravité du seul défaut de style est lue par le correcteur.

### Relancer

Commit `c9f2ab633`, empreinte des fixtures `09569332a794172b7a8bb636b05c9b1e2d26d8f3cd534f6b889532bdddc43372`. Une seule commande, reprenable (une cellule qui a son `record.json` est sautée) :

    uv run --project core python docs/research/mesure-des-personas/measure.py all

### Lecture, limites et écarts

**Ce que le rapport dit, et ne dit pas.**

- **Reviewer et développeur : canal noyé.** Le témoin D (la personnalité contraire) n'est pas reconnu contre B : D/B vaut 44 % pour le reviewer et 56 % pour le développeur
  (≤ 60 %). Aucun « nul » ne peut être rendu, et aucun marqueur ne s'écarte. C'est le cas « témoin muet » du cadrage, qui appelle une carte de suivi sur la place de la
  personnalité dans le prompt, à cadrer avec l'architecte ; je ne l'ai pas cadrée.
- **PO : « contraire », sur un seul marqueur, à lire avec prudence.** Le nombre de mots de A est plus haut que celui de B, sur les deux tâches, avec des plages disjointes
  (tâche 1 : 506-536 contre 455-491 ; tâche 2 : 239, 240, 507 contre 198-231), alors que les instructions disent « court ». La règle le range donc en « contraire ». Trois runs par
  cellule : la plage de A, tâche 2, tient à un seul run à 507 mots. Contre C, ce même écart n'existe pas (C écrit autant ou plus que A sur la tâche 1) : une part de l'effet vient
  du nom, pas de la personnalité seule. Le témoin D/B est à 72 % (entre 60 et 75 %), A/B à 67 % : le juge ne reconnaît pas A mieux que D.
- **Les deux lectures diffèrent.** Sur A/C et D/C (la personnalité seule), le PO et le développeur sont en canal noyé, le reviewer est « réel » de justesse (A/C 61 %, soit 11 jugements
  sur 18 : un de plus que le seuil ; Wilson 39-80 %). Ce n'est pas la règle du cadrage : ce rapport ne tranche pas entre les deux.
- **Le développeur écrit le test avant le code dans 24 runs sur 24**, dans les quatre conditions : la consigne « test d'abord » l'emporte sur la phrase « rapide ».
- **Pour A, la tâche 1 est mieux jugée que la tâche 2** (de 78 à 100 % contre 11 à 67 %), le témoin D va parfois dans l'autre sens. Avec 9 jugements par tâche, ces écarts se lisent avec prudence.

**Écarts avec le cadrage, par leur nom.**

- **Coût de Vibe inconnu** : le total (14,89 $) est un minimum ; les 24 runs du reviewer sont à 0 $.
- **78 lancements au lieu des 72** du cadrage (« plafond compris »), soit 6 relances (4 automatiques, 2 rejeux à la main), sous la limite de 7 du plan : `po-2-D-1` et `rev-1-C-2` perdus
  une fois puis réussis ; `rev-1-A-1` et `rev-2-C-3` perdus deux fois (Vibe sans réponse), rejoués à la main avec un seuil de blocage de 3 minutes (leurs dossiers perdus sont dans
  l'archive, sous `lost/`, et dans `donnees/perdues/`).
- **Reviewer sans `bash`** : Vibe ne tient pas les `Bash(...)` du kit ; le diff est donné dans le message, pour les 4 conditions.
- **Intervalles non indépendants** : les 18 jugements croisent 3 x 3 runs ; Wilson les traite comme indépendants et est trop étroit.
- **Comparateur** : la règle de la première version du banc lisait A/C et D/C ; elle lit maintenant A/B et D/B. Les verdicts ont été recalculés sur les mêmes jugements : aucun run n'a été rejoué, aucun jugement refait.

**La cause des cellules perdues (Vibe).** Les runs perdus n'ont que le message de l'utilisateur ; l'export dit `usage: 0 token`. Le journal de Vibe (`vibe.log`) montre, à toute heure et
pour les sessions de production aussi, des `Retrying model completion … ConnectError` (DNS) et `ReadError`, avec des essais de plusieurs minutes pendant lesquels le flux est muet.
C'est un défaut de réseau intermittent, pas de la persona ni du banc : la même entrée a aussi fini en 21 s. Le banc donne 3 minutes à un flux Vibe silencieux (10 à Claude Code), puis le tue.

**Écarts avec la production, les mêmes pour les 4 conditions.** Pas de hooks ; un `debussy` et un `gh` factices ; aucune variable `DEBUSSY_*` ; un dépôt jouet et son `AGENTS.md` à la place de ceux de
l'instance ; le profil Vibe de la condition A n'a pas le digest de la production ; DEV-2 : le jouet renvoie 3630 pour `"1h30"` (le plan disait 90) ; le smoke ouvre la matrice et les 69 autres cellules
sont mélangées avec la graine 299 ; le plafond de 120 $ est tenu en 105 $ pour les runs, 15 $ en réserve pour le juge.

**Hors de cette carte.** `debussy test --fast` échoue sur 3 erreurs `F821` (`caller` non défini, `core/domain/debussy/board/service.py:1287`). Elles préexistent : je les ai rejouées sur
`origin/next` (`13937cf24`) dans un worktree jetable, et la branche n'a aucun diff sous `core/`.

**Quel code a produit quoi.** La matrice a été lancée au commit `d43ddd0ab` ; les 2 cellules perdues ont été rejouées et le juge a tourné au commit `4fceec532` ; les commits suivants n'ont touché ni
les prompts, ni les fixtures de la matrice. L'empreinte des fixtures du run était `e723…218d` ; elle a changé depuis parce que `fixtures/rapport-reference.md` (le rapport de référence des tests)
en fait partie et a été régénéré : ni stub, ni tâche, ni prompt n'a changé. Le rapport ci-dessus est régénéré depuis les jugements en cache (rien n'est rejoué).

**Limites du banc relevées par la revue et gardées.** Le manifeste (`manifest.json`) n'est qu'un audit, puisque des cellules concurrentes se sont écrasé des lignes (le nettoyage ne s'y fie pas) ;
les docstrings des stubs sont en français, parce que ce sont les octets exacts qui ont tourné. `--instance` et `--runtime` (ou `MEASURE_INSTANCE` et `MEASURE_RUNTIME`) sont désormais obligatoires.

**Données.** `donnees/` porte, par cellule, la sortie finale, la persona, le diff, les marqueurs, la note, le coût et l'issue (`cellules/`), les cellules perdues (`perdues/`) et `judgments.json`.
`measure.py export --out donnees` la refait. Les flux bruts et les transcripts restent dans l'archive, hors dépôt.

**Nettoyage.** Les 317 transcripts Claude Code de la mesure et les 4 profils Vibe qu'elle a créés ont été retirés de l'instance (`measure.py cleanup`) après leur mise en archive ; rien d'autre n'a été supprimé.
Le dossier de travail est gardé jusqu'à la validation de la carte : la relance idempotente en a besoin, et il se supprime d'une commande (`rm -r ~/.local/state/debussy/measure-299`).
