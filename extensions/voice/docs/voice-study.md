# Étude : interface vocale locale (STT + TTS sur l'hôte)

Carte `improve-2026-10-03-d30`, idée du Directeur. Une étude, rien de construit :
aucun service installé, la console n'a pas été touchée. Banc du 2026-10-03,
16:03–16:35 (heure de Paris), sur l'hôte, **pendant un build** (session builder
inklyne #2073 active, charge 8 à 12 pour 4 cœurs). Tout ce qui est marqué
*non mesuré* n'a pas été mesuré ici.

## Verdict
**Go, en trois cartes : HTTPS d'abord, voix entrante ensuite, voix sortante en
dernier.** Le GPU, inutilisé par les builds, transcrit une minute de parole
française en **3,1 à 3,5 s** (large-v3-turbo, modèle chargé) ou **7,8 s** en
partant de zéro (processus lancé à la demande), avec **2,3 Gio de VRAM** sur 11.
Sur le CPU de l'hôte, c'est **48 à 78 s par minute** : à écarter. La synthèse
Piper d'une réponse de 1 500 caractères prend 11 à 21 s sur CPU, la première
phrase sort en 0,2 s. Le streaming temps réel (architecture B) ne vaut pas son
coût tant qu'un tour d'agent dure des minutes.

## 1. Banc
### Conditions
- Environnement jetable `/media/jcbianic/FastData/jcbianic/voice-study-tmp`
  (venv uv, `PIP_CACHE_DIR`, `UV_CACHE_DIR`, `HF_HOME`, `TMPDIR`,
  `XDG_CACHE_HOME` dedans), supprimé à 16:35. faster-whisper 1.2.1
  (CTranslate2 4.8.2, cuBLAS 12.9 et cuDNN 9 en wheels pip, sans toolkit CUDA),
  piper-tts 1.8.0 (onnxruntime 1.30, CPU). PyAV 19 est incompatible avec
  faster-whisper 1.2.1 (`av.open(metadata_errors=…)`) : figer `av<16`.
- GPU : float16, beam 5, `language="fr"`. CPU : int8, 4 threads demandés.
- Enregistrements : **aucune voix humaine enregistrée ici.** Trois textes neutres
  rédigés pour l'occasion (dictée d'une réponse au grill, jargon Guildery),
  lus par Piper (voix `siwis` féminine et `tom` masculine), étirés à ~10, 30 et
  60 s (débit de dictée), bruit blanc à 20 dB de SNR, encodés en webm/opus
  32 kbit/s comme un envoi de navigateur. Plus une voix humaine du domaine
  public : *Le Dormeur du val* lu pour LibriVox (77 s, mp3 64 kbit/s).
- Justesse : WER/CER après minuscules et ponctuation retirée. Les nombres
  comptent comme des erreurs (« dix » contre « 10 »), ce qui gonfle surtout le
  clip de 10 s. « Jargon » = termes Guildery retrouvés (grill, tick, AIOps,
  inklyne, worktree, builder, board, HTTPS, pull request, release, rebase,
  main, stack, gouverneur, console, tokens), 56 occurrences sur les 6 clips.
- Garde-fou : arrêt si un autre processus prenait plus de 8 Go de GPU. Jamais
  déclenché : aucun autre processus de calcul sur le GPU pendant le banc.

### Transcription sur GPU (modèle chargé, secondes de calcul)
| modèle | VRAM crête | ~10 s (siwis / tom) | ~30 s | ~60 s | LibriVox 77 s |
|---|---|---|---|---|---|
| small | 874–906 Mio | 0,53 / 0,55 | 2,01 / 2,45 | 5,26 / 5,62 | 2,6 |
| medium | 2 218–2 314 Mio | 1,10 / 0,72 | 3,22 / 2,98 | 7,75 / 5,93 | 3,2 |
| large-v3-turbo | 2 250–2 314 Mio | 0,41 / 0,50 | 1,05 / 1,48 | 3,10 / 3,47 | 2,7 |

- Premier appel après chargement (initialisation CUDA), clip de 10 s : small
  1,54 s, medium 1,79 s, turbo 0,94 s.
