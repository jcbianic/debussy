# Traçabilité de la page

Chaque phrase de la page (`site/src/`, EN dans le HTML, FR dans `site/src/fr.json`) et sa source dans le produit. Le texte FR
traduit le texte EN : le statut vaut pour les deux langues, sauf mention.

**État** : carte 416 pour les deux boutons du héros, le prompt à embranchement et l'étape « Or run an existing instance » (n° 6, 6 ter, 41 bis, 41 ter, 46, 47, 48, 55, 55 bis, 56, 59, 59 bis) ; carte 386 pour le héros et les cinq piliers (n° 1, 2, 3, 8, 9, 71 à 76) ; carte 327 pour la vidéo du héros (section « La vidéo de la console ») ; sinon carte 324, branche `card-324` (depuis `next`, `4b112b7b9`). Page reprise de `debussy-site` (carte 252) et des cartes 288, 324 et 337 ; les phrases
inchangées gardent la vérification faite alors, les phrases nouvelles ou modifiées sont vérifiées sur cette branche. Les phrases du prompt
d'installation et de son bloc (n° 45 à 61, 43 mis à jour, carte 337) sont lues dans `install.sh`, `core/cli/debussy_cli/instance.py` et `preflight.py` ; rien n'en est vu dans
un agent lancé (essai réel : ticket T2). Hors de la section Prise en main (qui dit ce que l'essai de la carte 324 a vu), rien n'est vu dans une console lancée : tout est lu dans le code, le README,
les ADR, le glossaire et les fichiers de langue de la console.

Statuts : **tenue** (une source du produit dit la même chose) · **à vérifier** (source partielle, ou vraie seulement après un préalable) ·
**sans objet** (texte d'interface qui n'affirme rien).

Sigles : `README` = README.md de la racine ; `Gloss.` = docs/GLOSSARY.md ; `ADR n` = docs/adr/n-*.md ; `locales <couche>` =
core/console/layers/<couche>/i18n/locales/{en,fr}.json.

## Préalables qui conditionnent des statuts

- **P1. Licence.** `LICENSE` (Apache-2.0) est versé avec cette carte. Toute mention « Apache-2.0 » / « open source » est **tenue une fois
  la branche fusionnée**.
- **P2. Dépôt public.** Les liens vers `github.com/jcbianic/debussy` et la commande d'installation sans jeton ne mènent quelque part
  qu'une fois le dépôt public.
- **P3. Version stable.** `install.sh` installe le plus haut tag `vX.Y.Z` publié, aujourd'hui `v0.1.0`. Le rythme du quota (n° 73, 33)
  et la console bilingue (n° 41) n'y sont pas : **à vérifier** tant qu'une version stable qui les contient n'est pas publiée. Le
  workflow publie la page sur `main`, c'est-à-dire avec la version publiée.
- **P4. Essai à froid.** La commande d'installation n'a jamais été rejouée sur une machine propre, sans connexion GitHub.

- **P5. Prompt d'installation.** Le prompt (n° 45 à 61) est **tenu une fois publiée** une version stable dont `init` (1) prend
  `--language`, (2) s'arrête sans login, et (3) s'exécute depuis une installation, hors de toute instance. Aujourd'hui aucune des trois :
  le `init` de `v0.1.0`, la seule version stable, refuse `--language` (code 2) et ne s'arrête pas sur « no Director has a login » ; et sur une
  installation (hors checkout), `init` sort en `NO_INSTANCE` avant toute création (`instance.py:127` `wiring.settings()`, puis
  `settings.py:75` et `:128`), si bien que le prompt casse à l'étape 4 : défaut à corriger dans le code, voir le diagnostic de la carte 337
  (`init-diagnostic.md`). La page ne se publie pas (`workflow_dispatch`) avant cette version ; fusionner sur `next` ne publie rien (le
  workflow ne publie que depuis `main`).

## En-tête, héros, pied

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 1 | **386** Control what matters. The rest runs itself. / Gardez la main. Le reste suit. (h1, image de partage) | Cadrage de la carte 386 ; les piliers qui le portent sont les n° 71 à 76 | tenue (slogan, aucun fait) |
| 2 | **392** Your agents follow your paths and stop only where you decide. / Vos agents suivent vos chemins et ne s’arrêtent que là où vous décidez. (sous-titre, image de partage) | Gloss. *Path*, *Gate* ; détail aux n° 71 à 76 | tenue |
| 3 | **386** Debussy is open source (Apache-2.0). It runs on your machine. / Debussy est open source (Apache-2.0). Il tourne sur votre machine. | README (« runs on your machine ») ; `LICENSE` | tenue après P1 |
| 4 | Built by Jean-Christophe Bianic. This is the tool I use to direct my own agents. / Fait par Jean-Christophe Bianic. C'est l'outil avec lequel je dirige mes propres agents. | Déclaration du Directeur | tenue |
| 5 | For developers who already run code agents every day. macOS and Linux. / Pour les développeurs qui font déjà tourner des agents de code tous les jours. macOS et Linux. | Public visé (cadrage) ; `install.sh` (`uname` : Darwin, Linux) | tenue |
| 6 | **288** Install / Installer (bouton de l'en-tête et du dock ; **416** plus celui du héros, voir 6 ter) ; View on GitHub / Voir sur GitHub ; GitHub (en-tête) | Navigation : ancre `#install`, lien du dépôt | sans objet ; liens GitHub après P2 |
| 6 bis | **324** Docs / Docs (lien de l’en-tête, vers la page Concepts) | Navigation : `docs/concepts/index.html` | sans objet |
| 6 ter | **416** Start your own instance / Créer votre instance (`cta_new`, bouton principal du héros) ; Run an existing one / Lancer une instance existante (`cta_existing`, bouton secondaire) ; les deux vers `#install` | README « Start a new instance » et « Run an existing instance » (les deux chemins du produit) ; Gloss. *Instance* (un dépôt à soi) ; cadrage 416, décision « Libellés » (jeu a) | sans objet (navigation) ; le chemin nouvelle instance tenu après P5 |
| 7 | Apache-2.0 · Debussy is the name of this project; the license doesn't grant it. / Apache-2.0 · Debussy est le nom de ce projet ; la licence ne le concède pas. (pied) | `LICENSE` §6 (Trademarks) ; README, « License » | tenue après P1 |
| 8 | **392** Control what matters. The rest runs itself: your agents follow your paths and stop only where you decide. Open source, Apache-2.0. (meta description, `og:description`, `twitter:description` ; FR : description traduite par le script) | n° 1, n° 2 ; `LICENSE` | tenue après P1 |
| 9 | **386** Image de partage (`og.png`) : la marque, n° 1 et n° 2 en anglais, rien d’autre (ni « debussy.sh », ni la licence) ; texte alternatif « Debussy: control what matters. The rest runs itself. » | n° 1, 2 ; `OG_ALT` | tenue (slogan, aucun fait) |

## La vidéo de la console (carte 327)

La séquence de maquettes du héros (huit scènes, « Aperçu simulé ») est remplacée par une vidéo **filmée sur la console réelle** :
`site/media/console-{en,fr}.mp4`, leurs posters (`.jpg`) et leurs sous-titres (`.vtt`), joués dans le même lecteur (bouton, barre de
plans, durée, note). Produit filmé : la nightly `v0.2.0-nightly.19` (commit `812cdc36`), dans un checkout jetable hors des clones.
La commande qui la refait, par langue, est en tête de `site/tools/video/tourner.mjs`.

**Le parcours.** Sept plans, dans l'ordre demandé par le Directeur : créer une carte, que son agent cadre ; passer aussitôt à la carte
« À valider » : ses captures, une zone tracée sur l'écran, un commentaire sur une ligne de la diff, le verdict ; revenir ensuite au cadrage
de la carte déposée : trois propositions validées, une contestée, la carte renvoyée au cadrage ; finir sur le board. Chaque geste existe dans
la nightly filmée ; aucun n'est remplacé par un équivalent.

**Les enchaînements, sans geste inventé.** Chaque changement de page suit un geste visible : l'accueil compte « À toi », un clic déplie la
liste, « voir #1 » ouvre la carte à valider ; les onglets du rail mènent aux captures puis à la diff ; après le verdict « Corriger », la
console ouvre **d'elle-même** la carte n° 7 (la carte qui attend depuis le plus longtemps sur le même board :
`core/console/layers/card/app/composables/useCardPage.ts`, `decide`), ce n'est pas un raccourci de montage ; le fil d'Ariane ramène au
board.

**Ce qui est filmé.** Une instance jetable du produit, avec l'identité donnée au tournage (`--name`, `--icon`, `--avatars`), **absente du
dépôt** : le nom « Medicis », son logo comme icône de l'instance, et les visages de ses agents (noms de compositeurs). Leur provenance et
leurs droits sont à confirmer par le Directeur. Un Directeur d'identifiant `jcbianic`. Le board « Debussy » et son dépôt git (une feuille de
style, sa branche `card-1`) sont créés pour le tournage. Les cartes, leurs pièces et la diff sont **fictives**. Les agents sont le faux agent
des e2e du produit : leurs actes (dépôt du cadrage, des captures, changements d'état, dont les retours en « Implémentation » et en
« Cadrage » après les verdicts) sont rejoués par la CLI du produit au nom du run du handler de la carte (`site/tools/video/faux-agent.py`).
Les gestes du Directeur (création de la carte, liste « À toi », zone, commentaire de ligne, verdicts, propositions, envois) sont de vrais
clics et de vraies saisies dans la console, acceptés par la passerelle. La note sous le lecteur le dit.

