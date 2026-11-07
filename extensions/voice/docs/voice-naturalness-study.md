# Étude : « écouter » plus naturel (Piper réglé contre trois moteurs locaux)

Carte `improve-2026-10-04-d21`. Une étude : ni `bin/voice`, ni la console, ni
`runtime/voice` n'ont été modifiés (le venv et la voix siwis de `runtime/voice`
ont seulement été lus, sans `.pyc` écrit). Banc du 2026-10-04, 16:12–23:19
(heure de Paris), sur l'hôte, **sous charge** : builds, pytest et Chrome
headless d'autres sessions, charge de 8 à 100 pour 4 cœurs (99 à 16:27). Les
temps sont des médianes de 3 passes (Piper, Kokoro) ou de 2 (Kyutai,
Chatterbox), la première passe donnant l'audio. Ce qui est marqué *non mesuré*
n'a pas été mesuré.

**Le banc d'écoute** : `bridge/review/voice-bench.html` et ses 27
`voice-bench-<variante>-<texte>.mp3` (13 Mo, hors git, à plat comme le veut
`bin/serve-demo`). Trois textes, neuf variantes, en aveugle par défaut, une note
de 1 à 5 par lecture, puis « Révéler » et « Copier mon verdict ». Le volume de
chaque fichier est égalisé (−20 dBFS de parole) pour que le plus fort ne gagne
pas à l'oreille. Lecture vérifiée dans Chromium (fetch en blob, puis lecture :
`serve-demo` ne gère pas les requêtes Range).

## Verdict
**Le réglage de Piper et la réécriture par règles sont à prendre quoi qu'il
arrive ; changer de moteur, seulement si l'oreille du Directeur le demande.**
- Piper réglé (P1) et le texte réécrit par règles (P2r) ne coûtent rien : même
  premier son (0,1 à 0,2 s), même VRAM. Sur la réponse 1, le texte dure 30 % de
  moins (59 s au lieu de 83 s) et le WER baisse (0,198 → 0,148, médiane des deux
  réponses).
- **Kokoro (K)** est le seul autre moteur qui tient le budget : premier son
  0,2 s, 1,3 Gio, RTF 0,03, Apache-2.0. Sa seule voix française est siwis : la
  même locutrice qu'aujourd'hui, avec un autre modèle.
- **Kyutai (Y)** est le seul qui lit tout le message d'un seul flux,
  l'intonation suivant d'une phrase à l'autre : c'est le défaut nommé par la
  carte. Mais le premier son arrive en **2,0 s** (1,5 à 2,4) avant même le trajet
  HTTP, avec 4,4 Gio et un RTF de 0,52 sous charge. Il ne tient pas le budget de
  1,6 s.
- **Chatterbox (C)** est écarté : plus lent que le temps réel (RTF 1,9 à 2,5),
  premier son à 5 s, voire 30 s, et des ajouts inventés (« Ah, voici le point »).
- **Réécriture par modèle (P2m)** : le meilleur WER (0,12), mais 11 s
  d'attente sans réflexion, 72 à 226 s avec, et des erreurs de fond (ci-dessous).
  Pas à chaque écoute.

## 1. Banc
### Conditions
- Environnement jetable `/media/jcbianic/FastData/jcbianic/voice-bench-tmp`
  (venv uv par moteur, `UV_CACHE_DIR`, `PIP_CACHE_DIR`, `HF_HOME`, `TORCH_HOME`,
  `TMPDIR` et `XDG_CACHE_HOME` dedans ; 18,2 Go au plus haut), supprimé à 23:19.
  Moteurs lancés hors ligne (`HF_HUB_OFFLINE=1`).
- **Téléchargements un par un, plafonnés à 5 Mo/s** (`curl --limit-rate 5M`,
  ~3,5 Mo/s observés). Les roues pip : résolution par `pip install --dry-run
  --report` (métadonnées seules), puis chaque roue téléchargée par curl et
  installée hors ligne (`uv pip install --offline --no-index --find-links`).
  Les modèles : fichiers Hugging Face par curl, rangés au format du cache du
  hub (`refs/main` → `snapshots/<sha>/`). Une exception, voir l'annexe.
- GPU 2080 Ti, pilote 580. Piper : onnxruntime-gpu 1.26 (le venv de
  `runtime/voice`). Kokoro, Kyutai, Chatterbox : torch 2.6.0 (CUDA 12.4 en
  roues), un venv chacun.
