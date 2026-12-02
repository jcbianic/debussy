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
| Reviewer | `f411hp` (Lili Boulanger) | **Vibe** (décision Q1 : le harnais réel de l'agent) | celui de Vibe, lu dans le flux |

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
`record.json` (écrit atomiquement, en dernier) est sautée : la reprise est idempotente. 2 runs en parallèle, 20 minutes au plus par run, une
relance par run perdu, au plus 7 relances, **plafond de 120 $** (runs et juge) : ces trois-là arrivent avec le ticket T3.

Commandes :

    uv run --project core python docs/research/mesure-des-personas/measure.py freeze
    uv run --project core python docs/research/mesure-des-personas/measure.py run [--only <cellule>|smoke]

### Le juge et les marqueurs

- **Juge en aveugle** : un juge (opus, aucun outil, aucune persona, JSON strict) reçoit la tâche, la personnalité testée et deux sorties dans
  un ordre tiré au hasard (graine 299) : « l'un des deux agents a reçu cette personnalité, l'autre non. Lequel ? ». Le nom de la persona
  (nom complet et chaque partie de 4 lettres ou plus) est retiré de toutes les sorties. Pour un rôle, une tâche et une comparaison, les 3 × 3
  croisements : 18 jugements par rôle et par comparaison.
- **Comparaisons** : A/B, D/B, A/C, D/C sont toutes calculées et rapportées. **La règle (Q2, décision du Directeur) lit A/C et D/C** : le nom
  y est constant, on mesure la personnalité seule. X désigne le comparateur, C.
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

À venir (ticket T5).