- Chargement du modèle depuis le disque : small 1,3–2,6 s, medium 1,9–4,5 s,
  turbo 2,0–3,6 s (selon le cache de pages).
- **À froid, processus complet** (import, CUDA, chargement, transcription) sur
  le clip de 56,5 s : turbo **7,8 s** (dont 3,6 s de transcription), small
  9,6 s. RAM hôte du processus turbo : 1,8 Go.
- CPU consommé par la voie GPU : 21 s de CPU (user + sys) pour un processus de
  17,8 s qui a chargé turbo et transcrit 330 s d'audio, soit ~1,2 cœur pendant
  quelques secondes par message.

### Justesse (WER ; plus bas = mieux)
| modèle | ~10 s (siwis / tom) | ~30 s | ~60 s | LibriVox (poème seul) | jargon |
|---|---|---|---|---|---|
| small | 0,26 / 0,22 | 0,21 / 0,28 | 0,11 / 0,11 | 0,12 | 32/56 |
| medium | 0,26 / 0,26 | 0,14 / 0,25 | 0,08 / 0,12 | 0,068 | 28/56 |
| large-v3-turbo | 0,22 / 0,30 | 0,07 / 0,14 | 0,07 / 0,08 | **0,034** (CER 0,006) | 36/56 |
| small + vocabulaire | 0,22 / 0,09 | 0,06 / 0,28 | 0,05 / 0,08 | non mesuré | 44/56 |
| turbo + vocabulaire | 0,17 / 0,17 | 0,06 / 0,20 | 0,07 / 0,05 | non mesuré | **48/56** |

- « + vocabulaire » : `initial_prompt` d'une ligne listant le jargon Guildery.
  Gratuit en temps (turbo 3,64 s contre 3,10–3,63 s sur 60 s) et décisif sur
  les noms propres : turbo passe de 9 à 13 termes sur 14 sur la dictée de 60 s.
- Erreurs typiques, toutes sur des mots anglais prononcés par une voix de
  synthèse française : « AIOps » → « irai au », « tick » → « tip », « inklyne »
  → « Incline », « builder » → « buildé ». Sur la voix humaine LibriVox, turbo
  ne fait qu'une poignée d'erreurs (« lui » pour « luit », « petit aval »).
- Limite : voix de synthèse propres et une lecture de poésie studio. Une dictée
  spontanée du Directeur au micro du téléphone (hésitations, reprises, bruit
  réel) est **non mesurée** ; le WER y sera différent.

### Transcription sur CPU (int8, sous charge 9 à 12)
| modèle | chargement | ~10 s | ~60 s | RTF 60 s | RAM |
|---|---|---|---|---|---|
| small | 6,7 s | 7,2 s | 38,1 s | 0,68 | 0,9 Go |
| medium | 9,4 s | 18,7 s | 78,2 s | 1,38 | 2,3 Go |
| large-v3-turbo | 9,2 s | 19,6 s | 48,1 s | 0,85 | 2,0 Go |

Le processus n'a obtenu que 0,85 à 1,2 cœur sur les 4 demandés : le CPU est
pris par les builds, et la transcription le leur reprendrait. Pas sur CPU.

### Synthèse Piper (CPU, réponse de 1 528 caractères, charge 11 à 12)
| voix | chargement | 1re phrase | totale | audio | RTF | opus 32k / wav |
|---|---|---|---|---|---|---|
| fr_FR-siwis-medium | 3,1 s | 0,19 s | 11,6 s | 81 s | 0,14 | 344 Ko / 3,5 Mo |
| fr_FR-upmc-medium | 2,3 s | 0,13 s | 11,4 s | 83 s | 0,14 | 354 Ko / 3,6 Mo |
| fr_FR-tom-medium | 3,1 s | 0,25 s | 20,9 s | 89 s | 0,24 | 374 Ko / 7,6 Mo |

