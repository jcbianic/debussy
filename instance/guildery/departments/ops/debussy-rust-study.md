# Étude : le cœur Debussy en Rust, pour la fiabilité et la performance

Carte `improve-2026-10-06-d6`, idée du Director (fil `proposal-2026-10-06-d6`).
C'est une étude : aucun code de la Guildery n'a été modifié. Les mesures datent
du 2026-10-06, entre 12:17 et 13:50 (heure de Paris). Elles ont été prises sur
l'hôte, pendant que la Guildery tournait (charge 5 à 7 pour 4 cœurs, d'autres
agents au travail). Tout a tourné depuis le worktree ou hors dépôt, sous
`/media/jcbianic/FastData/jcbianic/debussy-study/` (désigné `$S` plus bas ;
voir § 8). Ce qui n'a pas été observé est marqué *[inférence]*.

Références `chemin:ligne` sur `dccf2d9` (`main` du 2026-10-06). Le plan est
guildery#1, les fiches c12 (#13) et c16 à c21 (#17 à #22).

## Verdict

**Option D : le cœur reste en Python fourni par uv, typé strictement, avec
`mypy --strict` dans la porte du cœur (c13). Les tests de contrat en boîte
noire restent le premier levier de fiabilité. Rust reste possible « à terme »
derrière les mêmes contrats : la maquette l'a prouvé.** Ni B ni C pour l'instant.

- **Le chiffre qui décide.** Sur les correctifs du code de la Guildery, Rust
  en aurait évité **0 sur 64**, et Python typé strict aussi **0 sur 64**.
  L'historique ne couvre que 14 jours : le dépôt commence le 2026-09-22, il n'y
  a donc pas 30 jours de correctifs. Ces 64 correctifs viennent de 52 commits.
  Sur 0 observé, la borne haute à 95 % est d'environ 4,7 %. 89 % des correctifs
  relèvent de la logique, de l'interface, d'outils externes, de délais ou de
  prompts. 11 % relèvent d'un contrat écrit entre scripts (S), qu'aucun des deux
  compilateurs ne voit. Seuls 14 correctifs touchent du Python, et 1 seul
  touche du code que le cœur posséderait (§ 1).
- **La performance est une question d'algorithme, pas de langage.**
  - La console prend 23 à 30 % d'un cœur processeur. Elle relit 4 885 fichiers
    et fait 13 000 `stat` à chaque changement d'état. En Python, avec un cache
    et un seul balayage, elle tomberait à environ 8 %. En Rust, avec le même
    algorithme, elle serait à environ 8 à 9 %.
  - Le tick dure 66 s en médiane et lance 77 057 processus. Son coût vient
    d'un `jq` lancé par fiche de session : le même travail en un seul processus
    prend 0,12 s, en bash comme en Python (§ 2).
- **La maquette de c16 est écrite deux fois, en Rust et en Python typé, sous
  le même test de contrat de 204 cas.**
  - Chaque version a été écrite en 4 à 5 min par un agent et était verte au
    premier passage.
  - Rust fait 398 lignes de code, Python 299.
  - Démarrage : 0,8 ms en Rust, 12 ms en Python direct, 22 à 56 ms par `uv run`.
  - Sur 18 défauts injectés :
    - la porte Rust (rustc et clippy) en attrape 5, la porte Python (pyright
      et mypy stricts) 2 ;
    - le contrat en attrape 12 en Rust et 11 en Python ;
    - deux défauts ne sont attrapés que par Rust : une valeur `Option`
      formatée comme présente, une écriture dont le nombre d'octets écrits
      est ignoré (§ 5).