- Garde-fou : arrêt si un autre processus tenait plus de 8 Go de GPU. Jamais
  déclenché.
- **Textes** (`speakable()` copié de `bin/console`, lexique compris) :
  `s`, l'échantillon de la console (70 caractères) ; `r1`, réponse du
  gouverneur du 4 oct. 14:04 (`20261004T140440-governor.md`, 1 191
  caractères : numéros de PR, chemins, `make ci-fast`, un lien) ; `r2`, réponse
  du gouverneur du 4 oct. 13:18 (`20261004T131830-governor.md`, 1 382
  caractères : une liste à puces aux libellés en gras). Aucune donnée
  personnelle.
- **Mesures.** Premier son : délai, dans le processus, entre la demande et le
  premier morceau d'audio prêt, modèle chargé et chauffé. Le ttfb de la console
  (1,61 s aujourd'hui) y ajoute le worker et HTTP. RTF : temps de calcul /
  durée de l'audio. VRAM : mémoire GPU du processus (nvidia-smi, relevée toutes
  les 0,25 s, crête). WER : aller-retour par Whisper large-v3-turbo avec les
  réglages de `bin/voice` (beam 5, `fr`, invite de jargon, VAD), plus
  `condition_on_previous_text=False` : sans cela, Whisper a répété neuf fois la
  dernière phrase de P1c-r1 (WER 0,84), faute de Whisper et non de la voix.
  « Brut » : la règle de l'étude vocale (« 10 » ≠ « dix ») ; « normalisé » :
  nombres écrits en lettres des deux côtés (num2words).
  Pauses et sauts de volume : silences de 150 ms ou plus (sous −30 dB du niveau
  médian de parole), niveau de chaque passage parlé d'au moins 0,5 s, écart
  entre deux passages voisins.

### Variantes
| | moteur, réglage | texte |
|---|---|---|
| P0 | Piper siwis, valeurs de la voix (length 1, noise 0,667, noise_w 0,8), phrases bout à bout comme `speak-serve` | speakable |
| P1a | Piper, length_scale 1,08 ; bords de phrase coupés (−40 dBFS, 20 ms gardés), 0,35 s fixes entre les phrases | speakable |
| P1b | P1a, noise_scale 0,5, noise_w 0,6 (un cran au-dessous) | speakable |
| P1c | P1a, noise_scale 0,8, noise_w 1,0 (un cran au-dessus) | speakable |
| P2r | P1a | réécrit par règles |
| P2m | P1a | réécrit par Claude Haiku 4.5 |
| K | Kokoro-82M 0.9.4, voix `ff_siwis`, une phrase à la fois, 0,35 s entre les phrases | speakable |
| Y | Kyutai TTS 1.6B en_fr (moshi 0.2.13), **fp16**, 32 codebooks, cfg 2, voix `unmute-prod-website/developpeuse-3` (CC0), tout le texte d'un seul flux | speakable |
| C | Chatterbox Multilingual 0.1.7 (`t3_mtl23ls_v2`), `fr`, voix clonée sur le même `developpeuse-3.wav`, une phrase (≤ 250 caractères) à la fois, 0,35 s entre les phrases | speakable |

Kyutai en bf16 (son réglage par défaut) a aussi été mesuré : le 2080 Ti n'a pas
de bf16 natif, et c'est plus lent (RTF 0,71 à 0,73, premier son 2,6 à 2,9 s) et
moins juste (WER 0,275 / 0,156). La page fait entendre la version fp16.