- Intelligibilité (aller-retour : l'audio Piper retranscrit par turbo) : WER
  0,13 (siwis), 0,11 (tom), 0,11 (upmc). Les fautes portent sur le jargon
  anglais (« worktree » → « work-team »), que Piper prononce à la française.
- **Qualité perçue : non mesurée** (personne n'a écouté). Le Directeur choisit
  la voix à l'écoute, première étape de la carte « voix sortante ».
- Piper sur GPU (onnxruntime-gpu) : non mesuré.
- Taille d'une voix : 63 à 77 Mo.

### Encombrement (tout sur FastData)
venv 2,7 Go (dont 2,2 Go de bibliothèques CUDA en wheels), modèle turbo
1,6 Go (medium 1,5 Go, small 0,46 Go), une voix Piper ~65 Mo : ~4,4 Go pour
turbo + une voix.

## 2. Architectures
### A. Message vocal (recommandée)
1. Dans le compositeur, un bouton micro : `MediaRecorder` enregistre en
   `audio/webm;codecs=opus` (Chrome et Firefox l'ont choisi, ci-dessous).
2. Envoi à un **nouveau point d'entrée** `POST /api/transcribe`, pas à
   `/api/upload` : une pièce jointe est gardée dans
   `bridge/inbox/attachments/` jusqu'à la purge de `bin/compact`, or l'audio
   ne doit jamais être conservé. L'audio reste en mémoire (ou un fichier
   temporaire effacé aussitôt) le temps de la transcription.
3. Le texte revient **dans le brouillon**, pas directement en message : le
   Directeur relit et corrige (les noms propres restent le point faible), puis
   envoie par le `/api/message` existant. Rien ne change en aval.
4. Réponse : un bouton « écouter » sur un message de la Guildery ; la console
   fait synthétiser le texte par Piper et sert l'audio, sans le garder. 11 à
   21 s pour 1 500 caractères en fichier entier ; en l'envoyant phrase par
   phrase (réponse HTTP en morceaux), le premier son part 0,13 à 0,25 s après
   le chargement de la voix (2,3 à 3,1 s).

Où tourne le modèle : **pas dans le processus de la console** (python système,
http.server ; y charger CUDA lui ajouterait 1,8 Go de RAM, 2,3 Gio de VRAM à
demeure et un risque de plantage). Un script `bin/voice` dans son propre venv
sur FastData, lancé à la demande par la console : 7,8 s mesurés pour 56 s de
parole à froid, ~4,2 s de surcoût fixe (déduit : 7,8 s − 3,6 s de
transcription), donc ~5 s pour un message de 10 s *(estimation)*. Un service
résident qui garderait le modèle chargé ramènerait la minute à 3,5 s, au prix
de 2,3 Gio de VRAM tenus en permanence et d'une unité systemd de plus : à
envisager seulement si l'usage le justifie.

Taille d'envoi : 2 s enregistrées pèsent 24 Ko (Chrome) à 31 Ko (Firefox),
soit ~0,7 à 0,9 Mo par minute *(mesuré avec le micro factice des navigateurs,
une voix réelle peut différer)* ; à 32 kbit/s, 60 s font 238 Ko.

### B. Streaming (écartée)
WebSocket ou WebRTC avec transcription partielle en direct. Techniquement
faisable sur ce GPU (turbo traite une fenêtre de 10 à 30 s en 0,4 à 1,5 s),
mais : `http.server` ne parle pas WebSocket, il faudrait un second serveur
asynchrone (websockets/aiohttp, ou aiortc pour WebRTC) et un nouveau service ;
le modèle devrait rester chargé (2,3 Gio à demeure) et redécoder en boucle
pendant toute la parole. Le gain : voir le texte se former, et économiser
~3,5 s par minute dictée, face à un tour d'agent de plusieurs minutes. Non.

## 3. HTTPS de la console
Testé sur des ports à part (18943, 18944, 18980), liés à 192.168.1.188, avec
la même classe de serveur que `bin/console` (`ThreadingMixIn` +
`http.server.HTTPServer`) et `ssl.SSLContext.wrap_socket` : aucune règle de
pare-feu ouverte (ufw actif), port 8905 jamais touché. Navigateurs du poste en
mode headless, profils jetables, micro factice et permission accordée
d'office ; installer l'autorité dans `~/.pki/nssdb` était hors du périmètre,
la confiance est donc émulée (Chrome `--ignore-certificate-errors-spki-list`
sur la clé du certificat ; Firefox par une exception `cert_override.txt` du
profil jetable).

| origine | Chrome 143 | Firefox 156 |
|---|---|---|
| `http://192.168.1.188` (comme aujourd'hui) | contexte non sécurisé, `navigator.mediaDevices` absent : **pas de micro** | idem |
| `https`, certificat signé par l'autorité locale, autorité de confiance | sécurisé, micro OK, `audio/webm;codecs=opus`, cookie `Secure` renvoyé | non mesuré (pas de `certutil` ; même règle que ci-dessous) |
| `https` auto-signé, exception acceptée à la main | sécurisé, micro OK | sécurisé, micro OK |
| `https`, certificat inconnu, sans exception | page bloquée | page bloquée |

- Coût TLS mesuré (curl, 3 fois) : poignée de main 6 à 11 ms, requête complète
  11 à 13 ms contre 3 à 6 ms en HTTP clair ; TLS 1.3, AES-256-GCM.
- Génération autorité + certificat + auto-signé : 0,28 s (openssl). Autorité
  P-256 de 10 ans ; certificat serveur de 397 jours (sous la limite de 398
  jours des navigateurs) au nom de `192.168.1.188`, `jcbianic-ubuntu`,
  `jcbianic-ubuntu.local`, `localhost` ; vérifié par curl en IP et en `.local`.
- **Renouvellement.** Autorité locale : installée une fois par appareil, puis
  un nouveau certificat serveur par an, sans rien toucher côté clients (une
  commande + redémarrage de la console). Auto-signé : à chaque renouvellement,
  chaque appareil doit réaccepter (l'exception de Firefox est liée à
  l'empreinte). Autorité locale, donc.
- **Téléphone : non mesuré.** Il faudrait ouvrir un port au réseau ou toucher
  au 8905, exclus ici. C'est le premier critère d'acceptation de la carte
  HTTPS (installer l'autorité sur le téléphone, ouvrir le micro). Variantes
  connues, non vérifiées ici : Android installe une autorité utilisateur par
  les réglages de sécurité ; iOS demande en plus d'activer la confiance dans
  « Réglages des certificats ».
- Alternative sans TLS pour le poste seul : un tunnel `ssh -L` vers
  `localhost:8905`, `localhost` étant un contexte sécurisé. Non mesuré (le
  test `localhost` du banc a visé un port vide) ; n'aide pas le téléphone.

Effets sur l'existant (`bin/console`) :
- Cookie de session (l. 3135 et 3150) : ajouter `Secure` quand TLS est actif.
- Liens `http://` : `console url` (l. 3312) et le message de démarrage
  (l. 3319) passent en `https://`. Le lien du portail des stacks (l. 2165,
  port 8903) reste en `http://` : c'est une navigation vers un autre port, pas
  une ressource chargée par la page, donc pas de contenu mixte. Aucune URL
  `http://` dans `bridge/console/*`.
- **Ne jamais envoyer `Strict-Transport-Security`** : sur un nom d'hôte
  (`.local`), il forcerait HTTPS sur tous les ports de la machine et casserait
  le portail (8903), les stacks (3201–3203) et la revue (8902), qui restent
  en HTTP. (Les navigateurs ignorent HSTS sur une adresse IP, RFC 6797 §8.1.)
- TLS sur le même port 8905 casse les favoris `http://` : soit l'annoncer,
  soit répondre aux requêtes en clair par une redirection (lire le premier
  octet : 0x16 = poignée de main TLS) — quelques lignes.
- Rien à changer dans l'unité systemd ni au pare-feu (même port).

## 4. Contraintes
- **GPU et builds.** Les builds n'utilisent pas le GPU (docker sans runtime
  nvidia ; seuls Xorg et gnome-shell y figurent, 35 Mio avant et après le
  banc). La voix y prend au plus 2,3 Gio sur 11 et quelques secondes par
  message ; elle doit renoncer (message clair au Directeur) si un autre
  processus tient plus de 8 Go, comme le banc. Côté CPU, ~1,2 cœur quelques
  secondes pour la transcription ; Piper occupe le CPU 11 à 21 s par réponse
  écoutée (durée mesurée, pas le temps CPU).
- **Confidentialité.** Audio jamais conservé : en mémoire ou en fichier
  temporaire effacé dans la foulée, jamais dans `bridge/inbox/attachments/`,
  jamais dans un journal, pas de contenu dans le log UX (comme pour ce qu'il
  tape). La transcription devient le texte du message, relu et envoyé par lui :
  même statut qu'un message tapé. Aucun tiers : modèles téléchargés une fois
  depuis Hugging Face puis utilisés hors ligne (`HF_HUB_OFFLINE=1`).
- **Disque.** venv, caches et modèles sur FastData (~4,4 Go), rien sous `~`
  ni sur `/` (disque à 95–96 %).

## 5. Cartes proposées (dans l'ordre)
Tailles en lignes : estimations, pas des mesures.
1. **HTTPS de la console** (S). `guildery.conf` : `CONSOLE_TLS_CERT`,
   `CONSOLE_TLS_KEY` (vides = HTTP comme aujourd'hui). `bin/console` : ~20
   lignes (contexte TLS, cookie `Secure`, `https://` dans `url` et au
   démarrage, redirection des requêtes en clair). Un script de ~30 lignes
   (`bin/console tls` ou `bin/tls`) qui crée l'autorité et renouvelle le
   certificat serveur. Une notice d'installation de l'autorité (poste,
   Android, iOS). Acceptation : le Directeur ouvre la console en HTTPS sur le
   poste et le téléphone, et une page de test y ouvre le micro.
2. **Voix entrante** (M). `bin/voice` (~80 lignes) : venv et modèles sur
   FastData, faster-whisper large-v3-turbo sur GPU, `av<16`, vocabulaire en
   `initial_prompt`, refus si le GPU est pris. `bin/console` : `POST
   /api/transcribe` (~40 lignes : plafond de taille et de durée, audio en
   mémoire, appel de `bin/voice`, texte renvoyé). `bridge/console/index.html` :
   bouton micro dans le compositeur (~60 lignes : MediaRecorder, état
   « transcription… », texte versé dans le brouillon). Acceptation : une
   dictée réelle d'une minute du Directeur, transcrite en moins de 10 s, avec
   son WER relevé (la mesure qui manque à cette étude).
3. **Voix sortante** (S/M). `bin/voice speak` (Piper, voix choisie par le
   Directeur à l'écoute de siwis, upmc, tom) ; `GET /api/speak?id=<message>`
   dans `bin/console`, audio envoyé phrase par phrase, rien gardé ; bouton
   « écouter » sur les messages de la Guildery dans `index.html`.

Écartés : le streaming (B), les vocaux Discord (Directeur, 2026-10-03), la
transcription sur CPU.

## Annexe : traces du banc
- `df /` avant : 95 098 404 864 o utilisés, 5 193 531 392 o libres (95 %).
  Après suppression du dossier : 95 390 048 256 o, 4 901 888 000 o (96 %),
  soit +292 Mo. Rien de cela ne vient du banc : les fichiers de plus de 5 Mo
  modifiés pendant la fenêtre sont `/var/log/syslog`, les journaux systemd,
  des profils de navigateur d'autres sessions d'agent sous `~/.omp`, le cache
  gnome-software ; plus des fichiers temporaires d'un build (`/tmp/yarn--…`).
  `~/.cache/huggingface`, `~/.cache/whisper`, `~/.local/share/piper` :
  absents. `~/.cache/pip` inchangé à l'octet (34 004 025 o). `~/.cache/uv` :
  +4 392 o, deux entrées `interpreter-v4` écrites à 16:14 et 16:22 par
  d'autres processus uv (celles du banc écrivaient sur FastData ; deux entrées
  semblables datent de 15:39 et 15:45, avant le banc). Lancer le Firefox
  système (snap) a fait rafraîchir par snapd quelques fichiers de
  configuration dans `~/snap/firefox/8969` (dossier existant depuis le
  2026-09-24, 96 Ko) ; `~/.pki/nssdb` et le profil Chrome intacts.
- `nvidia-smi` avant : 35 Mio / 11 264 Mio, aucun processus de calcul. Après :
  35 Mio, 0 %, aucun processus de calcul.
- Serveurs de test arrêtés, dossier jetable supprimé (venv, caches, modèles,
  audio, certificats de test, profils de navigateur).
