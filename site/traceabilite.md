# Traçabilité de la page

Chaque phrase de la page (`site/src/`, EN dans le HTML, FR dans le dictionnaire de `script.js`) et sa source dans le produit. Le texte FR
traduit le texte EN : le statut vaut pour les deux langues, sauf mention.

**État** : carte 337 (prompt d'installation par agent, branche `card-337` depuis `next`, `5011b9b39`) : les phrases du prompt et de son
bloc (n° 45 à 61, 43 mis à jour) sont lues dans `install.sh`, `core/cli/debussy_cli/instance.py` et `preflight.py` ; rien n'est vu dans
un agent lancé (essai réel : ticket T2). Avant elle, carte 288, branche `card-288` (depuis `next`, `13937cf2`). Reprise de la page de `debussy-site` (carte 252) ; les phrases
inchangées gardent la vérification faite alors sur `next` (`1b1a30e`), les phrases nouvelles ou modifiées (marquées **288**) sont
vérifiées sur cette branche. Rien n'est vu dans une console lancée : tout est lu dans le code, le README, les ADR, le glossaire et
les fichiers de langue de la console.

Statuts : **tenue** (une source du produit dit la même chose) · **à vérifier** (source partielle, ou vraie seulement après un préalable) ·
**sans objet** (texte d'interface qui n'affirme rien).

Sigles : `README` = README.md de la racine ; `Gloss.` = docs/GLOSSARY.md ; `ADR n` = docs/adr/n-*.md ; `locales <couche>` =
core/console/layers/<couche>/i18n/locales/{en,fr}.json.

## Préalables qui conditionnent des statuts

- **P1. Licence.** `LICENSE` (Apache-2.0) est versé avec cette carte. Toute mention « Apache-2.0 » / « open source » est **tenue une fois
  la branche fusionnée**.
- **P2. Dépôt public.** Les liens vers `github.com/jcbianic/debussy` et la commande d'installation sans jeton ne mènent quelque part
  qu'une fois le dépôt public.
- **P3. Version stable.** `install.sh` installe le plus haut tag `vX.Y.Z` publié, aujourd'hui `v0.1.0`. Le rythme du quota (n° 24, 33)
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
| 1 | Focus your attention on what matters. / Concentrez votre attention sur ce qui compte. (h1, image de partage) | README : « answer only the questions that need you » | tenue (slogan, aucun fait) |
| 2 | Direct a team of code agents. Answer only the questions that need you. / Dirigez une équipe d'agents de code. Ne répondez qu'aux questions qui ont besoin de vous. (sous-titre, image de partage ; la seconde phrase seule en fin de séquence) | README, première phrase | tenue |
| 3 | Debussy is open source (Apache-2.0). Agents work in small steps you can review one by one. It runs on your machine. / Debussy est open source (Apache-2.0). Les agents avancent par petites étapes que vous relisez une à une. Il tourne sur votre machine. | README (« small steps you can review one by one », « runs on your machine ») ; `LICENSE` | tenue après P1 |
| 4 | Built by Jean-Christophe Bianic. This is the tool I use to direct my own agents. / Fait par Jean-Christophe Bianic. C'est l'outil avec lequel je dirige mes propres agents. | Déclaration du Directeur | tenue |
| 5 | For developers who already run code agents every day. macOS and Linux. / Pour les développeurs qui font déjà tourner des agents de code tous les jours. macOS et Linux. | Public visé (cadrage) ; `install.sh` (`uname` : Darwin, Linux) | tenue |
| 6 | **288** Install / Installer (bouton principal du héros, de l'en-tête, du dock, de la fin de séquence, légende 8) ; View on GitHub / Voir sur GitHub ; GitHub (en-tête) | Navigation : ancre `#install`, lien du dépôt | sans objet ; liens GitHub après P2 |
| 7 | Apache-2.0 · Debussy is the name of this project; the license doesn't grant it. / Apache-2.0 · Debussy est le nom de ce projet ; la licence ne le concède pas. (pied) | `LICENSE` §6 (Trademarks) ; README, « License » | tenue après P1 |
| 8 | **288** Debussy lets one person direct a team of code agents and answer only the questions that need them. Open source, Apache-2.0. (meta description, `og:description`, `twitter:description` ; FR : description traduite par le script) | README ; `LICENSE` | tenue après P1 |
| 9 | **288** Image de partage (`og.png`) : n° 1, n° 2, « debussy.sh », « Open source · Apache-2.0 » ; texte alternatif « Debussy: direct a team of code agents. Answer only the questions that need you. » | n° 1, 2, 3 ; `BASE_URL` | tenue après P1 |

## La séquence (aperçu simulé)

La page la dit construite pour elle : un libellé d'écran est tenu quand le mécanisme existe, même si l'exemple est inventé.

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 10 | **288** Simulated preview · illustrative examples / Aperçu simulé · exemples illustratifs (étiquette de la scène) | La page elle-même | tenue. Remplace la promesse d'une vraie vidéo, retirée (sans source). |
| 11 | Preview built for this page; examples are illustrative. Shot 2 is sped up. / Aperçu construit pour cette page ; les exemples sont illustratifs. La séquence 2 est accélérée. | La page (`DUR` : la scène 2 dure 6 s) | tenue |
| 12 | Légendes 1 à 7 : What waits for your decision ; Between two decisions, the agents produce ; The question comes with its options and its recommendation ; Every step can be reread ; You set the pace at which the quota is spent ; The decision point is written in the board's file ; A lesson comes in as a PR you merge (et leur FR) | Gloss. *Activity*, *Handler*, *Questionnaire*, *Journal*, *Pacing* ; ADR 0017 D1, 0025, 0035, 0042 D8, 0085 D1 | tenue (la légende 5 : voir P3) |
| 13 | **288** Légende 8 : Install / Installer | Navigation | sans objet |
| 14 | Scène 1 : Yours / À vous ; 5 in progress, Yours: 2… | `locales card` (`mine` : « Yours ») ; `locales instance` (`awaiting` : « Yours: {n} · next → ») | à vérifier : la forme exacte de la console ajoute « · next → » ; maquette |
| 15 | Scène 2 : colonnes et états d'un board (Framing, Building, Delivery ; Plan, Review, Landing…) | Gloss. *Board*, *State*, *Column* ; `docs/examples/self.toml` | à vérifier : board inventé, couvert par n° 11 |
| 16 | Scène 3 : Card 41 · Plan ; framing filed, plan in progress, question for you ; The architect asks ; Paginate /events: cursor or offset? … ; Cursor (recommended), Offset, Both | Gloss. *Card*, *Questionnaire* ; ADR 0025 D3 (options et recommandation) | tenue (l'agent « architecte » est celui d'une instance d'exemple) |
| 17 | **288** Answer / Répondre (le bouton de la question) | `locales card` : `card.rail.answer`, `card.asks.reply` = « Answer » / « Répondre » | tenue. Remplace « Answer with the recommendation » et « Choose another option », absents de la console. |
| 18 | 3 questions · answer as a batch ; Answered: cursor. 2 questions left. / 3 questions · répondre en lot ; Réponse : curseur. Il reste 2 questions. | ADR 0025 D3 bis ; `debussy card answer --batch` | tenue |
| 19 | Scène 4 : Card 41 · traces ; Work graph (DAG) ; journal architect · framing filed … prover · demo filed ; events.py +14 −6 | Gloss. *Artifact*, *Journal*, *Decision* ; ADR 0035, 0053 | tenue (exemple) |
| 20 | Scène 5 : Cost of card 41 · by who worked ; architect, developer, reviewer, prover | `locales card` (`cost.byWho` : « By who worked ») ; ADR 0042 D9 | tenue |
| 21 | Scène 5 : Quota ; 5-hour window 48 % ; Week 31 % ; Pace · Follow the target / Fenêtre de 5 h ; Semaine ; Rythme · Suivre la cible | `locales account` (`target` : « Follow the target » ; fenêtres « 5 hours », « 7 days ») ; ADR 0085 | à vérifier : « Week » / « 5-hour window » ne sont pas les libellés exacts ; P3 |
| 22 | Scène 6 : boards/k7m2qx.toml · in your instance's repository ; extrait TOML ; The board's cycle : Review, Proof, To validate (you decide), Landing | ADR 0017 D1, 0076 D1 ; `docs/examples/self.toml` | tenue (Review et Proof : board inventé, n° 15) |
| 23 | Scène 7 : Versions · developer, v3 → v4 ; cost per card, runs to solve | Gloss. *Version (of an agent)* ; ADR 0042 D9 ; `locales agent` | à vérifier : les barres (v4 moins chère mais plus de runs) restent un arbitrage du Directeur, laissé en l'état |
| 24 | **288** Scène 7 : Learn from its missions ; The missions to read again ; How many 3 ; the most recent, from 1 to 100 ; Open / Apprendre de ses missions ; Les missions à relire ; Combien ; les plus récentes, de 1 à 100 ; Ouvrir | `locales agent` : `learn`, `learn.title`, `learn.among`, `learn.howMany`, `learn.howManyHelp`, `learn.submit` | tenue. Remplace la liste de cartes cochées (« card 38 · 4 runs »…), que la console ne montre pas. |
| 25 | PR · the agent's file · lessons from 3 missions ; yours to merge / PR · le fichier de l'agent · leçons de 3 missions ; à fusionner par vous | ADR 0042 D8, 0067 D1, 0101 D5 ; Gloss. *Request* (carte d'apprentissage) ; `locales agent` (`learn.help` : « Nothing changes without your decision ») | tenue |

## Quatre preuves

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 26 | Questions that arrive ready to answer : When an agent needs you, it asks. The question comes with its options and the one it recommends. Answer several at once: the answers go back as a batch. | Gloss. *Questionnaire* ; ADR 0025 D3, D3 bis ; README « What it does » | tenue |
| 27 | You choose where you decide : Decision points are written in the board's file, in your instance's repository. An agent can ask for a decision. It never takes it. | Gloss. *Condition*, *Decision* ; ADR 0017 D1 ; README | tenue |
| 28 | Agents learn only when you ask : An agent learns only on your request. It rereads its past missions and proposes a change to its own file. The change comes as a pull request. You merge it, or you don't. | ADR 0042 D8, 0101 D5 ; README | tenue (réserve : le board de l'instance doit le permettre) |
| 29 | You set the pace of your quota : Choose to follow a target or to burn through: Debussy holds back what would start when the window you track is over its target. Track the 5-hour window or the 7-day one. | ADR 0085 D1, D6 ; Gloss. *Pacing* ; README | à vérifier : P3 |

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
| 43 | **288** Read the README / Lire le README (vers `#start-a-new-instance`) ; github.com/jcbianic/debussy ; Copy / Copied / Selected ; **337** statuts lus par les lecteurs d'écran : Prompt copied. / Prompt copié. ; Prompt selected: copy it with your keyboard. / Prompt sélectionné : copiez-le au clavier. (pour le bouton du prompt ; « Command copied. » et ses variantes pour les deux étapes) ; Selected / Sélectionnée (étapes à la main, FR) | Navigation | sans objet ; après P2 |
| 45 | **337** Have your agent install it / Faites-le installer par votre agent (titre du bloc du prompt) | — | sans objet |
| 46 | **337** Paste it into a session of your code agent. It checks the requirements, asks you before installing any of them and before creating the instance, then hands back to you: `debussy start` runs in your own terminal, where you choose your login and password. / Collez-le dans une session de votre agent de code. Il vérifie les prérequis, vous demande avant d'en installer un et avant de créer l'instance, puis vous rend la main : `debussy start` se lance dans votre propre terminal, où vous choisissez votre login et votre mot de passe. (note ; FR seulement : Le prompt est en anglais ; votre agent vous répond en français.) | Prompt, étapes 2, 3 et 5 (n° 52, 55, 59 à 61) ; `preflight.py` (« no Director has a login », le login se choisit au premier `start` dans un terminal) ; ADR 0107 ; cadrage 337, décision 4 (prompt en anglais seul, réponse dans la langue du Directeur) | tenue après P5 |
| 47 | **337** Or by hand / Ou à la main (titre des deux étapes) | — | sans objet |
| 48 | **337** « Install Debussy on this machine for me. » (prompt, texte anglais seul sur les deux langues, copié tel qu'affiché : garde du build) | Consigne à l'agent ; cadrage 337, décision 4 | sans objet (consigne) |
| 49 | **337** « Speak to me in the language I write to you in. » | Consigne à l'agent ; cadrage 337, décision 4 | sans objet (consigne) |
| 50 | **337** « 1. Check this is macOS or Linux; otherwise stop and tell me. » | `install.sh` l. 23 (`*) fail "… is not supported: Debussy installs on macOS and Linux"`) : l'installeur s'arrête aussi, l'agent le dit | tenue |
| 51 | **337** « 2. Run: `curl -fsSL … \| sh` » (la commande du n° 39, une seule constante `INSTALL` ; le prompt est construit à partir d'elle) | README « Install » ; en-tête de `install.sh` | tenue après P2 ; à vérifier : P4 |
| 52 | **337** « If it lists things "still to install", tell me what they are and ask before installing each one. » | `install.sh` l. 58-60 (`say "still to install before \`debussy start\`:$missing"`) ; règle de Debussy : un agent demande une décision, il ne la prend pas | tenue |
| 53 | **337** « If node is older than 22, tell me and ask before upgrading it. » | README Requirements (Node 22) ; `install.sh` l. 58 vérifie que `node` est présent (`has node`), pas sa version : la ligne comble ce trou (ajout du plan, pas du premier jet du cadrage) | tenue |
| 54 | **337** « If debussy is not found afterwards, run `uv tool update-shell` and use ~/.local/bin/debussy for now. » | Conditionnée sur le fait, pas sur un message : sans `uv`, `install.sh` l. 49 ajoute `~/.local/bin` au PATH du script seul, `uv tool install` (l. 54) y dépose `debussy`, et le message de la l. 62 n'est jamais affiché, alors que le shell de l'agent ne connaît pas `debussy`. `uv tool update-shell` : message de la l. 62 | tenue |
| 55 | **337** « 3. Ask me, and wait for my answers: the instance's name, its Product (the GitHub repository it moves forward, owner/name), and the folder to create it in. » | `instance.py` (`--name`, `--product OWNER/NAME`, `--folder`) ; Gloss. *Product* ; cadrage 337, décision 3 | tenue |
| 56 | **337** « 4. Run: `debussy init --name "<name>" --product <owner/name> --folder <folder> --language <fr if I write to you in French, en otherwise>` » | `instance.py` l. 11 (`--language fr\|en`, rien d'autre ; `de` sort en code 2) ; `--folder` est relatif au dossier courant de l'agent | tenue après P5 |
| 57 | **337** « It prints "created in <absolute path>", then exits with code 1: that is expected, the instance is created. » | `instance.py` l. 139 (`created in {folder}`) et l. 118-121 (l'instance est créée avant la sortie) ; `preflight.py` (`ensure` sort en code 1) ; ADR 0107 | tenue après P5 |
| 58 | **337** « Its message is either "no Director has a login", or that the code agent is not found by this shell: then tell me, I have to install it before I start. » | `preflight.py` l. 35-43 (l'agent de code est testé avant le login : « is not found by this shell ») et l. 56 (« no Director has a login ») | tenue après P5 |
| 59 | **337** « 5. Do not run `debussy start`. » | `preflight.py` (« qui tape le mot de passe est celui qui s'en sert ») ; cadrage 337, décision 2 (`start` tourne en continu) | tenue |
| 60 | **337** « Tell me to run `cd <absolute path> && debussy start` in my own terminal (a new one if debussy was not found afterwards). » | README « Start a new instance » ; `install.sh` l. 62 (un terminal déjà ouvert ne connaît pas `debussy`) | tenue après P5 |
| 61 | **337** « It asks for my login and password, which only I should type, then prints the console's address. » | `preflight.py` (`_ask_login`) ; README « Start a new instance » | tenue après P5 |

## 404

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 44 | **288** Page not found. This address leads nowhere on Debussy's site. Back to the home page. / Page introuvable. Cette adresse ne mène nulle part sur le site de Debussy. Retour à l'accueil. | — | sans objet |

## Retiré de la page par la carte 288

- Les appels « Star on GitHub » / « Mettre une étoile sur GitHub » (en-tête, héros, dock, fin de séquence, section Installer) : remplacés
  par « Install » et « View on GitHub » (n° 6).
- « Simulated preview: the real video will be recorded on the console » : promesse sans source (n° 10).
- « Answer with the recommendation », « Choose another option » (n° 17) ; « card 38 · 4 runs », « card 41 · 3 runs », « card 44 · 5 runs » (n° 24).
- « A command-line code agent from Anthropic … The README names it. » (n° 33).