### Résultats (GPU, médianes des réponses r1 et r2)
| | premier son | RTF | VRAM crête | chargement | WER brut / normalisé (r1 ; r2) | pause médiane | saut de volume médian (max) |
|---|---|---|---|---|---|---|---|
| P0 | 0,12 s (0,05–0,18) | 0,013 | 2,2 Gio | 4,6 s | 0,240 ; 0,156 / 0,173 ; 0,111 | 0,25 s | 1,25 dB (4,9) |
| P1a | 0,15 s | 0,017 | 2,2 Gio | idem | 0,221 ; 0,152 / 0,159 ; 0,101 | 0,30 s | 1,2 dB (4,2) |
| P1b | 0,14 s | 0,019 | 2,2 Gio | idem | 0,162 ; 0,181 / 0,127 ; 0,121 | 0,27 s | 1,4 dB (5,3) |
| P1c | 0,23 s | 0,029 | 2,2 Gio | idem | 0,216 ; 0,181 / 0,155 ; 0,125 | 0,32 s | 1,1 dB (4,2) |
| P2r | 0,22 s | 0,042 | 2,2 Gio | idem | 0,196 ; 0,100 / 0,209 ; 0,065 | 0,32 s | 1,0 dB (4,6) |
| P2m | 0,15 s (+11 à 226 s de réécriture) | 0,024 | 2,2 Gio | idem | 0,119 ; 0,122 / 0,083 ; 0,091 | 0,33 s | 1,35 dB (5,3) |
| K | 0,21 s (0,09–0,33) | 0,027 | 1,3 Gio | 8,9 s | 0,225 ; 0,137 / 0,155 ; 0,091 | 0,31 s | 1,25 dB (3,4) |
| Y | **1,96 s** (1,51–2,40) | 0,52 | 4,4 Gio | 52 s | 0,216 ; 0,130 / 0,201 ; 0,098 | 0,35 s | 0,8 dB (4,7) |
| C | **17 s** (4,6–29,8) | 2,15 | 4,8 Gio | 32 s | 0,299 ; 0,215 / 0,307 ; 0,182 | 0,36 s | 1,5 dB (**19,2**) |

- L'échantillon `s` : WER 0 partout sauf C (0,143 : « guilderie », et un « Ah »
  ajouté). Premier son sur `s` : Piper 0,09 à 0,22 s, K 0,13 s, Y 2,2 s, C 5,0 s.
- **Le WER de Piper aujourd'hui est plus haut que dans l'étude vocale** (0,16 à
  0,24 contre 0,11 à 0,13) : ces deux réponses sont pleines de numéros, de
  versions et de jargon anglais. La cible de la carte (≤ 0,13) se lit donc ici
  par rapport à P0 : P2m (0,12), P2r (0,15), P1b (0,17), Y (0,17), K (0,18),
  P1a (0,19), P0 (0,20), P1c (0,20), C (0,26), médianes brutes.
- Les numéros pèsent lourd : P2r dit « 21 72 » pour #2172 ; Whisper l'écrit
  « 2172 », d'où son WER normalisé plus haut que le brut sur r1 (0,209).
- VRAM de Piper : 434 Mio sur le premier texte court, puis 2,2 Gio dès la
  première réponse longue (l'arène CUDA d'onnxruntime grandit et ne rend rien).
  Avec Whisper résident (2,3 Gio, d6) : P 4,5 Gio, K 3,6, Y 6,7, C 7,1 *(somme,
  pas une mesure simultanée)* ; tout passe sous le garde-fou de 8 Go, Y et C de
  peu.
- Premier son vu de la console *(estimation : ttfb d'aujourd'hui 1,61 s, moins
  ~0,15 s de Piper, plus le premier son du moteur)* : K ~1,7 s, Y ~3,4 s, C ~5 s
  et plus.
- Rythme : couper les bords et poser 0,35 s fixes fait passer la pause médiane
  de 0,25 à 0,30–0,36 s. Les pauses internes (virgules) restent celles du
  modèle. Y a les pauses les plus variées (p90 0,48 à 0,54 s) et les sauts de
  volume les plus faibles (0,6 à 1,0 dB) : c'est ce qu'on attend d'un flux
  continu. C a une phrase à 19 dB de ses voisines sur r1.
- Durées : P0 83 et 86 s ; P1 +1 à +9 % ; P2r 59 et 83 s ; P2m 104 et 100 s (le
  modèle allonge) ; K 83 et 86 s ; Y 73 et 83 s (plus rapide) ; C 95 et 97 s.
- **Sur CPU, pour info** (sous charge 17 à 100) : Piper P0, RTF 0,21 à 0,25,
  premier son 0,25 à 3,7 s ; Kokoro, RTF 7 à 10, premier son 19 à 57 s (torch
  disputé aux builds) : Kokoro n'a pas de repli CPU utilisable sur cet hôte.

