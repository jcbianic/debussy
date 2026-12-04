# Traçabilité de la page

Chaque phrase de la page (`site/src/`, EN dans le HTML, FR dans `site/src/fr.json`) et sa source dans le produit. Le texte FR
traduit le texte EN : le statut vaut pour les deux langues, sauf mention.

**État** : carte 324, branche `card-324` (depuis `next`, `4b112b7b9`). Page reprise de `debussy-site` (carte 252) et des cartes 288, 324 et 337 ; les phrases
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
| 6 bis | **324** Docs / Docs (lien de l’en-tête, vers la page Concepts) | Navigation : `docs/concepts/index.html` | sans objet |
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
| 43 bis | **324** Get started / Prise en main (bouton principal, vers `docs/get-started/index.html`, à côté de « Read the README » désormais sans flèche) ; les titres d’étape 1 et 2 tiennent dans un `<span data-t>` (`s1h`, `s2h`) pour que le `code` reste d’un seul tenant à 360 px | Navigation : `docs/get-started/index.html` | sans objet |

## 404

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 44 | **288** Page not found. This address leads nowhere on Debussy's site. Back to the home page. / Page introuvable. Cette adresse ne mène nulle part sur le site de Debussy. Retour à l'accueil. | — | sans objet |

## Docs · Concepts

Page `docs/concepts/index.html` (`site/src/docs/concepts.html`, cadre `docs/frame.html`). La colonne # porte la clé de `fr.json` ; un test
(`test_site.py`) vérifie que chaque clé de la page est citée ici. Sont recopiés du dépôt, ligne pour ligne, les extraits de
`docs/examples/self.toml` et du template d’agent `card-handler.toml` (test des extraits). Les mots que le glossaire retire (ticket,
task, workflow, pipeline, kanban, role, orchestrator, worker et leurs formes FR) sont refusés par le build, EN comme FR.

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| `doc_concepts` | Concepts / Concepts | Navigation, titre ou libellé d’interface | sans objet |
| `c_lede` | Three words carry Debussy: the board, the card and the agent. Read them before you open the console. / Trois mots portent Debussy : le board, la carte et l’agent. Lisez-les avant d’ouvrir la console. | Navigation, titre ou libellé d’interface | sans objet |
| `toc_h` | On this page / Sur cette page | Navigation, titre ou libellé d’interface | sans objet |
| `c_board` | Board / Board | Navigation, titre ou libellé d’interface | sans objet |
| `c_card` | Card / Carte | Navigation, titre ou libellé d’interface | sans objet |
| `c_agent` | Agent / Agent | Navigation, titre ou libellé d’interface | sans objet |
| `c_intro1` | You are the Director / Vous êtes le Directeur : vous portez l’intention et vous prenez les décisions. Debussy tourne pour une instance, un dépôt à elle qui contient vos boards et vos agents. | Gloss. Director, Instance, Product | tenue |
| `c_intro2` | The instance moves one Product / L’instance fait avancer un Product : le dépôt sur lequel vos agents travaillent et livrent. | Gloss. Director, Instance, Product | tenue |
| `b_def` | A board gives a card’s states their meaning. It is a file of your instance, and you edit it. / Un board donne un sens aux états d’une carte. C’est un fichier de votre instance, et vous l’éditez. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do_h` | What you write in it / Ce que vous y écrivez | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do1` | The states / Les états par lesquels passe une carte, et les colonnes qui les regroupent. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do2` | What it takes to enter each state: an artifact deposited, or a decision of yours. These are your decision points / Ce qu’il faut pour entrer dans chaque état : un artefact déposé, ou une décision de votre part. Ce sont vos points de décision. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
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
| `k_has2` | Artifacts / Des artefacts : les fichiers et les liens déposés sur elle, comme un cadrage, une démo ou une pull request. | Gloss. Card (« jamais détruite, seulement archivée »), Director’s wait | tenue |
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
| `a_ex_read` | The board above gives it its post: handler = { agents = "card-handler", … }. The instructions are written in French; the English is a translation. / Le board ci-dessus lui donne son poste : handler = { agents = "card-handler", … }. Ses consignes sont écrites en français ; l’anglais en est une traduction. | Gloss. Agent template ; `docs/examples/self.toml` (`handler = { agents = "card-handler", … }`) | tenue |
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
| `doc_concepts_meta` | The three words that carry Debussy: the board, the card and the agent, and what you do with each. / Les trois mots qui portent Debussy : le board, la carte et l’agent, et ce que vous faites de chacun. | Navigation, titre ou libellé d’interface | sans objet |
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