**Ce qui est retouché, et seulement cela.**
- Le relevé de la machine de tournage (sa charge, pas le produit) est donné « au calme » au navigateur (`lib/capter.mjs`, `calm`).
- L'instance reçoit ce qu'une instance installée a déjà : une session d'instance au travail pendant le tournage, et la déclaration des
  connecteurs que le faux agent dit recevoir (`mcp.toml`, ADR 0098). Sans cela, l'accueil affiche des avis d'installation.
- Les captures déposées sur la carte « Le board en thème sombre » sont deux captures du board de l'instance de démo, prises juste avant.
- Le curseur est dessiné au montage (Playwright ne le filme pas), aux positions des éléments cliqués. La caméra zoome (au plus ×1,6) sur la
  zone utile. Écran filmé : 1440 × 900, à l'échelle 2 ; film 1920 × 1200, muet.

**Garde-fous.** Chaque capture échoue si sa page contient, même hors de l'écran, un mot que refuse `site/src/build.py`, une adresse
e-mail, un nom de modèle ou l'avis « machine saturée » (`lib/capter.mjs`, `BANNED`). Chaque geste attend la réponse de la passerelle et
échoue si elle le refuse ; le tournage vérifie les états des cartes après les verdicts. `site/src/build.py` n'admet, sur la seule page
d'accueil (`Policy.media`), que les six fichiers `media/console-{en,fr}.{mp4,jpg,vtt}` (`MEDIA`) et une seule ligne qui change leur
langue (`SWAP`) ; il vérifie qu'ils existent, pèsent au plus 10 Mo chacun, que la page a un bouton de plan par plan, et que ses
légendes (anglais dans la page, français dans `fr.json`) sont celles des `.vtt`, aux instants où ses plans commencent.

| # | Plan | Ce qu'on voit | Légende EN / FR (`cap1` à `cap7`) | Libellés et sources du produit | Statut |
|---|---|---|---|---|---|
| 62 | 1 | L'accueil (« À toi : 1 ») ; « + », « Nouvelle carte » : « Ce qui est demandé », « Titre », « Poser » ; la carte n° 7 posée ; le cadrage déposé, « À toi » passe à 2 ; la liste dépliée, « voir #1 » | An idea becomes a card, and its agent frames it / Une idée devient une carte, son agent la cadre | `locales board` (`newCard.brief`, `newCard.title`, `newCard.submit`, `fab.added`) ; `locales card` (`yours.label`) ; POST /cards | tenue ; le cadrage est rejoué (note) |
| 63 | 2 | La carte n° 1 « À valider », onglet des captures : plein écran, « Zone », un rectangle tracé sur l'après, la note, « Ajouter », « Terminer la revue », « Envoyer » | On the screenshot, you point at what is wrong / Sur la capture, vous désignez ce qui cloche | `locales card` (`zone.*`, `review.finish`, `review.send`) ; POST /cards/{id}/comments avec `zone` | tenue |
| 64 | 3 | Onglet « Diff » du rail : « + » sur une ligne ajoutée, le commentaire, « Mettre en file », « Envoyer le lot » | On the diff, a comment right on the line / Sur la diff, un commentaire sur la ligne même | `locales card` (`diff.comment`, `diff.enqueue`, `queue.send`) ; POST /cards/{id}/review | tenue |
| 65 | 4 | La barre « Validation » : une note, « Corriger » ; la console ouvre d'elle-même la carte n° 7 | You decide, and the next card opens / Vous tranchez, la carte suivante s'ouvre | décision `validation` du board ; `useCardPage.ts`, `decide` ; retour en « Implémentation » rejoué | tenue ; l'ouverture est celle du produit |
| 66 | 5 | La carte n° 7, son cadrage : trois propositions validées, la quatrième contestée avec sa raison, la revue envoyée | The framing is settled proposal by proposal / Le cadrage se tranche proposition par proposition | `locales card` (`review.validate`, `review.invalidate`, `review.why`, `review.add`) ; ADR 0113 (repère `[Pn]`) | tenue (ADR 0113 « proposé ») |
| 67 | 6 | La barre « Verdict de cadrage » : une note, « Réviser le cadrage » ; le handler ramène la carte en « Cadrage » | You dispute one point and send the card back to framing / Vous contestez un point et renvoyez la carte au cadrage | décision `framing` du board (option non verte, avec note) ; le déplacement est l'acte rejoué du handler | tenue |
| 68 | 7 | Le board : la n° 7 en « Cadrage » ; son rail : « Rien ne vous attend. » | On the board, nothing waits for you any more / Sur le board, plus rien ne vous attend | `locales board` (`awaiting.none`) ; colonnes et états du fichier du board (fictif) | tenue |
| 69 | — | The Debussy console, filmed in seven shots / La console Debussy, filmée en sept plans (`seq_title`) ; Shot 1: a new card … Shot 7: the board / Plan 1 : une nouvelle carte … Plan 7 : le board (`ch1` à `ch7`) ; Play the video / Lire la vidéo (`play_label`) | — | Sept plans comptés dans `media/console-*.vtt` | tenue |
| 70 | — | Recorded on the Debussy console, nightly build. Demo instance: fictional cards, agents' work replayed. / Enregistré sur la console Debussy, version nightly. Instance de démo : cartes fictives, travail des agents rejoué. (`note`) | — | Texte décidé par le Directeur ; nightly filmée ci-dessus | tenue |