### Réécriture pour l'oral
**Par règles** (P2r : une copie de `speakable` précédée de 14 substitutions,
~25 lignes) : parenthèses retirées (imbriquées comprises), stats de diff
`+185/−108` et hashes de commit retirés, `release/1.4.0` → « 1 4 0 »,
`14:43` → « 14 h 43 », `f24` → « le constat 24 », `make ci` → « CI », les
puces « **Libellé** : … » dites « Libellé, … ». r1 passe de 1 191 à 839
caractères, r2 de 1 382 à 1 252. Les numéros de ticket sont **lus par paires**
(« 21 72 ») au lieu d'être retirés comme le proposait la carte : retirés, les
phrases perdaient leur sujet (« #2172 est prête » → « est prête »). Limites
entendues dans le texte : « le CI complet » (genre), « G O/N O-G O » avant une
règle dédiée, des libellés restés secs (« Revue, round 4 prête »).

**Par modèle** (P2m : `claude -p --model haiku`, sans outils, sans contexte de
projet, sans session gardée ; consigne de 8 lignes : garder les faits, retirer
numéros, identifiants, chemins, parenthèses, lier les listes) :

| | entrée | sortie | coût | attente |
|---|---|---|---|---|
| avec réflexion (défaut de Claude Code), r1 | 1 077 tokens | 8 140 | 0,042 $ | 72 s |
| avec réflexion, r2 | 1 136 | 8 886 | 0,046 $ | 226 s |
| sans réflexion (`MAX_THINKING_TOKENS=0`), r1 | 1 047 | 590 | 0,0040 $ | 10,8 s |
| sans réflexion, r2 | 1 106 | 519 | 0,0037 $ | 10,7 s |

- La page fait entendre la version avec réflexion, la meilleure. Elle se trompe
  pourtant : « paramètre dr en provenance de la source » (inventé pour `/s/`),
  « un G O ou un N O N-G O ».
- Sans réflexion, c'est pire : les numéros restent, dits en entier (« deux mille
  cent soixante-douze ») ; les PR deviennent des « issues » ; `release/1.4.0`
  devient « release un trois douze zéro », une **erreur de fait**.
- Coût : ~0,004 $ et 11 s par message écouté sans réflexion, 0,04 $ et 1 à
  4 min avec. Les 11 s s'ajoutent au premier son, qui doit rester sous 1,6 s :
  **pas à chaque écoute.** Variante non mesurée : écrire la version orale une
  fois, quand le message est écrit (le modèle qui répond la produit à côté),
  pour les tokens de sortie de cette version seulement (~500 par message).

### Encombrement (sur FastData, supprimé)
| | modèle | venv | licence |
|---|---|---|---|
| Piper (P0 à P2) | voix siwis 61 Mo | celui de `runtime/voice` (3,5 Go, partagé avec Whisper) | piper-tts GPL-3.0, voix CC-BY-4.0 |
| Kokoro | 313 Mo (`kokoro-v1_0.pth` + `ff_siwis.pt`) | 5,6 Go (torch + CUDA) | Apache-2.0 ; phonèmes espeak-ng |
| Kyutai | 3,8 Go (`dsm_tts_1e68beda@240`, Mimi, tokenizer) + voix 1,5 Mo | 5,5 Go | poids CC-BY-4.0, moshi MIT, voix CC0 |
| Chatterbox | 3,0 Go (`t3_mtl23ls_v2`, `s3gen.pt`, `ve.pt`) | 5,9 Go | MIT ; filigrane Perth inaudible ajouté à chaque sortie |

Les trois venv torch partagent ~4,3 Go de roues (torch 2.6.0, CUDA 12.4) : un
moteur torch dans `runtime/voice` y ajouterait ~5,5 Go plus son modèle.

### Hypothèse vérifiée
Le catalogue Piper (`rhasspy/piper-voices`, `voices.json` du 2026-10-04) n'a
**aucune voix française « high »** : fr_FR gilles-low, mls-medium (125
locuteurs), mls_1840-low, siwis-low, siwis-medium, tom-medium, upmc-medium.
Il a 14 voix « high », dans d'autres langues. siwis-medium est un fine-tuning de
la voix anglaise lessac.

## 2. Classement
Avant l'oreille du Directeur, sur les chiffres :
1. **P2r + P1** (Piper réglé, texte par règles). Aucun coût, WER en baisse, une
   réponse 30 % plus courte. Ce que les chiffres ne disent pas : si P1a, P1b ou
   P1c sonne le mieux.