- **Pour c12 (#13), trois corrections, sans changer de langage.**
  - `bin/gcore` ne doit pas faire `exec uv run …` : `uv` reste le processus
    parent, et un `SIGKILL` sur `gcore` laisse le verrou tenu. Le test de
    contrat l'a vu : 203 cas passent sur 204.
  - Le groupe dev reçoit mypy.
  - Les cas de contrat de la maquette servent de point de départ à c16 et c21
    (§ 6).

## 1. Fiabilité : ce qui aurait évité les correctifs

### Méthode
- Les 204 commits de `main` ont tous été examinés (`git log main`, du
  2026-09-22 au 2026-10-06). Pour chacun, on a lu les morceaux du diff qui
  retirent des lignes (`git show -U2 -M`), sans se fier au message.
  Une seconde passe a cherché, dans le Python seulement, des candidats T ou R
  (gardes `None`, `KeyError`, `OSError`, confusions de types, `str` et `bytes`,
  courses).
- Un correctif est un commit qui corrige un comportement faux à `<hash>^`,
  même s'il est caché dans un commit de fonctionnalité. Un défaut corrigé dans
  plusieurs fichiers ne compte qu'une fois. On trouve ainsi **52 commits de
  correction et 64 défauts**.
- Chaque défaut reçoit une seule catégorie, celle qui l'aurait évité au
  moindre coût :
  - **T**, Python typé strict (pyright ou `mypy --strict`). T implique aussi
    le compilateur Rust.
  - **R**, le compilateur Rust seul : `Result` à traiter, `match` exhaustif,
    possession, décodage typé.
  - **S**, un contrat écrit entre processus ou langages (bash/jq, Python, JS,
    prompts).
  - **N**, rien de tout cela : logique, interface, outil externe, délai,
    prompt, configuration.
- Le tableau complet est en annexe A : chaque défaut y a son commit et sa
  justification, pour qu'on puisse contester le classement.
- **Vérification empirique.** Pour chacun des 14 correctifs Python, on a extrait
  le fichier d'avant le correctif (`git show <hash>^:<chemin>`, 16 fichiers). On
  l'a passé à pyright 1.1.414 en mode strict et à `mypy --strict`
  (`$S/fix-audit/pre/`).

### Résultats
| | tous les défauts (64) | dans le périmètre du cœur (5) |
|---|---|---|
| T : Python typé strict les aurait évités | **0** | 0 |
| T ou R : le compilateur Rust les aurait évités | **0** | 0 |
| S : un contrat écrit | 7 (11 %), dont 4 de confiance faible | 0 |
| N : rien de tout cela | 57 (89 %) : logique 23, outil externe 10, interface 10, délai 6, prompt 4, configuration 3, processus 1 | 5 |

- **Par langage.** Bash 26, JS/HTML/CSS 17, Python 14, prompts 4,
  configuration 3. Un cœur en Rust ne remplacerait que du Python et du bash
  ; le JS de la page et les prompts lui échappent.
- **Périmètre du cœur** (PAUSE, verrou, racine, journal, verdict de quota,
  gardes HTTP, décodeur de transcriptions). Il compte 5 défauts :
  - 4 sur la fraîcheur du cache de quota ou sur sa configuration
    (`074dcc3`, `99f0aae` ×2, `b49e9af`), dans `bin/usage` (bash et jq) et
    dans `guildery.conf` ;
  - 1 sur la fenêtre de lecture du journal (`99f0aae`, `events(limit=200)`
    utilisé comme s'il était complet).

  Ce sont tous des défauts de temps ou de logique, que seul un test avec une
  horloge factice aurait attrapés.
- **Vérification empirique : 0 ligne corrigée signalée sur 16 fichiers.**
  - pyright strict signale 15 242 erreurs sur ces 16 fichiers, dont 97,6 % de
    `reportUnknown*` ou `reportMissing*` : de l'annotation manquante sur du
    JSON non typé.
  - Deux signalements d'une vraie règle tombent près d'un défaut sans le
    toucher : `99f0aae` ligne 501 et `1aadbe2` lignes 1266-1267.
  - Les lignes corrigées sont bien typées. Il s'agit d'ordonnancement, de
    cache, de la mauvaise source de données pour un prompt, d'une regex, d'une
    chaîne shell ou d'un nombre littéral.
- **Ce qu'un cœur absorberait vraiment, ce sont les 7 S.**
  - Il s'agit de règles ou de formats écrits en double : la regex d'en-tête
    de revue en trois exemplaires (`789dc70`), le rythme transmis en texte
    libre (`804c548`), les préfixes de rôles (`eed9cfc`), le sens de `model`
    (`99f0aae`), la résolution du réglage par défaut (`c3ec15d`), le
    destinataire `to` (`bd6bc7a`) et le frontmatter du courrier (`f1febc3`).
  - Un schéma et un seul analyseur les tiennent, dans n'importe quel langage.
    C'est l'argument des contrats de guildery#1, pas celui du compilateur.
- **Biais à garder en tête.** L'historique est écrasé : un commit porte
  souvent une fonctionnalité entière. Les bugs qu'une session a corrigés avant
  de committer sont invisibles ici, et c'est là qu'un compilateur aide le plus.
  La maquette (§ 5) mesure justement cette part-là.

### Journaux (7 jours, home en lecture seule)
`journalctl --user -u guildery-console -u guildery-tick -u guildery-responder --since '7 days ago'` :
on compte **163 tracebacks, tous dans `guildery-console`** (la carte en
annonçait 160).
- **162 sont des coupures réseau côté client** : 66 `ssl.SSLEOFError`,
  48 `ConnectionResetError` et 48 `BrokenPipeError`. Toutes passent par
  `wfile.write` dans `Handler.send` (`bin/console:4857`). Le serveur ne
  redéfinit pas `handle_error`, donc `socketserver` imprime une trace pour
  chaque onglet ou téléphone qui raccroche.
  - C'est du bruit de journal, pas un bug.
  - Quatre lignes de `handle_error` le règlent en Python.
  - En Rust, l'erreur est un `io::Result` visible, mais l'ignorer tient aussi
    en une ligne.
- **1 est une `KeyError: 'DRIVE_EVERY_MIN'`**, survenue le 2026-10-04 à
  22:42:13 dans `build_state`.
  - `conf()` (`bin/console:100-103`) lit `guildery.conf` par `bash -c` et
    zippe la sortie. Une lecture tronquée donne un dictionnaire incomplet.
  - Elle tombe 4 s avant un atterrissage. *[inférence]* : `guildery.conf` a
    été lu pendant qu'on le récrivait.
  - Ni pyright ni rustc ne la voient. Une configuration décodée une fois, avec
    une erreur explicite, l'attrape au décodage, en Python comme en Rust (S).
- `runtime/logs/*.log` ne contient aucun traceback Python. Les autres erreurs
  (`jq` en SIGPIPE, `curl` 429/401, `gh` 504) ne sont pas des erreurs de
  compilation.

## 2. Performance : profils

### Console (`bin/console`)
- **Mesure live, passive**, par `/proc/<pid>/stat` et `ss`, sans s'attacher au
  processus :
  - CPU : 23 à 30 % d'un cœur, plus environ 5 % dans les processus fils
    (`bin/observe`, `gh`, `bin/usage`), avec 1 ou 2 clients ;
  - mémoire résidente : de 99 à 240 Mo en 13 min de fonctionnement.

  Le chiffre de la carte (18 %) ne se reproduit pas comme valeur stable : le
  service a été redémarré 8 fois dans la journée. Le CPU suit le rythme des
  changements d'état, pas le nombre de clients.
- **Réplique.** L'état de la home a été copié en lecture seule dans le worktree,
  sans les secrets, puis retiré à la fin. On a ajouté des cales `omp`, `gh`,
  `curl`, `systemctl` et `git`, et simulé une page ouverte : un flux SSE
  `/api/events`, plus `POST /api/ux` toutes les 60 s.

| phase | clients | CPU console |
|---|---|---|
| sans client | 0 | 5,3 % |
| état statique | 1 / 3 | 6,4 % / 6,7 % |
| un changement toutes les 15 s | 1 / 3 | 12,6 % / 13,3 % |
| **un changement toutes les 5 s (proche du live)** | 1 / 3 | **18,8 %** (+4,6 % de fils) / 22,7 % |

- **D'où vient le coût**, mesuré avec py-spy, cProfile et un banc
  (`$S/profiles/console/`).
  - Le plancher vient du `watcher` (`bin/console:3775`). Toutes les 1,5 s, il
    appelle deux fois `watched_signature` (`:3793`), qui rebalaie 327 dossiers
    et environ 13 000 entrées, avec un `stat` et un SHA-1 par entrée :
    84 ms par passage, soit 5,6 % d'un cœur.
  - Chaque version de l'état coûte environ **0,5 s de CPU**. `build_state()`
    (`:3660`) prend 425 à 449 ms : il fait 4 885 `open`, 5 660 `json.loads`
    et 6 447 `glob` (les 2 325 fiches de `runtime/sessions` sont toutes
    relues). L'état produit pèse 3,45 Mo et passe deux fois par `json.dumps`.
  - Par catégorie : logique Python 52 %, système de fichiers 31 %, JSON 14 %,
    regex 2 %, socket 0 %.
- **Langage ou algorithme.**
  - Lire les mêmes 4 885 fichiers avec `os.open`/`read` nus prend 32 ms, et
    `json.loads` en prend 36. Ce plancher d'E/S et d'analyse fait 69 ms sur
    449, soit 15 %.
  - Un banc Rust (std et serde_json, sur les mêmes fichiers,
    `$S/rust-bench/`) n'est **pas plus rapide** sur ce plancher :
    - lecture 44 ms ;
    - lecture et analyse 56 ms ;
    - `scandir` et `stat` 35 ms, contre 48 à 50 ms en Python.

    Un gain de 10 à 50 fois ne porte que sur les 85 % de logique.
  - Une expérience de cache en Python (`cache-experiment.py`), en mémoïsant
    la lecture par mtime et taille, puis `json.loads`, puis
    `sessions()`/`messages()`, fait passer `build_state` de 423 ms à
    **163 ms (−61 %)**.

| scénario (hypothèse : 0,3 version/s) | CPU console |
|---|---|
| aujourd'hui | ~23 % |
| Python + algorithme (un seul balayage ou inotify, cache par mtime, un seul `dumps`) | **~8 %** |
| Rust, même algorithme *[inférence]* | ~8-9 % |
| Rust + algorithme *[inférence]* | ~1-2 % |

La mémoire baisserait probablement en Rust *[inférence, non mesuré]*.

### Tick (`bin/tick`, bash)
- **Live sur 48 h** (`journalctl -u guildery-tick`) :
  - 1 807 déclenchements du minuteur, dont 705 (39 %) sautés parce que le
    tick précédent tournait encore ;
  - 1 102 vrais ticks : médiane **66 s**, p90 216 s, p99 365 s ;
  - le tick occupe 64 % du temps.
- **Réplique**, sans réseau, avec `MODULES_OFF="stacks verify"` et `git`
  bloqué pour push et fetch :
  - 72,8 s de temps réel, dont 69,5 s de CPU (95 % d'un cœur), ce qui
    reproduit la médiane live ;
  - `strace` compte **77 057 `execve`** : `jq` 61 %, `basename` 21 %,
    `awk` 16 %.
- **Où passe le temps.**
  - `bin/debussy session list` est lancé environ 7 fois par tick et prend 6,7 s à chaque
    fois, soit 63 % du tick. Il lance un `jq` par fiche (`l'ancien `guildery` (supprimé, ADR 0013):125`).
  - `reconcile` prend 11 s (15 %), avec `jq` et `basename` par fiche
    (`l'ancien `guildery` (supprimé, ADR 0013):640-645`).
  - `converse` prend 14 %.
- Le même parcours en un seul processus prend **0,12 s** avec `jq -s` (le tick
  le fait déjà ligne 448) et 0,13 s en Python. Le gain est de 50 fois sans
  changer de langage. Le coût unitaire est un `fork/exec/wait` de 2,9 ms par
  fiche : un portage Rust qui garderait un `jq` par fiche coûterait pareil.
- On compte **2 342 fiches**, et il s'en ajoute 200 à 700 par jour. À 4 000
  fiches, `ps` prendrait 11,6 s et le tick dépasserait sa période en
  permanence.

### `l'ancien `guildery` (supprimé, ADR 0013)` (bash) et démarrages
| commande (réplique) | temps réel |
|---|---|
| `ps` / `ps -a` | 6,7 / 6,8-7,3 s |
| `reconcile` | 9,4-10,5 s |
| `spawn scout --force` (omp en cale) | 0,36 s |
| `usage check` | 0,23 s |
| `conversation 12` | 4,8 s (un `awk` par message) |

| démarrage d'un processus | ms |
|---|---|
| `bash -c :` / `jq -n 1` | 1,5 / 2,4 |
| binaire Rust (hello ; `gcore pause check` de la maquette) | 1,7 ; 0,8 |
| `python3 -I -S -c pass` / `python3 -c pass` | 8,6 / 11,1 |
| `gcore` Python de la maquette, direct / `.venv` 3.14 | 12 / 13 |
| `python3` + imports stdlib usuels (`json`, `re`, `pathlib`, `subprocess`…) | 34,8 |
| `uv run --frozen --offline` (maquette / `--python 3.12 -c pass`) | 22-25 / 56 |

Un `gcore` en Python appelé par processus coûte 12 à 56 ms par appel ; en Rust,
environ 1 ms. Ce coût ne compte que dans une boucle : par requête HTTP ou par
fiche. Pour un `spawn`, un tick ou un événement, quelques appels par minute,
il est négligeable.

## 3. Pièce par pièce : c16 à c21 et le serveur de console

Les lignes existantes à remplacer viennent de la mesure de typage
(`$S/typing/`). Le rapport de taille Rust/Python, 1,33, vient de la maquette
(398 lignes de code contre 299).

| pièce | code actuel remplacé | ce que Rust apporte | ce que Rust coûte |
|---|---|---|---|
| **c16** PAUSE, verrou, racine | Python 26 lignes (console 9, observe 7, production 10) ; bash : idiomes `flock(1)` dans tick, land, sync et guildery | **mesuré** (§ 5) : une porte plus dure sur les chemins d'erreur (`Option`, `#[must_use]`) ; un binaire de 0,5 Mo ; démarrage en 0,8 ms | `libc` et un bloc `unsafe` pour le décalage local (std n'a pas d'heure locale) ; `serde_json` ; 33 % de lignes en plus ; une chaîne cargo sur chaque hôte |
| **c17** journal v1 | écrivains Python 27 lignes (observe `Log`, console `log_event`) ; lecteurs Python 52 lignes ; 3 écrivains `jq` (land, sync, guildery) | un schéma `serde` typé à l'écriture ; les écrivains bash passent de toute façon par `gcore event` | le fuseau du profil (Europe/Paris) demande une crate de fuseaux (base tz embarquée), là où Python a `zoneinfo` ; les champs restent libres, donc le registre des kinds est une donnée, pas un type |
| **c18** quota et rythme | `bin/usage` : 128 lignes, 97 de code, **bash et jq** ; c'est là que tombent 4 des 5 correctifs du périmètre du cœur | du code neuf dans les deux langages | les 4 défauts réels sont des bornes de temps et de cache : un test à horloge injectable les attrape, le type non ; mêmes besoins de dates que c17 |
| **c19** gardes HTTP | 32 lignes de gardes mêlées à `do_GET`/`do_POST` ; serveur `gcore serve` à écrire | un serveur natif | **la voie (b) disparaît** (la console importe le cœur, lot A2) : la console Python ne peut pas importer du Rust sans PyO3. Les gardes resteraient en double (Rust pour `gcore serve`, Python dans la console) jusqu'à une réécriture de la console, ce que guildery#1 interdit d'un bloc. Une pile HTTP ajoute ses crates *[non mesuré]* |
| **c20** décodeur de transcriptions | `factory.py` : 87 lignes de décodage ; contexte en `jq` (`l'ancien `guildery` (supprimé, ADR 0013):482-506`) | décodage `serde` sûr ; appel par processus à environ 1 ms, adapté au cas « par requête » | même gain obtenu en Python typé : `factory.py` passé en strict en **3 min** (+77/−54 lignes), **10 lignes malformées sur 12 faisaient planter** le décodeur actuel, 0 après typage des frontières. Par processus, Python coûte 12 à 56 ms par `/api/session` ; par bibliothèque (A2), rien |
| **c21** tests de contrat | aucun (n'existent pas) | rien : ils sont indépendants du langage | rien : **la même suite de 204 cas a jugé les deux maquettes sans modification** |
| **serveur de console** (hors c16-c21) | `bin/console` : 5 432 lignes (4 561 de code), dont `act()` 822 et `Handler` 533 | environ −15 points de CPU *[inférence]*, à algorithme égal | le même gain s'obtient en Python par l'algorithme (§ 2) ; une réécriture d'un bloc est interdite par guildery#1 |

**Agents et revue.**
- Sur une pièce de 300 à 400 lignes, les agents ne sont pas mesurablement
  moins sûrs en Rust : 4 min 10 s contre environ 5 min, vert au premier
  passage dans les deux cas. Le compilateur n'a arrêté qu'une API `libc`
  inventée.
- Ce n'est pas mesuré sur du code asynchrone ou HTTP en Rust (tokio,
  durées de vie), ce que c19 demanderait.
- La revue par le Director porte sur 33 % de lignes en plus, avec un bloc
  `unsafe`. Son aisance en Rust n'est pas connue ici : c'est une question à
  lui poser, elle pèse sur le code 6 de chaque changement du cœur.

## 4. Options chiffrées

Les gains de fiabilité viennent des § 1 et § 5, les coûts des § 2 à § 5.

| | A : Python par uv (prévu) | B : cœur Rust dès c12 | C : Python, puis Rust sur le point chaud | **D : Python typé strict** |
|---|---|---|---|---|
| à installer par hôte | uv et Python géré (112 Mo) | rustup et cargo (630 Mo, 41 s), les outils de compilation sous macOS ; Python reste requis pour l'habillage | comme A | comme A, plus mypy dans le groupe dev (Python pur) ; pyright demanderait node |
| porte `bin/land` en plus | `py_compile` et tests | `cargo build` (4,6 s à froid, 0,8 s en incrémental) et clippy | comme A | `mypy --strict` : 0,2 s à chaud, 1 à 3 s à froid |
| c16 écrit par un agent | 299 lignes, environ 5 min | 398 lignes, environ 4 min | comme A | comme A (même maquette, déjà stricte) |
| défauts injectés pris par la porte (sur 18) | 0 | **5** | 0 | 2 (et la variante a3) |
| … pris par la porte ou par le contrat | 13 | **17** | 13 | 13 |
| correctifs réels évités (sur 64) | 0 | 0 | 0 | 0 |
| démarrage par appel | 12 à 56 ms | ~1 ms | 12 à 56 ms | 12 à 56 ms |
| console branchée sur le cœur par bibliothèque (c19 A2, c20) | oui | **non** : processus seulement, gardes en double | oui | oui |
| macOS (Mauricio) | uv et Python géré | un binaire, sans uv pour le cœur | comme A | comme A |
| réversible | oui (contrats neutres) | oui, mais tout ce qui est écrit en Rust reste en Rust | oui | oui |
| CPU de la console | inchangé ; ~8 % avec l'algorithme | inchangé tant que la console reste en Python | **aucun point chaud lié au langage** : le profil renvoie à l'algorithme | comme A |

Lecture :
- **B** apporte deux prises que rien d'autre n'a, toutes deux sur des chemins
  d'erreur (§ 5 : a, d). En face, il coûte la voie bibliothèque de c19 et
  c20, une seconde chaîne d'outils sur deux hôtes et un tiers de code en plus
  à relire. Il n'évite aucun des 64 défauts réels.
- **C** se ramène à A aujourd'hui. Les deux points chauds mesurés, la console
  et le tick, se règlent par l'algorithme, sans changer de langage.
- **D** ne coûte que 0,2 à 3 s par atterrissage. Il force à typer les
  frontières JSON, et c'est cela qui a rendu sûr le décodeur de `factory.py`.
  Il ne rattrape pas les deux prises propres à Rust.

## 5. Maquette c16 en Rust et en Python typé

**Protocole** (`$S/mockup/`).
- Une spécification réduite de c16 (`SPEC.md`, plus `SPEC-NOTES.md` pour
  les interprétations) :
  - `gcore [--root] pause check|set|clear`, avec les codes 0, 3, 64, 66 et 70 ;
  - `gcore lock --name --wait -- cmd` en `flock(2)`, avec les codes 75, 127 et
    128+n ;
  - le format PAUSE v1, la lecture tolérante et l'écriture atomique.
- Une suite de contrat en boîte noire, écrite d'abord : unittest de la stdlib,
  175 cas en données, 21 scénarios de concurrence et de `flock(1)`, 8 auto-tests
  du validateur, soit **204 tests**. Elle désigne l'exécutable par `GCORE_BIN`
  et échoue sur une implémentation bâclée (165 échecs sur 204).
- Deux agents, sans accès au code l'un de l'autre, ont écrit le même `gcore`,
  avec chacun sa porte :
  - en Rust : `cargo build` sans avertissement et `clippy -D warnings` ;
  - en Python 3.12 stdlib : pyright strict et `mypy --strict` à 0, sans
    `Any`, `cast` ni `type: ignore`.
- Un troisième agent a injecté 18 défauts (et 13 variantes) dans des copies
  des deux versions, puis passé chaque copie à la porte et au contrat.

| | Rust 1.99 | Python 3.12 typé |
|---|---|---|
| temps d'écriture par l'agent (de la spécification au vert) | 4 min 10 s | ~5 min (environ 1,5 min d'outils) |
| itérations de porte / porte en échec | 5 / 2 (une API `libc` inventée, un lint de style) | 7 / 0 |
| passages du contrat avant le vert | 1 (204/204) | 1 (204/204) |
| lignes (total / code) | 454 / 398 | 367 / 299 |
| dépendances | `libc`, `serde_json` (6 crates compilées), 1 bloc `unsafe` | aucune |
| build à froid / incrémental | 4,6 s / 0,8 s | aucun ; porte pyright 2,1 s, mypy 1,0 s |
| binaire | 640 Ko (494 Ko strippé) ; `target/` 30 Mo | `.venv` 104 Ko + Python géré 112 Mo |
| démarrage de `pause check` (médiane / p95) | **0,78 / 1,18 ms** | 11,8-12,4 / 12,7-19 ms direct ; 22,5-25 / 24-54 ms par `uv run` |
| suite de contrat | 9,2-10,2 s | 14,8-22,1 s (selon la charge) |

Les deux versions ont été repassées par l'étude : 204 sur 204.

**Défauts injectés** (`$S/mockup/inject/`, un `.patch` par défaut et par
langage, rejouables par `run_all.sh`) :

| sur 18 défauts | porte | contrat seul | ni l'un ni l'autre | impossible à écrire |
|---|---|---|---|---|
| Rust | **5** (a, b, c, d, h) | 12 | 1 (n) | 0 |
| Python typé | 2 (c, h) | 11 | 4 (a, b, d, n) | 1 (k) |

- **Les deux portes attrapent** la valeur de `--wait` gardée en chaîne (c) et
  la confusion `bytes`/`str` (h). Le contrat les attrape aussi (53 et 36 échecs).
- **Seul Rust attrape** :
  - (a) un `Option` formaté comme présent : en Rust, E0277 ; en Python, la
    f-string imprime `"None"` sans rien signaler ;
  - (d) le nombre d'octets de `write` ignoré : `clippy::unused_io_amount`, et
    `unused_must_use` pour un `sync_all();` nu ;
  - (g3) le texte et le chemin inversés (`&Path` contre `&str`) ; en Python,
    le contrat l'attrape (27 échecs) ;
  - (b) une constante inutilisée seulement : aucune des deux versions n'a
    d'énumération de codes de sortie, donc l'oubli d'une variante ne peut pas
    s'écrire.
- **Le contrat seul attrape**, dans les deux langages, toute la logique, les
  délais et les formats :
  - échéance décalée d'un cran (i), verrou relâché avant la fin de la
    commande (j), heure UTC au lieu de l'heure locale (l), écriture non
    atomique (m) ;
  - `lockf` au lieu de `flock` (o), racine prise dans le dossier courant (p),
    code de signal faux (q), fraction de seconde gardée (r), clé JSON mal
    orthographiée (f), arguments de même type inversés (g, g2, g4).

  Ce sont les familles qui dominent les correctifs réels (§ 1).
- **Aucune des deux portes n'attrape** :
  - l'échec ouvert de `pause check` sur une erreur inattendue (n) ;
  - le `.unwrap()` ou l'`except` retiré sur le mtime (a2) ;
  - le `fsync` avalé volontairement (d2).

  Le contrat non plus : ce sont des **trous du contrat**, à combler dans c16
  et c21 :
  - un `lstat` en EACCES sur `operating/` ;
  - un PAUSE en lien cassé ;
  - une injection de fautes : `strace -e inject=fsync:error=EIO`, et un
    `write` court par `LD_PRELOAD`.
- **Lints optionnels.** `clippy::unwrap_used` attrape a2 et e, sans aucun
  faux positif sur la maquette. Côté Python, `reportUnusedCallResult`
  attrape d, mais au prix de 7 faux positifs.

**Constat pour la façade de c12.** Lancée par `uv run --frozen --offline`, la
version Python passe 203 cas sur 204. Le test `lock_released_when_gcore_is_sigkilled`
échoue : `uv run` reste le processus parent de Python, le `SIGKILL` tue `uv`,
et Python survit en gardant le verrou. `uv run` ajoute aussi 10 à 45 ms par appel.

## 6. Recommandation, et ce que devient c12 (#13)

**Option D.** La décision 3 du 05/10, Python par uv sur les deux hôtes, tient.
La décision 4, Rust envisageable à terme, tient aussi et est maintenant
démontrée : une suite de contrat a jugé une implémentation Rust telle quelle.
On n'ouvre pas de carte de réécriture : la performance se règle par deux
cartes d'algorithme, chacune avec un chiffre visé, mesuré ici.
- **Console** : de 23-30 % à **10 % d'un cœur au plus**, avec le même nombre
  de clients. Leviers : un seul `watched_signature` par passage ou inotify,
  un cache par mtime des fiches et du courrier, un seul `json.dumps` par
  version.
- **Tick** : une médiane de **moins de 10 s**, contre 66 s. `ps` et
  `reconcile` lisent les fiches en un seul `jq -s`, ou par `bin/observe`,
  au lieu d'un `jq` par fiche.

**Ce que devient c12 (#13)** : même squelette, avec trois retouches, plus une
note pour c18.
1. **La façade `bin/gcore`** n'enchaîne plus `exec uv run …` à chaque appel.
   Elle vérifie uv et `core/.venv` (échec fermé, avec le code de `cli.md`,
   comme prévu). Ensuite elle fait
   `exec "$root/core/.venv/bin/python" -I -m guildery_core "$@"`, sur un
   environnement créé par `uv sync --frozen --offline`.
   Raisons : le test de verrou sous `SIGKILL` (§ 5) et 10 à 45 ms par appel.
   Ce Python reste le Python géré par uv (`only-managed`), jamais celui du
   système.
2. **Le groupe dev reçoit mypy**, et c13 ajoute `mypy --strict core/src` à la
   porte du cœur.
   - mypy plutôt que pyright : il est en Python pur, alors que pyright exige
     `node` sur le PATH, ce qui n'est pas acquis sous macOS. Les deux ont
     attrapé exactement les mêmes défauts injectés (c, h, h2, a3).
   - Règle d'écriture : les frontières JSON passent par un `TypedDict` et des
     fonctions de rétrécissement, jamais par `Any` (c'est ce qui a rendu sûr
     `factory.py`).
3. **Les cas de contrat de la maquette** (`$S/mockup/contract/`, 204 tests)
   servent de point de départ à c16. Il faut y ajouter les trois trous vus en
   § 5 : échec fermé sur un `lstat` refusé, PAUSE en lien cassé, injection de
   fautes.
   - La suite prend 10 s avec le binaire Rust et 15 à 22 s avec Python. C'est
     au-dessus du budget de 10 s de `bin/test`
     (`instance/guildery/departments/ops/architecture-audit.md:360-361`).
   - Les scénarios de verrou chronométrés (environ 6 s) vont donc dans un lot
     lent, que c13 lance à l'atterrissage du cœur seulement.

Pour c18 : son contrat prend **une horloge injectable**. Les 4 défauts réels
du périmètre du cœur sont des bornes de temps (§ 1).

**Quand rouvrir Rust**, pièce par pièce, derrière les mêmes contrats. Il
suffit que l'un de ces faits soit observé :
- une pièce est appelée par processus dans une boucle, par requête ou par
  fiche, et son démarrage Python (12 à 56 ms) y domine ;
- l'installation d'uv et du Python géré bloque l'adoption par Mauricio sous
  macOS (cartes d13, d14) ;
- sur 30 jours de correctifs du cœur, une fois c16 à c20 atterris, au moins
  deux défauts sont du genre que seul Rust a attrapé ici : `Option` ou
  `Result` ignorés sur un chemin d'erreur.

**Hors de cette étude, à part** : les 162 traces réseau par jour de console se
règlent par un `handle_error` de quatre lignes dans `Server`
(`bin/console:5390`). C'est une petite carte, pas une question de langage.

## 7. Limites
- **14 jours d'historique et non 30.** De plus, l'historique est écrasé : les
  bugs corrigés dans la session qui les a créés n'y figurent pas.
- **Le classement est un jugement.** Les défauts ont été lus par 9 lecteurs en
  parallèle, puis le Python a été revérifié. 16 lignes sont de confiance
  faible ; les retirer ne change aucun chiffre de tête.
- **La maquette est une seule pièce** de 300 à 400 lignes, avec un seul agent
  par langage. Le code asynchrone et HTTP en Rust (c19) n'est pas mesuré.
- **Les défauts ont été écrits par un seul auteur.** Le « plus plausible »
  dans chaque langage est un jugement.
- **Console.** Le rythme des versions d'état en live (0,3 par seconde) est
  déduit, pas observé. Les appels `gh` par release n'ont pas été rejoués. La
  colonne Rust du scénario console est une projection : seuls les planchers
  d'E/S et le démarrage ont été mesurés en Rust.
- **Tick.** La réplique n'exerce ni le réseau, ni `stacks`, ni `verify`. Les
  p90 à p99 du live (216 à 365 s) ne sont pas expliqués.
- **Corrections apportées aux chiffres de la carte.**
  - Python : 12 148 lignes (10 388 de code) et non 14 000 ; `bin/console`
    fait 5 432 lignes.
  - JS de la console : 4 683 lignes, pas 5 600.
  - Tracebacks : 162 coupures réseau et 1 `KeyError`, et non 159 et 1.
  - Console : 23 à 30 % d'un cœur, pas 18 %.

## 8. Où sont les mesures, et la chaîne Rust
- Tout est sous `/media/jcbianic/FastData/jcbianic/debussy-study/` (1,2 Go),
  hors de la racine et hors de tout dépôt :
  - `fix-audit/` : tableau `fixes.tsv`, fichiers d'avant correctif, sorties de
    pyright et mypy ;
  - `typing/` : inventaire, erreurs par fichier et par mode, `factory.py`
    typé, cache uv de 111 Mo ;
  - `profiles/` : graphe de flammes `console/flame-live-like.svg`, cProfile,
    bancs, traces du tick ;
  - `rust-bench/` ;
  - `mockup/` : `SPEC.md`, `contract/`, `rust/`, `python/`, `inject/` ;
  - `toolchain/` : rustup et cargo 1.99, 647 Mo.
- **La chaîne cargo reste** dans `toolchain/`, pour que le Director puisse
  rejouer la maquette et les défauts injectés :
  `. $S/toolchain/env.sh && $S/mockup/contract/run.sh $S/mockup/rust/target/release/gcore`.
  - Elle n'est dans aucun PATH ni aucune unité systemd. Elle n'a rien écrit
    sous `$HOME` : ni `~/.cargo`, ni `~/.rustup`, ni rc de shell.
  - Une seconde copie, installée par le profilage dans `cache/`, a été
    retirée.
  - Les copies brutes des journaux (`journal7d.txt`, traces `execve`) ont été
    supprimées : les commandes pour les refaire sont dans les rapports
    détaillés de chaque mesure, gardés dans `reports/` (audit des correctifs,
    typage, profil, maquettes, défauts injectés).
- **Pour tout retirer** : `rm -rf /media/jcbianic/FastData/jcbianic/debussy-study`.
- **Effets de bord constatés et réparés.** Le run de la console en réplique a
  récrit `instance/guildery/operating/release-summaries.json` dans le worktree (`relsum_auto`,
  via la cale `omp`) ; le fichier a été restauré par `git checkout`. Aucune
  session de modèle ni aucun `git push` n'a été lancé, et `gh` et `curl`
  étaient en cale. `py-spy` a été désinstallé.

## Annexe A : les 64 défauts classés

`cœur` vaut o quand le code corrigé est dans le périmètre du cœur. `conf.` donne
la confiance du classement : h haute, m moyenne, l faible. Le TSV complet est
dans `$S/fix-audit/fixes.tsv`.

| commit | date | langage | cœur | cat. | conf. | défaut → pourquoi cette catégorie |
|---|---|---|---|---|---|---|
| 97a8d27 | 09-25 | config | n | N/ext | h | l'unité oneshot du tick tuait les sessions lancées par setsid → sémantique de cgroup de systemd |
| f1febc3 | 09-25 | bash | n | N/ext | h | gouverneur sur haiku sans mode auto : chaque écriture refusée, boîte jamais vidée → permissions de Claude Code |
| f1febc3 | 09-25 | bash | n | N/logic | m | dossier `processed/` jamais créé : le `mv` du gouverneur n'avait pas de destination |
| f1febc3 | 09-25 | bash+prompt | n | S | m | courrier avec frontmatter `---` posté tel quel sur Discord → format écrit par le LLM et lu par bash, non spécifié |
| f1febc3 | 09-25 | prompt | n | N/prompt | h | « copier le bloc de trace L2 » faisait revendiquer aux issues une persona non atteinte |
| f1febc3 | 09-25 | bash | n | N/ext | l | plugin Discord à portée utilisateur : chaque session se connectait au bot |
| a6dcd90 | 09-25 | prompt+bash | n | N/prompt | m | gouverneur démarrant sans contexte : réponses répétées, un fait faux |
| a6dcd90 | 09-25 | bash | n | N/logic | l | messages du Director traités par le modèle scout en avance sur le rythme (politique) |
| a6dcd90 | 09-25 | bash | n | N/logic | m | courrier envoyé dans l'ordre des noms de fichiers choisis par le modèle : réponses dans le désordre |
| 074dcc3 | 10-01 | bash | o | N/timing | h | relevé de quota à 96 % pris à 20:58 jugé frais à 21:00:04, après la remise à zéro hebdomadaire → borne de temps du cache |
| 074dcc3 | 10-01 | bash+config | n | N/ext | h | responder démarré avant le DNS au boot ; systemd le voyait sain |
| eed9cfc | 10-01 | bash | n | S | l | le tick ne comptait que `build-`/`review-` comme ouvriers, la console aussi `fix-` → préfixes de rôles dupliqués entre bash et Python |
| eed9cfc | 10-01 | bash | n | N/logic | l | l'instantané du drive ne donnait que les titres : PR en conflit manquées |
| 804c548 | 10-01 | js | n | S | m | `/(\d+)% allowed/` lisait « 15.4% » comme 4 → rythme transmis en texte libre de bash à JS |
| 5d33d26 | 10-01 | js | n | N/ui | h | chaque état poussé reconstruisait `#main` : défilement et brouillons perdus |
| 5d33d26 | 10-01 | python | n | N/logic | h | état ne différant que par l'horloge poussé en SSE toutes les 15 s → dédoublonnage par contenu |
| 03dff78 | 10-02 | bash | n | N/timing | h | les commits d'un builder en cours comptés « non revus » : alerte « PR au point mort » |
| 99f0aae | 10-02 | python | o | N/logic | h | signaux comptés sur `events(limit=200)`, tronqué les jours chargés → API plafonnée utilisée comme complète |
| 99f0aae | 10-02 | python | n | S | l | « Coût par modèle » scindé entre alias et id exact après omp → sens du champ `model` changé côté bash |
| 99f0aae | 10-02 | bash | o | N/timing | m | `fresh()` ne vérifiait que `seven_day.resets_at` : un relevé 5 h périmé tenait après la fenêtre |
| 99f0aae | 10-02 | bash | o | N/timing | m | cache de quota gardé 5 min après un changement d'identifiants : quota d'un autre compte |
| bd6bc7a | 10-03 | python | n | S | l | page chargée avant le changement de meneur : messages envoyés au gouverneur au lieu de Product → règle dupliquée page/serveur |
| ce59f8a | 10-03 | prompt | n | N/prompt | m | le tableau disait « le gouverneur vérifie », `governor.md` ne disait rien : cartes bloquées |
| 7e2fab4 | 10-03 | js | n | N/ui | l | lien profond vers une release qui vient d'être lancée : jamais défilé |
| ad607a3 | 10-03 | bash | n | N/ext | h | sweep à chaque tick : quota GraphQL de GitHub épuisé |
| b68f914 | 10-03 | bash+config | n | N/ext | h | `omp --plan` accepté mais ignoré en `-p` : le rôle plan ne planifiait pas |
| f8d7fe6 | 10-03 | bash | n | N/ext | h | même travers d'omp sous `--plan-yolo` |
| c3ec15d | 10-03 | js | n | S | l | la console montrait le modèle par défaut du département, `bin/converse` en lançait un autre → règle dupliquée bash/JS |
| 460f7ea | 10-03 | bash | n | N/logic | h | PR brouillon relayée comme prête, restée 8 h → sweep ne lisait pas `isDraft` |
| b49e9af | 10-03 | config | o | N/config | m | `PACE_UNTIL` périmé : allocation tenue à 100 % après déplacement de la remise à zéro |
| cf5c6fb | 10-03 | python | n | N/logic | m | une exception dans `run_one` laissait `current.json` : file vue occupée jusqu'au redémarrage → `try/finally` manquant ; Rust ne force pas non plus le nettoyage |
| bea1b8f | 10-03 | bash | n | N/logic | h | `auto_wake` appelé seulement quand le drive sautait : environ 34 % de quota perdu |
| c42cd02 | 10-03 | bash | n | N/timing | h | tick en avance de quelques secondes : période de 60 min devenue 75 |
| 1aadbe2 | 10-03 | python+bash | n | N/logic | h | PR empilées sur une PR de release ignorées → enfants directs au lieu de la fermeture transitive |
| 8186708 | 10-03 | config | n | N/config | h | `REMOTE_DEVICES` vide : téléphone du Director refusé ; la garde a fait ce qu'on lui demandait |
| 1c16345 | 10-03 | js | n | N/ui | l | tiroir translucide à 92vh sur téléphone |
| c875e42 | 10-03 | js | n | N/ui | l | bouton de lancement sans fil : réponse hors carte, double envoi |
| 858046c | 10-04 | python | n | N/logic | h | résumé de release nourri des titres d'issues au lieu des notes → mauvaise source pour un prompt |
| 886a5f8 | 10-04 | python | n | N/ext | m | Piper lisait « PR » « professeur » |
| 789dc70 | 10-04 | python+bash | n | S | m | `^## ?Guildery review` ratait d'autres titres → même regex en Python, jq et bash, liée au format d'un prompt |
| 8532237 | 10-04 | js | n | N/ui | h | audio haché : chaque morceau rééchantillonné à part |
| 2a03e44 | 10-04 | bash | n | N/logic | m | branche en `land.hold` sautée sans prévenir le gouverneur |
| 4365f08 | 10-04 | python | n | N/ext | h | `yarn install` mourait sur la version de node → chaîne shell dans du Python |
| 7069f9c | 10-04 | js | n | N/ui | m | conversation ouverte en haut sur téléphone |
| 6676729 | 10-04 | python | n | N/logic | m | file stricte : un `make ci` de release attendait un ci-fast entier (politique d'ordonnancement) |
| a287bf2 | 10-04 | python+bash | n | N/ext | m | premier `make ci` mort sur une archive yarn corrompue |
| 4abc3d5 | 10-04 | js | n | N/timing | h | `writeFileSync` dans `onFrame` : vidéo à 15-19 im/s |
| 46b188a | 10-04 | js | n | N/ui | h | `overflow-x:hidden` sur `html,body` : en-tête collant à −1 500 px |
| ed9b613 | 10-04 | js | n | N/ui | m | liens de démos qui fermaient le tiroir |
| edba958 | 10-04 | bash+config | n | N/logic | m | le tick relançait drive/auto à 12 chantiers, charge 18,7 pour 4 cœurs |
| 26d5483 | 10-04 | bash | n | N/logic | l | builds auto prioritaires sur les builds de release (politique) |
| 81b2b99 | 10-04 | python | n | N/config | m | budget du post-mortem atteint deux fois (réglage) |
| 37698a5 | 10-04 | js | n | N/ui | l | le rail défilait vers une carte repliée |
| 30aa3a5 | 10-04 | bash | n | N/process | l | l'atterrissage ne lançait aucun test → porte manquante |
| 59d29b2 | 10-05 | bash | n | N/logic | h | release coupée sans fusion vue comme fusionnée (ancêtre de main) |
| 845287d | 10-05 | bash | n | N/logic | h | `git -C` sur un dossier sans `.git` a détaché le checkout inklyne (`-d` au lieu de `-e .git`) |
| cc4b666 | 10-05 | js | n | N/logic | h | verdict de revue resté actif après de nouveaux commits |
| 99cf48b | 10-05 | js+python,prompt | n | N/logic | l | PR d'écran dans « Pour toi » sans démo (règle nouvelle) |
| 0c7df2a | 10-05 | bash | n | N/logic | m | simple rebase de la tête revue : alerte « au point mort » |
| be6d84f | 10-05 | js | n | N/ui | l | puces de session qui débordaient |
| b20ed09 | 10-06 | js+prompt | n | N/logic | h | PR d'écran dans « Pour toi » pendant que la démo tournait encore |
| 67334bb | 10-06 | prompt | n | N/prompt | h | l'agent de démo a lancé `make qa` : MCP laissé à l'écoute sur 0.0.0.0:8003 |
| ac5b0f3 | 10-06 | js+prompt | n | N/logic | m | file de construction montrant des issues que le drive ne lancerait jamais |
| 7ca9326 | 10-01 | python | n | N/logic | l | filtre d'extension en minuscules, `kind` non : `.MP4` listé comme image (latent) |