**Défauts du produit vus au tournage** (signalés, non masqués) : en anglais, la raison d'arrêt d'une carte mêle les langues, « Its handler
must déposer « The build plan » » (`core/domain/debussy/cycle/judge.py` l. 52 écrit « déposer « … » » en dur), visible sur les cartes du
board au plan 7 de la vidéo EN. Les cartes rejouées s'y disent « À l'arrêt » (le faux agent a fini son run), avec « Relancer ».

**Écart à connaître.** La vidéo montre la nightly ; `install.sh` installe le plus haut tag stable (P3), qui n'a ni les propositions `[Pn]`,
ni les zones, ni la console en français. La note dit « version nightly ». La nightly suivante change le plan 5 (carte 329 : les puces
s'annotent d'emblée, ✓ ✗ 💬) : à refilmer avant la mise en ligne, une commande par langue.

## Cinq piliers

La section `#pillars` de l'accueil (carte 386), dans l'ordre fichier, pilote, portes, observabilité, artefacts. Elle remplace « Quatre preuves » (ex-n° 26 à 29, retirés) ; l'ex-n° 28 (l'agent qui apprend sur demande) tient dans `file_b`.

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 71 | **386** How you stay in control. / Comment vous gardez la main. (`pillars_h`) | — | sans objet |
| 72 | **392** Your process is a file (`file_h`) : States, card types and agents are files in your repository (`file_a`). An agent learns only when you ask, and its lesson reaches its file through a pull request you merge (`file_b`). / Votre méthode vit dans votre dépôt : Les états, les types de carte et les agents sont des fichiers de votre dépôt. Un agent n’apprend que si vous le demandez ; sa leçon arrive par une pull request que vous fusionnez. | Gloss. *Instance*, *Board*, *Agent* ; ADR 0042 D8 (`debussy agent learn`) ; ADR 0093 ; ADR 0101 D5. Aucune promesse de résultats identiques : on parle de fichiers versionnés | tenue, `v0.1.0` et `v0.2.0` |
| 73 | **392** Cards move on their own (`drive_h`) : Each card has an agent that does the work and moves the card from state to state (`drive_a`). Routines open cards by themselves. Set a quota target and nothing new starts above it (`drive_b`). / Les cartes avancent seules : Chaque carte a un agent qui fait le travail et la fait passer d’un état à l’autre. Des routines ouvrent des cartes seules. Fixez une cible de quota : rien de nouveau ne démarre au-delà. | Gloss. *Handler* (ADR 0073 : délègue, dépose, demande, dit l’avancement, déplace la carte ; le mot « handler » reste hors page), *Routine* ; ADR 0041, `debussy board routines` ; ADR 0085 D1 (`burn` par défaut, `target` sur demande), `debussy account pace` | tenue en `v0.2.0` seulement (ADR 0073 et 0085 absents de `v0.1.0`) ; le rythme retient ce qui démarrerait, il ne coupe rien de ce qui tourne |
| 74 | **392** The work stops where you decide (`gate_h`) : In the board's file you choose which states need your verdict. A card waits there until you decide (`gate_a`). The agent asks with its options and the one it recommends. It never decides. You can answer several questions at once (`gate_b`). / Le travail s’arrête là où vous décidez : Dans le fichier du board, vous choisissez les états qui demandent votre verdict. Une carte y attend votre décision. L’agent demande, avec ses options et celle qu’il recommande. Il ne décide jamais. Vous répondez à plusieurs questions d’un coup. | Gloss. *Gate*, *Decision*, *Questionnaire* ; ADR 0017 D1 ; ADR 0025 D3, D3 bis ; `debussy card answer --batch` (vérifié en CLI et API, pas dans l’écran). Ailleurs en FR, le mot reste « porte » (décision du Directeur) | tenue |
| 75 | **392** Nothing runs in the dark (`view_h`) : Every card reports its progress and keeps a journal of who did what, in order (`view_a`). Every session keeps its trace: what it said, the tools it called, the files it changed (`view_b`). / Rien ne tourne dans l’ombre : Chaque carte dit où elle en est et garde un journal de qui a fait quoi, dans l’ordre. Chaque session garde sa trace : ce qu’elle a dit, les outils appelés, les fichiers changés. | Gloss. *Activity*, *Journal*, *Trace* ; l’avancement vient du handler (ADR 0073) | tenue en `v0.2.0` ; libellés d’état non vérifiés en console |
| 76 | **392** Everything built stays on the card (`kept_h`) : Framing, screenshots, prototype, pull request: each piece is filed on the card, added and never rewritten (`kept_a`). Your decision closes the version it judged (`kept_b`). / Tout ce qui se construit reste sur la carte : Cadrage, captures, prototype, pull request : chaque pièce est déposée sur la carte, ajoutée, jamais réécrite. Votre décision clôt la version qu’elle juge. | Gloss. *Artifact* (« appended and never rewritten ; a decision closes its version »). Ces types de pièce sont ceux des cartes de Debussy ; chaque board déclare les siens | tenue |