2. **K** (Kokoro). Dans le budget (premier son, VRAM, WER au niveau de P1a) ;
   un modèle plus récent, mais la même voix siwis et aucun repli CPU.
3. **Y** (Kyutai). Le plus susceptible d'être jugé naturel (un seul flux, des
   pauses et des niveaux suivis) et le plus juste des moteurs, mais ~3,4 s de
   premier son vu de la console, 4,4 Gio, RTF 0,52 sous charge : il ne tient le
   temps réel qu'avec une marge de 2.
4. **P2m** (réécriture par modèle). Le meilleur WER, mais l'attente, le coût par
   écoute et les erreurs de fait l'écartent tel quel.
5. **C** (Chatterbox). Écarté : plus lent que le temps réel, ajouts inventés.

## 3. Carte suivante
Le Directeur écoute `voice-bench.html` et colle son verdict ; la carte dépend
de ce qu'il préfère :
- **S, s'il préfère une variante P** : `bin/voice speak-serve` passe un
  `SynthesisConfig` (length_scale 1,08, le noise de la variante choisie), coupe
  les bords de chaque phrase et pose 0,35 s entre elles (~15 lignes) ;
  `bin/console speakable` reçoit les règles orales de P2r (~25 lignes, numéros
  par paires) ; le WER aller-retour est relevé avant et après.
- **M, s'il préfère K** : `bin/voice setup` installe kokoro et torch (+5,9 Go
  sur FastData) ; `speak-serve` apprend un second moteur, avec Piper en repli
  CPU ; la page ajoute Kokoro au choix de voix.
- **M+, s'il préfère Y** : la même chose avec moshi (+9,3 Go), une lecture
  vraiment en flux dans `speak-serve` (images Mimi décodées à la volée), le
  chauffage à l'avance (52 s de chargement) et 4,4 Gio tenus tant que le worker
  vit. Le premier son de la console (~3,4 s *estimé*) ne tient pas la cible de
  1,6 s : il faudrait l'accepter.
- Pas de carte pour la réécriture par modèle à l'écoute. La version orale
  écrite avec le message est une idée à chiffrer à part.

## Annexe : traces du banc
- `df /` avant (16:12) : 90 018 349 056 o utilisés, 10 273 587 200 o libres
  (90 %). Après suppression (23:19) : 90 068 688 896 o, 10 223 247 360 o (90 %),
  soit +50 Mo, en dehors du banc sauf ce qui suit. `~/.cache/pip` inchangé à
  l'octet (34 004 025 o) ; `~/.cache/uv` vide, avant et après ;
  `~/.cache/huggingface`, `~/.cache/torch`, `~/.pkuseg` absents.
  `~/.nv/ComputeCache` : deux entrées de 28 Ko et l'index écrits à 16:37 par le
  passage Kokoro sur GPU (cache JIT CUDA du pilote, partagé : laissé tel quel).
- **Écart à la consigne.** À 22:54, le premier lancement de Chatterbox a importé
  spacy-pkuseg (segmentation du chinois), qui a téléchargé
  `spacy_ontonotes.zip` (35 Mo) **sans plafond**, depuis GitHub, dans
  `~/.pkuseg` (95 Mo une fois extrait, sur `/`). Supprimé dans la minute ; le
  passage suivant a neutralisé ce module, qui ne sert pas au français, et a
  lancé Chatterbox avec `HOME` sur FastData.
- FastData : 273,3 Go utilisés avant, 296,3 Go après la suppression du dossier
  du banc (18,2 Go). Les +23 Go viennent d'autres processus. Le banc laisse
  13 Mo de mp3 et la page dans `bridge/review/`.
- `nvidia-smi` avant : 36 Mio, aucun processus de calcul. Après : 270 Mio, un
  processus de 232 Mio (pid 2396842, pas le banc ; un worker de la console
  *[inférence]*).
- Aucun port ouvert ni écouté : le banc a été vérifié dans Chromium en
  interceptant les requêtes d'une origine fictive, sans serveur. `bin/serve-demo`
  n'a pas été lancé.
- Interruption : la session a été coupée après 17:10 pendant le passage Kyutai
  fp16 (« Command aborted », rien en cours ni sur le GPU ensuite) ; reprise à
  22:49 à la demande du Directeur, à partir du même passage.