## What you need / Avant d'installer

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 30 | What you need. / Avant d'installer. | — | sans objet |
| 31 | macOS or Linux. Windows is not supported: the installer stops there. | `install.sh` (`*) fail "… is not supported"`) ; README Requirements | tenue |
| 32 | Node 22 with pnpm, and git. | README Requirements ; `install.sh` (`has git`, rappel de node et pnpm) | tenue |
| 33 | **288** Claude Code, installed and signed in to your account. `debussy start` refuses to run without it. / Claude Code, installé et connecté à votre compte. `debussy start` refuse de tourner sans lui. | README Requirements ; `core/cli/debussy_cli/preflight.py` (`claude_found`, refus au démarrage) | tenue. Le nom n'apparaît que dans ce bloc (garde du build). Remplace « un agent de code en ligne de commande d'Anthropic … le README le nomme ». |
| 34 | Debussy installs `uv` for you if it is missing. | `install.sh` | tenue |
| 35 | Your code goes where your agents already send it. Debussy keeps none of your agents' account tokens. | Gloss. *Account* ; ADR 0020 ; README (« sessions under your own Claude Code account ») | tenue (ce n'est pas un audit réseau) |
| 36 | The console listens on `127.0.0.1` by default. Debussy has no telemetry: there is none in the code. | README (http://127.0.0.1:3150) ; aucune bibliothèque de télémétrie dans `core/` | tenue (même réserve) |
| 37 | The console speaks English and French. | `locales */en.json`, `fr.json` | à vérifier : P3 |

## Installer

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 38 | Install. / Installer. | — | sans objet |
| 39 | **288** 1 · Install the `debussy` command / Installer la commande `debussy` ; `curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh \| sh` | README « Install » (même commande, mot pour mot ; une seule constante `INSTALL` dans `build.py`) ; en-tête de `install.sh` | tenue après P2 ; à vérifier : P4 |
| 40 | **288** It installs the `debussy` command, and says what is still missing from the requirements above. / Elle installe la commande `debussy`, et dit ce qui manque encore parmi les prérequis ci-dessus. | README « Install », mot pour mot | tenue |
| 41 | **288** 2 · Start a new instance / Lancer une nouvelle instance ; `debussy init --name "My instance" --product owner/repo --folder my-instance` puis `cd my-instance && debussy start` | README « Start a new instance », titre et commandes mot pour mot | tenue |
| 42 | **288** The first `start` builds the console, then prints its link: open it. / Le premier `start` construit la console, puis affiche son lien : ouvrez-le. | README « Start a new instance », mot pour mot | tenue |
| 41 bis | **416** 3 · Or run an existing instance / Ou lancer une instance existante (`s3h`) ; `git clone <the instance’s repository> my-instance` puis `cd my-instance && debussy start` | README « Run an existing instance » (`git clone <the instance's repository> && cd <it>`, `debussy start`) ; le dossier `my-instance` est celui de l'étape 2 | tenue (essai du cadrage 416 : clone d'une instance, `start` passe à la version épinglée) |
| 41 ter | **416** The repository holds the instance: its boards, its agents, the version it pins. Its cards and logins are not in it: on your machine, you become its first Director. / Le dépôt contient l’instance : ses boards, ses agents, la version qu’elle épingle. Ses cartes et ses logins n’y sont pas : sur votre machine, vous devenez son premier Directeur. (`s3n`) | Gloss. *Instance* (« its Data live outside that repository », ADR 0015) ; `kernel/settings.py` (l'état sous `$XDG_STATE_HOME/debussy/<id>`) ; README « Update » (la version épinglée) ; `preflight.py` (« no Director has a login » : le premier `start` dans un terminal crée le login) ; essai du cadrage 416 (registre neuf, `ledger … (created)`) | tenue |
| 43 | **288** Read the README / Lire le README (vers `#start-a-new-instance`) ; github.com/jcbianic/debussy ; Copy / Copied / Selected ; **337** statuts lus par les lecteurs d'écran : Prompt copied. / Prompt copié. ; Prompt selected: copy it with your keyboard. / Prompt sélectionné : copiez-le au clavier. (pour le bouton du prompt ; « Command copied. » et ses variantes pour les deux étapes) ; Selected / Sélectionnée (étapes à la main, FR) | Navigation | sans objet ; après P2 |
| 45 | **337** Have your agent install it / Faites-le installer par votre agent (titre du bloc du prompt) | — | sans objet |
| 46 | **416** Paste it into a session of your code agent. It checks the requirements and asks you before installing any of them, then whether you start a new instance or run an existing one. It hands back to you before the end: `debussy start` runs in your own terminal, where you choose your login and password. / Collez-le dans une session de votre agent de code. Il vérifie les prérequis et vous demande avant d’en installer un, puis si vous créez une nouvelle instance ou lancez une instance existante. Il vous rend la main avant la fin : `debussy start` se lance dans votre propre terminal, où vous choisissez votre login et votre mot de passe. (note ; FR seulement : Le prompt est en anglais ; votre agent vous répond en français.) (`p_n`, carte 337 réécrite par 416) | Prompt, étapes 2, 3 et 6 (n° 52, 55 bis, 59 à 61) ; `preflight.py` (« no Director has a login », le login se choisit au premier `start` dans un terminal) ; ADR 0107 ; cadrage 337, décision 4 (prompt en anglais seul, réponse dans la langue du Directeur) | tenue après P5 |
| 47 | **337** Or by hand / Ou à la main (titre des étapes à la main, trois depuis la carte 416) | — | sans objet |
| 48 | **416** « Set up Debussy on this machine for me. » (« Install » jusqu'à la carte 416 : le prompt installe, puis crée ou clone) (prompt, texte anglais seul sur les deux langues, copié tel qu'affiché : garde du build) | Consigne à l'agent ; cadrage 337, décision 4 | sans objet (consigne) |
| 49 | **337** « Speak to me in the language I write to you in. » | Consigne à l'agent ; cadrage 337, décision 4 | sans objet (consigne) |
| 50 | **337** « 1. Check this is macOS or Linux; otherwise stop and tell me. » | `install.sh` l. 23 (`*) fail "… is not supported: Debussy installs on macOS and Linux"`) : l'installeur s'arrête aussi, l'agent le dit | tenue |
| 51 | **337** « 2. Run: `curl -fsSL … \| sh` » (la commande du n° 39, une seule constante `INSTALL` ; le prompt est construit à partir d'elle) | README « Install » ; en-tête de `install.sh` | tenue après P2 ; à vérifier : P4 |
| 52 | **337** « If it lists things "still to install", tell me what they are and ask before installing each one. » | `install.sh` l. 58-60 (`say "still to install before \`debussy start\`:$missing"`) ; règle de Debussy : un agent demande une décision, il ne la prend pas | tenue |
| 53 | **337** « If node is older than 22, tell me and ask before upgrading it. » | README Requirements (Node 22) ; `install.sh` l. 58 vérifie que `node` est présent (`has node`), pas sa version : la ligne comble ce trou (ajout du plan, pas du premier jet du cadrage) | tenue |
| 54 | **337** « If debussy is not found afterwards, run `uv tool update-shell` and use ~/.local/bin/debussy for now. » | Conditionnée sur le fait, pas sur un message : sans `uv`, `install.sh` l. 49 ajoute `~/.local/bin` au PATH du script seul, `uv tool install` (l. 54) y dépose `debussy`, et le message de la l. 62 n'est jamais affiché, alors que le shell de l'agent ne connaît pas `debussy`. `uv tool update-shell` : message de la l. 62 | tenue |
| 55 | **416** « 3. Ask me, and wait for my answer: do I start a new instance, or run an existing one (a repository that already holds an instance)? » | README « Start a new instance » et « Run an existing instance » ; Gloss. *Instance* (un dépôt à soi) ; cadrage 416, décision « Prompt » (un seul prompt, l'agent demande) | tenue |
| 55 bis | **416** « 4. If it is a new one: ask me, and wait for my answers: the instance's name, its Product (the GitHub repository it moves forward, owner/name), and the folder to create it in. » (le n° 3 de la carte 337, sous sa branche ; « If it is a new one: » et « If it is an existing one: » en gras à l'écran, copiés tels quels) | `instance.py` (`--name`, `--product OWNER/NAME`, `--folder`) ; Gloss. *Product* ; cadrage 337, décision 3 | tenue |
| 56 | **337** « Run: `debussy init --name "<name>" --product <owner/name> --folder <folder> --language <fr if I write to you in French, en otherwise>` » | `instance.py` l. 11 (`--language fr\|en`, rien d'autre ; `de` sort en code 2) ; `--folder` est relatif au dossier courant de l'agent | tenue après P5 |
| 57 | **337** « It prints "created in <absolute path>", then exits with code 1: that is expected, the instance is created. » | `instance.py` l. 139 (`created in {folder}`) et l. 118-121 (l'instance est créée avant la sortie) ; `preflight.py` (`ensure` sort en code 1) ; ADR 0107 | tenue après P5 |
| 58 | **337** « Its message is either "no Director has a login", or that the code agent is not found by this shell: then tell me, I have to install it before I start. » | `preflight.py` l. 35-43 (l'agent de code est testé avant le login : « is not found by this shell ») et l. 56 (« no Director has a login ») | tenue après P5 |
| 59 bis | **416** « 5. If it is an existing one: ask me, and wait for my answers: the instance's repository and the folder to clone it into. Run: git clone <repository> <folder> » | README « Run an existing instance » (`git clone <the instance's repository>`) ; Gloss. *Instance* ; cadrage 416, décision « Instance existante » : le dépôt de l'instance, jamais celui du produit (garde : `test_an_existing_instance_is_cloned_from_its_own_repository_never_the_products`) | tenue (essai du cadrage 416 : clone puis `start` dans un terminal) |
| 59 | **337** « 6. Do not run `debussy start`. » (n° 5 jusqu'à la carte 416) | `preflight.py` (« qui tape le mot de passe est celui qui s'en sert ») ; cadrage 337, décision 2 (`start` tourne en continu) | tenue |
| 60 | **337** « Tell me to run `cd <absolute path> && debussy start` in my own terminal (a new one if debussy was not found afterwards). » | README « Start a new instance » ; `install.sh` l. 62 (un terminal déjà ouvert ne connaît pas `debussy`) | tenue après P5 |
| 61 | **337** « It asks for my login and password, which only I should type, then prints the console's address. » | `preflight.py` (`_ask_login`) ; README « Start a new instance » | tenue après P5 |
| 43 bis | **324** Get started / Prise en main (bouton principal, vers `docs/get-started/index.html`, à côté de « Read the README » désormais sans flèche) ; les titres d’étape 1 et 2 tiennent dans un `<span data-t>` (`s1h`, `s2h`) pour que le `code` reste d’un seul tenant à 360 px | Navigation : `docs/get-started/index.html` | sans objet |

## 404

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 44 | **288** Page not found. This address leads nowhere on Debussy's site. Back to the home page. / Page introuvable. Cette adresse ne mène nulle part sur le site de Debussy. Retour à l'accueil. | — | sans objet |

## Docs · Concepts

Page `docs/concepts/index.html` (`site/src/docs/concepts.html`, cadre `docs/frame.html`). La colonne # porte la clé de `fr.json` ; un test
(`test_site.py`) vérifie que chaque clé de la page est citée ici. Sont recopiés du dépôt, ligne pour ligne, les extraits de
`docs/examples/self.toml` (dont celui de l’artefact) et du template d’agent `card-handler.toml` (test des extraits). Les mots que le glossaire retire (ticket,
task, workflow, pipeline, kanban, role, orchestrator, worker et leurs formes FR) sont refusés par le build, EN comme FR.

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| `doc_concepts` | Concepts / Concepts | Navigation, titre ou libellé d’interface | sans objet |
| `c_lede` | Four words carry Debussy: the agent, the card, the artifact and the board. Read them before you open the console. / Quatre mots portent Debussy : l’agent, la carte, l’artefact et le board. Lisez-les avant d’ouvrir la console. | Gloss. Agent, Card, Artifact, Board | tenue |
| `toc_h` | On this page / Sur cette page | Navigation, titre ou libellé d’interface | sans objet |
| `c_board` | Board / Board | Navigation, titre ou libellé d’interface | sans objet |
| `c_card` | Card / Carte | Navigation, titre ou libellé d’interface | sans objet |
| `c_agent` | Agent / Agent | Navigation, titre ou libellé d’interface | sans objet |
| `c_intro1` | You are the Director / Vous êtes le Directeur : vous portez l’intention et vous prenez les décisions. Debussy tourne pour une instance, un dépôt à elle qui contient vos boards et vos agents. | Gloss. Director, Instance, Product | tenue |
| `c_intro2` | The instance moves one Product / L’instance fait avancer un Product : le dépôt sur lequel vos agents travaillent et livrent. | Gloss. Director, Instance, Product | tenue |
| `b_def` | A board gives a card’s states their meaning. It is a file of your instance, and you edit it. / Un board donne un sens aux états d’une carte. C’est un fichier de votre instance, et vous l’éditez. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do_h` | What you write in it / Ce que vous y écrivez | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do1` | The states / Les états par lesquels passe une carte, et les colonnes qui les regroupent. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do2` | What it takes to enter each state: an artifact deposited, or a decision of yours. These are your decision points / Ce qu’il faut pour entrer dans chaque état : un artefact déposé, ou une décision de votre part. Ce sont vos points de décision. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` ; lien vers #artifact | tenue |
| `b_do3` | The card types / Les types de carte qu’il accepte, et l’agent qui fait avancer chaque type. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do4` | Its steward / Son steward : l’agent qui veille sur le board et tient son fichier. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_keep` | Edit the file and the board changes. A file edited into a mistake leaves the board as it was. / Éditez le fichier, et le board change. Un fichier mal édité laisse le board tel qu’il était. | Gloss. Definition (« le registre garde la dernière valide ») | tenue |
| `ex_h` | Example / Exemple | Navigation, titre ou libellé d’interface | sans objet |
| `b_ex_where` | extract · in your instance’s repository / extrait · dans le dépôt de votre instance | `docs/examples/self.toml` (en-tête : « sous `boards/self.toml` ») | tenue |
| `b_ex_name` | "Self-improvement" / "Auto-amélioration" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l1` | "Framing" / "Cadrage" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l2` | "Building" / "Construction" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l3` | "To validate" / "À valider" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l4` | "Landing" / "Atterrissage" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_c` | # … the delivered and closed states, the columns / # … les états Livrée et Fermée, les colonnes | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_read` | when lists what a card needs to enter a state. A decision is a decision point: there, the card waits for you. demanded holds what you asked to see first. / when dit ce qu’il faut à une carte pour entrer dans un état. Une decision est un point de décision : là, la carte vous attend. demanded tient ce que vous avez demandé à voir d’abord. | Gloss. Board, Decision ; README « Decision points » ; ADR 0021 (`when`, `decision`, `demanded`) | tenue |
| `k_def` | A card is a piece of work that will be delivered. It has a title and a brief, which you write. It sits on one board, fixed when it is created. / Une carte est un travail qui sera livré. Elle a un titre et un brief, que vous écrivez. Elle est posée sur un seul board, fixé à sa création. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_has_h` | What it carries / Ce qu’elle porte | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_has1` | A state / Un état : le mot où elle en est. Son board dit ce que ce mot veut dire. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_has2` | Artifacts: the files and links deposited on it, such as a framing, a demo or a pull request. / Des artefacts : les fichiers et les liens déposés sur elle, comme un cadrage, une démo ou une pull request. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait ; lien vers #artifact | tenue |
| `k_has3` | A journal / Un journal : tout ce qui lui est arrivé, dans l’ordre, avec qui l’a fait. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_moves_h` | How it moves / Comment elle avance | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_moves1` | A card moves in small steps. Its agent takes it from one state to the next and deposits what each step needs, so you can reread every step. / Une carte avance par petites étapes. Son agent la fait passer d’un état au suivant et dépose ce que chaque étape demande : vous pouvez relire chaque étape. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_rule_h` | A decision is always yours. / Une décision vous revient toujours. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_rule` | The agent asks for it, with its options and the one it recommends. It never takes it. / L’agent la demande, avec ses options et celle qu’il recommande. Il ne la prend jamais. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_do_h` | What you do with it / Ce que vous en faites | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_do` | You write its brief. You answer its questions and take its decisions. You read what it deposits. A card is never deleted, only archived. / Vous écrivez son brief. Vous répondez à ses questions et prenez ses décisions. Vous lisez ce qu’elle reçoit. Une carte n’est jamais supprimée, seulement archivée. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
| `k_ex_id` | Card 41 · board api / Carte 41 · board api | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_t` | Paginate /events / Paginer /events | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_b` | Clients read too many events at once. Paginate the endpoint without losing the ones that arrive during a read. / Les clients lisent trop d’événements d’un coup. Paginer le point d’accès sans perdre ceux qui arrivent pendant une lecture. | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_arts` | Artifacts / Artefacts | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_a1` | framing / cadrage | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_a2` | questions / questions | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_jr` | Journal / Journal | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_j1` | architect · framing filed / architecte · cadrage déposé | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_j2` | architect · moved to Plan / architecte · passée en Plan | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `k_ex_j3` | architect · question for you / architecte · question pour vous | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_from` | The architect asks / L’architecte demande | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_t` | Paginate /events: cursor or offset? / Paginer /events : curseur ou offset ? | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_why` | Events keep arriving while a client reads them. / Des événements arrivent pendant qu’un client les lit. | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_o1` | Cursor / Curseur | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_rec` | recommended / recommandé | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_o2` | Offset / Offset | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `q_o3` | Both / Les deux | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `ex_illus` | Illustrative example, drawn for this page. / Exemple illustratif, dessiné pour cette page. | Exemple dessiné pour la page, sans source ; carte et question sur le modèle de la console | sans objet (illustratif) |
| `c_artifact` | Artifact / Artefact | Gloss. Artifact | tenue |
| `anchor_artifact` | Link to Artifact / Lien vers Artefact | Gloss. Artifact | tenue |
| `d_def` | An artifact is a file or a link deposited on a card, of a type its card type declares. It is what you read and judge. / Un artefact est un fichier ou un lien déposé sur une carte, d’un type que déclare son type de carte. C’est ce que vous lisez et jugez. | Gloss. Artifact ; ADR 0021, 0022 | tenue |
| `d_forms_h` | Its forms / Ses formes | Gloss. Artifact (form), Questionnaire, Captures | tenue |
| `d_form1` | A file or a link: a framing, a plan, a pull request. / Un fichier ou un lien : un cadrage, un plan, une pull request. | Gloss. Artifact (form), Questionnaire, Captures | tenue |
| `d_form2` | A questionnaire: questions with options, one recommended. / Un questionnaire : des questions à options, dont une recommandée. | Gloss. Artifact (form), Questionnaire, Captures | tenue |
| `d_form3` | Captures before and after, or a prototype to try. / Des captures avant et après, ou un prototype à essayer. | Gloss. Artifact (form), Questionnaire, Captures | tenue |
| `d_lives_h` | How it lives / Comment il vit | Gloss. Artifact (« appended and never rewritten ; a decision closes its version ») ; ADR 0021 | tenue |
| `d_lives` | It is never rewritten: a new deposit is a new version, the previous one stays readable. A decision closes the version it judged. / Il n’est jamais réécrit : un nouveau dépôt fait une nouvelle version, la précédente reste lisible. Une décision clôt la version qu’elle a jugée. | Gloss. Artifact (« appended and never rewritten ; a decision closes its version ») ; ADR 0021 | tenue |
| `d_do_h` | What you do with it / Ce que vous en faites | Gloss. Mark, Demand, Decision ; ADR 0044, 0113 ; libellés des marques tirés de la console | tenue |
| `d_do` | You read it and answer its questionnaires. You mark a passage Looks right or Needs adjusting, which moves no card. You take the decision that judges it. You demand artifacts for a step ahead, each required or optional. / Vous le lisez et répondez à ses questionnaires. Vous marquez un passage Conforme ou À ajuster, ce qui ne déplace pas la carte. Vous prenez la décision qui le juge. Vous demandez des artefacts pour une étape à venir, chacun obligatoire ou facultatif. | Gloss. Mark, Demand, Decision ; ADR 0044, 0113 ; libellés des marques tirés de la console | tenue |
| `d_ex_where` | extract · your board’s file / extrait · le fichier de votre board | `docs/examples/self.toml` ; Gloss. Artifact | tenue |
| `d_ex_l1` | "The framing" / "Le cadrage" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `d_ex_l2` | "The PR" / "La PR" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `d_ex_read` | Without form, it is a file. A board’s when names it by its id. / Sans form, c’est un fichier. Le when d’un board le nomme par son id. | `docs/examples/self.toml` ; Gloss. Artifact ; `board/grammar.py` (forme par défaut `file`) | tenue |
| `a_def` | An agent is an identity your instance declares, in a file of its own. The file gives its instructions, its permissions, its model and its effort. / Un agent est une identité que votre instance déclare, dans un fichier à lui. Ce fichier donne ses consignes, ses permissions, son modèle et son effort. | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_posts_h` | The posts it holds / Les postes qu’il tient | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_post1` | The handler / Le handler d’un type de carte : il fait avancer chaque carte de ce type. | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_post2` | The steward / Le steward d’un board : il veille sur le board et écrit son fichier. | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_mem_h` | What it remembers / Ce dont il se souvient | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_mem1` | Nothing, from one assignment to the next. / De rien, d’une affectation à l’autre. | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_mem2` | It learns only when you ask: it rereads its past missions and proposes a change to its own file. The change comes as a pull request, which you merge or not. / Il n’apprend que si vous le lui demandez : il relit ses missions passées et propose une modification de son propre fichier. Elle arrive en pull request, que vous fusionnez ou non. | Gloss. Learning card ; ADR 0101 (D5 : « apprendre » est une demande, qui arrive en PR) | tenue |
| `a_do_h` | What you do with it / Ce que vous en faites | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_do` | You write its file. You give it posts in your boards’ files. You ask it to learn. / Vous écrivez son fichier. Vous lui donnez des postes dans les fichiers de vos boards. Vous lui demandez d’apprendre. | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_ex_where` | extract · the opening of the agent template / extrait · l’ouverture du template d’agent | Gloss. Agent template ; `docs/examples/self.toml` (`handler = { agents = "card-handler", … }`) | tenue |
| `a_ex_i` | You are this card’s handler: you take it in charge from end to end, you do the work it asks for, delegating to sessions where needed, you deposit its artifacts, you ask for the decisions it needs and you move it from state to state. / Tu es le handler de cette carte : tu la prends en charge de bout en bout, tu fais le travail qu'elle demande, en le déléguant à des sessions s'il le faut, tu déposes ses artefacts, tu demandes les décisions qu'il lui faut et tu la fais avancer d'état en état. | `core/domain/debussy/agent/templates/card-handler.toml`, ouverture des consignes (d’origine en FR ; l’EN la traduit) | tenue |
| `a_ex_read` | Its post comes from the board: handler = { agents = "card-handler", … }. The instructions are written in French; the English is a translation. / Son poste lui vient du board : handler = { agents = "card-handler", … }. Ses consignes sont écrites en français ; l’anglais en est une traduction. | Gloss. Agent template ; `docs/examples/self.toml` (`handler = { agents = "card-handler", … }`) ; lien vers #board | tenue |
| `skip` | Skip to content / Aller au contenu | Navigation, titre ou libellé d’interface | sans objet |
| `f_home` | Home / Accueil | Navigation, titre ou libellé d’interface | sans objet |
| `foot` | Apache-2.0 · Debussy is the name of this project; the license doesn’t grant it. / Apache-2.0 · Debussy est le nom de ce projet ; la licence ne le concède pas. | Navigation, titre ou libellé d’interface | sans objet |
| `toc_label` | On this page / Sur cette page | Navigation, titre ou libellé d’interface | sans objet |
| `anchor_board` | Link to Board / Lien vers Board | Navigation, titre ou libellé d’interface | sans objet |
| `anchor_card` | Link to Card / Lien vers Carte | Navigation, titre ou libellé d’interface | sans objet |
| `anchor_agent` | Link to Agent / Lien vers Agent | Navigation, titre ou libellé d’interface | sans objet |
| `brand_back` | Debussy, home page / Debussy, page d’accueil | Navigation, titre ou libellé d’interface | sans objet |
| `lang_label` | Language / Langue | Navigation, titre ou libellé d’interface | sans objet |
| `nav_docs` | Docs / Docs | Navigation, titre ou libellé d’interface | sans objet |
| `foot_nav` | Site / Site | Navigation, titre ou libellé d’interface | sans objet |
| `doc_concepts_tab` | Concepts · Debussy / Concepts · Debussy | Navigation, titre ou libellé d’interface | sans objet |
| `doc_concepts_meta` | The four words that carry Debussy: the agent, the card, the artifact and the board, and what you do with each. / Les quatre mots qui portent Debussy : l’agent, la carte, l’artefact et le board, et ce que vous faites de chacun. | Gloss. Agent, Card, Artifact, Board | tenue |
| `pager_label` | Next page / Page suivante | Navigation, titre ou libellé d’interface | sans objet |
| `doc_get_started` | Get started / Prise en main (barre de doc, pager, pied) | Navigation, titre ou libellé d’interface | sans objet |
| `pg_next` | Next / Page suivante | Navigation, titre ou libellé d’interface | sans objet |

## Docs · Prise en main

Page `docs/get-started/index.html` (`site/src/docs/get-started.html`, cadre `docs/frame.html`). La colonne # porte la clé de `fr.json` ; un test
(`test_site.py`) vérifie que chaque clé de la page est citée ici. Les commandes de la page sont lues par `core/cli/tests/test_site_commands.py`
contre l’arbre de commandes de la CLI (la commande existe, chaque `--option` en fait partie). Les mots que le glossaire retire et le nom de
l’agent sont refusés par le build, EN comme FR.

**Essai sur instance neuve (carte 324, T3).** Une instance jetable, hors dépôt et hors des instances de Debussy et du Directeur, créée depuis
un checkout de la branche (`init --dev`) ; `start` sur des ports à part, avec un environnement vide. Joué : `init` avec login, `start`,
connexion de la console, `board create`, `card create --board` (par nom, puis par id), `account show`, `update check`, `stop`. **Non joué** :
les étapes 5 et 6 de bout en bout (la carte, sa question), parce que le compte des agents n’est pas connecté sur une instance neuve et que le
connecter passe par le compte du Directeur : le steward du board a échoué (« Not logged in »), donc le board n’a jamais été prêt. Les lignes
concernées sont marquées « à vérifier ». L'étape 6 (`g6see`) est donc écrite d'après le code et le README seuls : elle dit ce que fait
Debussy (l'agent demande, avec ses options et sa recommandation ; la décision revient au Directeur), pas ce qu'on voit à l'écran.

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| `doc_get_started` | Get started / Prise en main | Navigation, titre ou libellé d’interface | sans objet |
| `doc_get_started_tab` | Get started · Debussy / Prise en main · Debussy | Navigation, titre ou libellé d’interface | sans objet |
| `doc_get_started_meta` | From installing Debussy to the first question an agent asks you, in seven steps. / De l’installation de Debussy à la première question qu’un agent vous pose, en sept étapes. | Navigation, titre ou libellé d’interface | sans objet |
| `g_lede` | From installing Debussy to the first question an agent asks you, in seven steps. / De l’installation de Debussy à la première question qu’un agent vous pose, en sept étapes. | Navigation, titre ou libellé d’interface | sans objet |
| `g1t` | What you need / Avant d’installer | Navigation, titre ou libellé d’interface | sans objet |
| `g2t` | Install / Installer | Navigation, titre ou libellé d’interface | sans objet |
| `g3t` | Start an instance / Lancer une instance | Navigation, titre ou libellé d’interface | sans objet |
| `g4t` | First board / Premier board | Navigation, titre ou libellé d’interface | sans objet |
| `g5t` | First card / Première carte | Navigation, titre ou libellé d’interface | sans objet |
| `g6t` | Answer / Répondre | Navigation, titre ou libellé d’interface | sans objet |
| `g7t` | Stop and update / Arrêter, mettre à jour | Navigation, titre ou libellé d’interface | sans objet |
| `g1h` | Check what you need / Vérifier les prérequis | Navigation, titre ou libellé d’interface | sans objet |
| `g1do` | The requirements are on the home page, under What you need. The installer also says what is still missing. / Les prérequis sont sur l’accueil, sous Avant d’installer. L’installeur dit aussi ce qui manque encore. | Renvoi à la section « What you need » de l’accueil (n° 31 à 37), sans la recopier ; `install.sh` | tenue |
| `g2h` | Install the `debussy` command / Installer la commande `debussy` | README « Install » (même commande, `{{INSTALL}}`) | tenue après P2 ; à vérifier : P4 |
| `g2see` | You see the `debussy` command installed, and what is still missing from the requirements. / Vous voyez la commande `debussy` installée, et ce qui manque encore parmi les prérequis. | README « Install » ; `install.sh` (dit ce qui manque) | tenue |
| `g3h` | Create and start an instance / Créer et démarrer une instance | Navigation, titre ou libellé d’interface | sans objet |
| `g3see` | You see the terminal ask for a login, a name and a password of 12 characters at least: the console opens with them. Then `start` builds the console and ends on its address, ending in `/login`. Open it and sign in. / Vous voyez le terminal demander un login, un nom et un mot de passe de 12 caractères au moins : la console s’ouvre avec eux. Puis `start` construit la console et finit sur son adresse, qui se termine par `/login`. Ouvrez-la et connectez-vous. | **Essai 324** sur une instance neuve de `next` (`init --dev`) : `init` demande, sur un terminal, login, nom et mot de passe (12 caractères au moins), puis `start` finit sur `open  http://127.0.0.1:<port>/login`. Code : `preflight.py` (`_ask_login`, `door`), `instance.py` (`init`). La console s’ouvre avec ce login et ce mot de passe (page de connexion : « Login / Mot de passe », vue) | tenue sur `next` ; à vérifier : P3 (`v0.1.0` n’a pas `preflight.py`, `init` ne demande pas de login) |
| `g3acc` | No agent runs until your agents’ account is signed in for this instance. In the console, open Account and connect it; or in a terminal, run `debussy account login`. / Aucun agent ne tourne tant que le compte de vos agents n’est pas connecté pour cette instance. Dans la console, ouvrez Compte et connectez-le ; ou, dans un terminal, lancez `debussy account login`. | **Essai 324** : sans compte connecté, la session du steward échoue sur « Not logged in · Please run /login » ; `debussy account show` dit `logged out` ; la page Compte de la console dit que les sessions ne peuvent pas tourner et offre « Connecter Claude Code » ; `debussy account login` existe (aide lue). **Le login n’a pas été joué jusqu’au bout** (il passe par le compte du Directeur et son quota). Le nom de l’agent n’est pas écrit : `BANNED` le refuse hors de l’accueil | contrôle : « aucun agent ne tourne » observé ; « connecter » à vérifier de bout en bout |
| `ref` | Concept / Concept | Navigation, titre ou libellé d’interface | sans objet |
| `ref_intro` | Director, instance, Product / Directeur, instance, Product | Page Concepts, introduction (Directeur, instance, Product) ; Gloss. | tenue |
| `g4h` | Create your first board / Créer votre premier board | Navigation, titre ou libellé d’interface | sans objet |
| `g4see` | You see `creating`, the board’s id, then its name. Keep the id: it is what `--board` takes. The board is not ready yet. / Vous voyez `creating`, l’id du board, puis son nom. Gardez l’id : c’est ce que prend `--board`. Le board n’est pas encore prêt. | **Essai 324** : `debussy board create --name "API" --brief …` imprime `creating b0c3s3 « API »: started steward-b0c3s3 run 1` ; `card create --board API` répond « id de board invalide » (l’id est ce que prend `--board`) ; `board create` : `board.py` (« its id is emitted ») | tenue sur `next` ; à vérifier : P3 (`v0.1.0` : `board create --id ID`, sans `--name` seul) |
| `g4ready` | It is ready when its steward has written its file: the board is in `debussy board list`, with its states, and `boards/<id>.toml` is in your instance. Until then, `card create` refuses and says the board is still being created. / Il est prêt quand son steward a écrit son fichier : le board est dans `debussy board list`, avec ses états, et `boards/<id>.toml` est dans votre instance. Avant cela, `card create` refuse et dit que le board est encore en création. | **Essai 324** : tant que le steward n’a pas écrit le fichier, le board n’est pas dans `board list` et `boards/<id>.toml` n’existe pas ; `card create --board <id>` répond « le board … est encore en création : pas encore de carte ». Le board prêt dans la liste avec ses états est vu sur le board de l’instance (`pc7064 … 4 state(s)`), non rejoué sur celui de l’essai (steward échoué, compte non connecté) | observé pour l’attente et le refus ; « prêt = dans la liste + fichier » à vérifier (essai incomplet) ; P3 |
| `g4warn` | This step runs an agent: it spends your quota. / Cette étape fait travailler un agent : elle consomme votre quota. | README « Your agents are sessions under your own … account: they spend your quota » ; l’essai (le steward est un agent) | tenue |
| `g5h` | Create your first card / Créer votre première carte | Navigation, titre ou libellé d’interface | sans objet |
| `g5do` | Once the board is ready, in the console, on your board: New card. Or from a terminal, with the board’s id, not its name: / Quand le board est prêt, dans la console, sur votre board : Nouvelle carte. Ou dans un terminal, avec l’id du board, pas son nom : | `locales board` : `new` « New card » / « Nouvelle carte » ; **Essai 324** : `--board` prend l’id, et le board doit être prêt ; aide corrigée dans `card.py` (« by id ») | tenue (libellés lus dans les fichiers de langue ; non vus dans une console connectée) |
| `ph_id` | board-id / id-du-board | Valeur fictive : l’id imprimé par `board create` | sans objet |
| `g5see` | You see the card on its board, at its first state. Its agent starts on it. / Vous voyez la carte sur son board, à son premier état. Son agent s’y met. | `card.py` (`create`) ; Gloss. Card. « Son agent s’y met » : non vu (essai incomplet) | à vérifier : essai incomplet |
| `g6h` | Answer its question / Répondre à sa question | Navigation, titre ou libellé d’interface | sans objet |
| `g6do` | In the console, open Yours. / Dans la console, ouvrez À vous. | `locales card` : `mine` « Yours » / « À vous » | tenue (fichier de langue) ; à vérifier : non vu dans une console connectée |
| `g6see` | When an agent needs you, it asks, with the options and the one it recommends. Answer it: the decision is yours. / Quand un agent a besoin de vous, il pose sa question, avec les options et celle qu’il recommande. Répondez : la décision vous revient. | README « What it does » (« When an agent needs you, it asks, with the options and the one it recommends ») ; Gloss. Decision (« an agent asks for it, never takes it ») ; page Concepts, « A decision is always yours ». Écrite d’après le code et le README seuls : elle ne dit pas ce qu’on voit à l’écran, car la question d’un agent n’a jamais été vue (essai incomplet) | à vérifier : question non vue |
| `ref_dec` | A decision is always yours / Une décision vous revient toujours | Page Concepts, #card (règle « A decision is always yours ») | tenue |
| `g7h` | Stop, then update / Arrêter, puis mettre à jour | Navigation, titre ou libellé d’interface | sans objet |
| `g7do` | Ctrl-C in the terminal where it runs, or from another terminal in the same folder: / Ctrl-C dans le terminal où elle tourne, ou depuis un autre terminal dans le même dossier : | `start.py` : Ctrl-C, ou `debussy stop` du même dossier. **Essai 324** : `debussy stop` répond `stopped (pid …)` et le `start` se termine, code 0 | tenue |
| `g7do2` | To update: / Pour mettre à jour : | Navigation, titre ou libellé d’interface | sans objet |
| `g7see` | You see `update check` say whether a newer version is published. With an installed Debussy, `update apply` moves your instance to it, and the next `debussy start` runs it. / Vous voyez `update check` dire si une version plus récente est publiée. Avec un Debussy installé, `update apply` passe votre instance à cette version, et le prochain `debussy start` la lance. | **Essai 324** : `debussy update check` répond `up to date (latest 0.1.0)` ; `debussy update apply --help` : « Refused from a checkout » (`checkout.py:174`), donc seul `--help` est joué | tenue pour `check` ; `apply` : aide lue seulement ; à vérifier : P3 |
| `pager_label2` | — / Autres pages | Navigation, titre ou libellé d’interface | sans objet |
| `pg_prev` | — / Page précédente | Navigation, titre ou libellé d’interface | sans objet |
| `pg_home` | — / Retour à | Navigation, titre ou libellé d’interface | sans objet |
| `pg_home_t` | — / L’accueil | Navigation, titre ou libellé d’interface | sans objet |
| `copy` | Copy / Copier | Navigation, titre ou libellé d’interface | sans objet |
| `brand_back` | — / Debussy, page d’accueil | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `c_agent` | Agent / Agent | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `c_board` | Board / Board | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `c_card` | Card / Carte | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `doc_concepts` | — / Concepts | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `f_home` | Home / Accueil | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `foot` | Apache-2.0 · Debussy is the name of this project; the license doesn’t grant it. / Apache-2.0 · Debussy est le nom de ce projet ; la licence ne le concède pas. | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `foot_nav` | — / Site | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `lang_label` | — / Langue | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `nav_docs` | — / Docs | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `skip` | Skip to content / Aller au contenu | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `toc_h` | On this page / Sur cette page | Voir la section « Docs · Concepts » (même clé) | sans objet |
| `toc_label` | — / Sur cette page | Navigation, titre ou libellé d’interface | sans objet |

## Retiré de la page par la carte 288

- Les appels « Star on GitHub » / « Mettre une étoile sur GitHub » (en-tête, héros, dock, fin de séquence, section Installer) : remplacés
  par « Install » et « View on GitHub » (n° 6).
- « Simulated preview: the real video will be recorded on the console » : promesse sans source (n° 10).
- « Answer with the recommendation », « Choose another option » (n° 17) ; « card 38 · 4 runs », « card 41 · 3 runs », « card 44 · 5 runs » (n° 24).
- « A command-line code agent from Anthropic … The README names it. » (n° 33).

## Retiré de la page par la carte 386

- Les quatre blocs sans titre (ex-n° 26 à 29 : questions prêtes à répondre, où vous décidez, l'agent qui apprend, le rythme du quota), remplacés par les cinq piliers (n° 71 à 76).
- « Agents work in small steps you can review one by one » (lede, n° 3) : retiré pour la brièveté, aucun pilier ne le porte.

## Retiré de la page par la carte 327

- La séquence de maquettes (n° 10 à 25 : étiquette « Simulated preview · illustrative examples », « Sped up », note
  « Preview built for this page… », légendes 1 à 8 et libellés des huit scènes) : remplacée par la vidéo filmée (n° 62 à 70).
  Leurs vérifications restent dans l'historique de ce fichier.
