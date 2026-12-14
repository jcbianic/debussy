# Traçabilité de la page

Chaque phrase de la page (`site/src/`, EN dans le HTML, FR dans `site/src/fr.json`) et sa source dans le produit. Le texte FR
traduit le texte EN : le statut vaut pour les deux langues, sauf mention.

**État** : passe **R1** (relecture par un panel de lecteurs, décembre 2026, hors carte) pour le sous-titre, les boutons du héros, les trois lignes sous le film, la section « What Debussy does » (n° 77 à 81), les cinq piliers, la section « Before you trust it » (n° 82 à 88), les prérequis et les notes d'installation (n° 2 à 9, 32 à 37, 40, 42, 41 ter, 46, 57, 61, 72 à 76), et les clés de Concepts et de Prise en main marquées R1 ; les pages « Review and decide », « Your board’s file », « Your agents », « Day to day », « Limits and trust » et le blog ont chacune leur section, écrite et vérifiée sur la branche de `next` (vérification dans le code, pas dans une console lancée). Avant R1 : carte 416 pour les deux boutons du héros, le prompt à embranchement et l'étape « Or run an existing instance » (n° 6, 6 ter, 41 bis, 41 ter, 46, 47, 48, 55, 55 bis, 56, 59, 59 bis) ; carte 386 pour le héros et les cinq piliers (n° 1, 2, 3, 8, 9, 71 à 76) ; carte 327 pour la vidéo du héros (section « La vidéo de la console ») ; sinon carte 324, branche `card-324` (depuis `next`, `4b112b7b9`). Page reprise de `debussy-site` (carte 252) et des cartes 288, 324 et 337 ; les phrases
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
| 2 | **R1** Your code agents do the work and wait for your verdict at the steps you chose. / Vos agents de code font le travail et attendent votre verdict aux étapes que vous avez choisies. (sous-titre, image de partage) | Gloss. *Gate* (« open when all hold, else held by … the Director ») ; `cycle/model.py` (`green`) ; README (« an agent can ask for it, never take it ») | tenue |
| 3 | **R1** Debussy is open source (Apache-2.0) and runs on your machine. It is young: its version is still below 1.0. / Debussy est open source (Apache-2.0) et tourne sur votre machine. Il est jeune : sa version est encore sous la 1.0. | README ; `LICENSE` ; tags publiés `v0.1.0`, `v0.2.0`, `v0.3.0-nightly.*` | tenue après P1 |
| 4 | **R1** I’m Jean-Christophe Bianic. I built Debussy to direct my own agents, and Debussy is developed with Debussy. / Je suis Jean-Christophe Bianic. J’ai construit Debussy pour diriger mes propres agents, et Debussy se développe avec Debussy. | Déclaration du Directeur ; `AGENTS.md` (« the instance that develops Debussy », ADR 0061) ; les pull requests de `next` (« Carte 518 … ») | tenue |
| 5 | **R1** For developers who already run code agents every day, on macOS or Linux. / Pour les développeurs qui font déjà travailler des agents de code tous les jours, sur macOS ou Linux. | Public visé (cadrage) ; `install.sh` (`uname` : Darwin, Linux) | tenue |
| 6 | **288** Install / Installer (bouton de l'en-tête et du dock ; **416** plus celui du héros, voir 6 ter) ; View on GitHub / Voir sur GitHub ; GitHub (en-tête) | Navigation : ancre `#install`, lien du dépôt | sans objet ; liens GitHub après P2 |
| 6 bis | **324** Docs / Docs (lien de l’en-tête, vers la page Concepts) | Navigation : `docs/concepts/index.html` | sans objet |
| 6 ter | **R1** Install Debussy / Installer Debussy (`cta_new`, bouton principal du héros) ; I already have an instance / J’ai déjà une instance (`cta_existing`, bouton secondaire) ; les deux vers `#install`. Le panel ne comprenait pas « instance » dans un bouton : le premier ne la nomme plus, le second s’adresse à qui en a déjà une | README « Start a new instance » et « Run an existing instance » | sans objet (navigation) |
| 7 | Apache-2.0 · Debussy is the name of this project; the license doesn't grant it. / Apache-2.0 · Debussy est le nom de ce projet ; la licence ne le concède pas. (pied) | `LICENSE` §6 (Trademarks) ; README, « License » | tenue après P1 |
| 8 | **R1** Control what matters. The rest runs itself: your code agents do the work and wait for your verdict at the steps you chose. Open source, Apache-2.0. (meta description, `og:description`, `twitter:description` ; FR : `meta`) | n° 1, n° 2 ; `LICENSE` | tenue après P1 |
| 9 | **R1** Image de partage (`og.png`, refaite) : la marque, n° 1 et n° 2 en anglais, rien d’autre ; texte alternatif « Debussy: control what matters. The rest runs itself. » | n° 1, 2 ; `OG_ALT` | tenue (slogan, aucun fait) |


## Ce que fait Debussy (passe R1)

La section `#what` de l’accueil, entre le héros et les piliers : ce qu’est Debussy, une carte racontée de bout en bout, les deux dépôts,
et pourquoi l’outil existe. Le panel la demandait : « How you stay in control » expliquait le contrôle avant la chose.

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 77 | **R1** What Debussy does. / Ce que fait Debussy. (`what_h`) | — | sans objet |
| 78 | **R1** Debussy is a board for your code agents, served on your machine. Each piece of work is a card. An agent takes the card and does the work in sessions of your code agent. In the board’s file, you mark the steps where the card must stop and wait for you. (`what_a`) | Gloss. *Board*, *Card*, *Handler*, *Session*, *Gate* ; README | tenue |
| 79 | **R1** Say you write a card, Paginate /events. Its agent reads the code, files a framing and asks you one question: cursor or offset? It recommends cursor and says why. You answer in the console. The agent builds, files a demo, and stops again before its pull request lands, because that is where your board says you decide. (`what_b`) | Exemple illustratif, le même que la page Concepts (carte 41) ; ses étapes sont celles de `docs/examples/self.toml` (cadrage, décision, démo, décision avant `landing`) ; questionnaire : `artifact/model.py` (`recommend`, `why`) | tenue (exemple) |
| 80 | **R1** Two repositories are involved. Your code is the Product: the agents work on it with git, as you would. Your way of working lives in a repository of its own, the instance: the board’s file, the agents’ files, the version of Debussy it runs. You are the Director, the person who decides. (`what_c`) | Gloss. *Instance*, *Product*, *Director* ; ADR 0063 (« Le travail construit est celui des agents, qui connaissent git et gh » ; jamais sur le Product) ; ADR 0015 | tenue |
| 81 | **R1** I built it when I no longer knew what I had asked my agents, where, or how far they had got. Now each card says it, and each decision I took is written on it. (`what_d`) | Déclaration du Directeur ; ADR 0101 (« Le Directeur ne savait plus ce qu’il avait demandé, où, ni où cela en était ») ; Gloss. *Journal*, *Decision* | tenue |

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
| 72 | **R1** Your process is a file you can read (`file_h`) : States, card types and agents are TOML files in the instance’s repository. You read them, diff them and review them like code (`file_a`). Agents keep no memory between cards. Asked to learn, an agent proposes a change to its own file, as a pull request you merge or not (`file_b`). FR : « fichiers texte », le test refuse « toml » dans les piliers français | ADR 0017 (« boards/<id>.toml dans le dépôt de l’instance ») ; ADR 0042 D8 (« aucune mémoire d’une affectation à l’autre », « la leçon entre par la PR que le Directeur fusionne ») ; `card/births.py` (l’apprentissage refusé à qui n’est pas Directeur) | tenue ; la PR est la convention du board de l’instance (`docs/examples/self.toml`), pas une garantie du core : dit sur la page Your agents |
| 73 | **R1** Cards move without you (`drive_h`) : Each card type has its agent. It does the work, files what it made on the card and moves the card on (`drive_a`). Routines open cards at an interval you set. Follow your quota’s pace, and new runs wait while you spend it faster than time passes (`drive_b`) | Gloss. *Handler*, *Routine* (`every` de 1 min à 7 j, `board/grammar.py`) ; ADR 0085 ; `account/model.py` (`window_target`, `TOLERANCE`, `pacing_holds`) ; `session/barriers.py` (retient ce qui démarrerait, ne coupe rien) | tenue ; un type sans poste laisse ses cartes à la main (ADR 0042 D3) |
| 74 | **R1** The work stops where you decide (`gate_h`) : Mark in the board’s file the steps that need your verdict. The agent works freely in between and waits for you there (`gate_a`). It brings its options and the one it recommends. Debussy refuses that decision to every agent: it is yours, and you can answer several at once (`gate_b`) | `cycle/model.py` (`green`) ; `card/lines.py` (`DIRECTOR_ONLY`) ; `card/model.py` (`Bash(debussy card decide *)` refusé à la session) ; `card/views.py` (`Answers`) ; ADR 0018 (une garde contre l’erreur, pas une frontière : dit dans « Before you trust it ») | tenue ; `recommend` est facultatif dans la grammaire des questions |
| 75 | **R1** You see what happened, and who did it (`view_h`) : Each card keeps a journal of who did what, in order. Lines are only added: the ledger refuses to rewrite or delete one (`view_a`). Each session of an agent keeps its trace: what it said, the tools and commands it ran, the files it edited (`view_b`) | `journal/__init__.py` (deux déclencheurs SQL refusent UPDATE et DELETE) ; `session/trace.py`, `session/stream.py` | tenue ; « qui » est déclaré, jamais prouvé (ADR 0018) |
| 76 | **R1** What the agents make stays on the card (`kept_h`) : Framing, screenshots, prototype, pull request: each piece is filed on the card. A new deposit makes a new version and keeps the old one (`kept_a`). Your decision is tied to the version you read. If the agent deposits again afterwards, the decision no longer counts and the step waits for you again (`kept_b`) | Gloss. *Artifact*, *Decision* (« fresh ») ; ADR 0060 (« Une décision est fraîche si sa ligne vient après le dernier dépôt ») ; `cycle/model.py` | tenue ; `card prune` peut retirer les fichiers des anciennes versions d’une carte finie |

## Avant de lui faire confiance (passe R1)

La section `#know` de l’accueil, juste avant les prérequis : ce que le panel cherchait sans le trouver (maturité, coût, ce que font les
agents sur la machine, la panne, le partage). Le détail est la page « Limits and trust ».

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 82 | **R1** Before you trust it. / Avant de lui faire confiance. (`know_h`) | — | sans objet |
| 83 | **R1** Debussy is young. A file’s form can change from one version to the next: Debussy then refuses the old form, and `debussy update notes` says what to change. (`know1`) | `AGENTS.md` (« What an agent can do, it does », « A pull request that makes the core refuse what a published version read writes its note ») ; `runtime/notes.toml` ; `checkout.py` (`update notes`) | tenue |
| 84 | **R1** Agents run under your own code agent account and spend its quota. Creating a board already runs one. Four runs at most at a time, by default. (`know2`) | README (« they spend your quota ») ; `board/service.py` (le steward naît à `board create`) ; `session/__init__.py` (`DEBUSSY_CAP`, 4) | tenue |
| 85 | **R1** Agents run as your system user and, by default, do not ask before each command. An agent’s file can narrow its tools. Debussy’s rules catch an agent’s mistake; they are not a sandbox. (`know3`) | `session/__init__.py` (`DEBUSSY_PERMISSION_MODE`, défaut `bypassPermissions`) ; `agent/identity.py` (`allowed_tools`, `disallowed_tools`) ; ADR 0018 D2-D3 | tenue |
| 86 | **R1** A run cut by the quota, or by your laptop going to sleep, waits and resumes. Otherwise you tell the card’s agent what is wrong, relaunch it, or pause the card or the whole board. (`know4`) | ADR 0094, ADR 0122 ; `session/model.py` (`Cut` : « quota », « sleep ») ; `card tell`, `card relaunch`, `card pause`, `board capacity --pause` (`help.txt`) | tenue |
| 87 | **R1** Several Directors can share an instance: one machine holds the cards and serves the console on your private network, and the others are invited. (`know5`) | ADR 0106, ADR 0107 ; `director invite` ; `kernel/instance.py` (`[listen] address`, une adresse privée ; publique refusée) | tenue |
| 88 | **R1** Limits and trust, in detail / Limites et confiance, en détail (`know_more`, vers `docs/limits/index.html`) ; Blog / Blog (`nav_blog`, en-tête de l’accueil et des pages du cadre) | Navigation | sans objet |

## What you need / Avant d'installer

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 30 | What you need. / Avant d'installer. | — | sans objet |
| 31 | macOS or Linux. Windows is not supported: the installer stops there. | `install.sh` (`*) fail "… is not supported"`) ; README Requirements | tenue |
| 32 | **R1** Node 22 with pnpm, and git. The GitHub CLI `gh` to arm cards from issues and follow pull requests. | README Requirements ; `install.sh` (`has git`, rappel de node et pnpm) ; `git/github.py` (`gh`) | tenue |
| 33 | **R1** Claude Code, installed. `debussy start` refuses to run without it. Each instance signs in to its own account, from the console’s Account page. Agents are its sessions: they spend that account’s quota. | `preflight.py` (`ensure` : sortie 1 sans `claude` ; le compte n’est qu’un avertissement) ; `kernel/settings.py` (`.claude-instance/`, un compte par instance) ; `locales account` (« Account » / « Compte ») ; README | tenue |
| 34 | Debussy installs `uv` for you if it is missing. | `install.sh` | tenue |
| 35 | **R1** Your code goes to the model provider through your code agent, as it does today. Debussy uploads none of it and keeps none of your code agent’s credentials. | Gloss. *Account* (« keeps no token of ») ; ADR 0020 ; aucun envoi de code par Debussy dans `core/` (ses appels : GitHub, la bibliothèque de templates, npm au premier build) | tenue ; ce n’est pas un audit réseau |
| 36 | **R1** The console listens on `127.0.0.1` unless you give it an address on your private network. Debussy has no telemetry: there is none in its code. | `kernel/instance.py` (`[listen] address`) ; `stack.py` (`--listen`, adresse publique refusée) ; `nuxt.config.ts` (`telemetry: false`) ; aucune bibliothèque de télémétrie dans `core/` | tenue |
| 37 | **R1** The console speaks English and French; `debussy init` asks which one it opens in. | `locales */en.json`, `fr.json` ; `instance.py` (`init` demande « Language of the console (fr or en) ») | tenue |

## Installer

| # | Texte EN / FR | Source | Statut |
|---|---|---|---|
| 38 | Install. / Installer. | — | sans objet |
| 39 | **288** 1 · Install the `debussy` command / Installer la commande `debussy` ; `curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh \| sh` | README « Install » (même commande, mot pour mot ; une seule constante `INSTALL` dans `build.py`) ; en-tête de `install.sh` | tenue après P2 ; à vérifier : P4 |
| 40 | **R1** It installs the `debussy` command and says what is still missing from the requirements. It installs the latest release. / Elle installe la commande `debussy` et dit ce qui manque encore parmi les prérequis. Elle installe la dernière version publiée. | README « Install » ; `install.sh` (le plus haut tag `vX.Y.Z`) | tenue |
| 41 | **288** 2 · Start a new instance / Lancer une nouvelle instance ; `debussy init --name "My instance" --product owner/repo --folder my-instance` puis `cd my-instance && debussy start` | README « Start a new instance », titre et commandes mot pour mot | tenue |
| 42 | **R1** `--product` is the GitHub repository your agents will work on. The first `start` installs and builds the console, then prints its link. Open it and create your login there. / `--product` est le dépôt GitHub sur lequel vos agents vont travailler. Le premier `start` installe et construit la console, puis affiche son lien. Ouvrez-le et créez-y votre login. | `instance.py` (`--product` : « the repository it moves forward, owner/name ») ; `stack.py` (`pnpm install`, build) ; `preflight.py` (sur un siège local, le lien `/login#<clé>` ; la console fonde le premier login, ADR 0107) | tenue |
| 41 bis | **416** 3 · Or run an existing instance / Ou lancer une instance existante (`s3h`) ; `git clone <the instance’s repository> my-instance` puis `cd my-instance && debussy start` | README « Run an existing instance » (`git clone <the instance's repository> && cd <it>`, `debussy start`) ; le dossier `my-instance` est celui de l'étape 2 | tenue (essai du cadrage 416 : clone d'une instance, `start` passe à la version épinglée) |
| 41 ter | **R1** The repository holds the instance’s files: its boards, its agents, the version of Debussy it runs. Cards and logins are not in git. They live on the machine that runs the instance: on yours, you are its first Director. / Le dépôt contient les fichiers de l’instance : ses boards, ses agents, la version de Debussy qu’elle fait tourner. Les cartes et les logins ne sont pas dans git. Ils vivent sur la machine qui fait tourner l’instance : sur la vôtre, vous êtes son premier Directeur. | ADR 0015 (« L’état de l’instance vit hors de son dépôt ») ; `kernel/settings.py` (`~/.local/state/debussy/<id>`) | tenue |
| 43 | **288** Read the README / Lire le README (vers `#start-a-new-instance`) ; github.com/jcbianic/debussy ; Copy / Copied / Selected ; **337** statuts lus par les lecteurs d'écran : Prompt copied. / Prompt copié. ; Prompt selected: copy it with your keyboard. / Prompt sélectionné : copiez-le au clavier. (pour le bouton du prompt ; « Command copied. » et ses variantes pour les deux étapes) ; Selected / Sélectionnée (étapes à la main, FR) | Navigation | sans objet ; après P2 |
| 45 | **337** Have your agent install it / Faites-le installer par votre agent (titre du bloc du prompt) | — | sans objet |
| 46 | **R1** Paste it into a session of your code agent. It checks the requirements and asks you before installing any of them, then whether you start a new instance or run an existing one. It hands back to you before the end: you run `debussy start` in your own terminal, and create your login and password in the console it opens. (FR ajoute : Le prompt est en anglais ; votre agent vous répond en français.) | Le prompt (n° 48 à 61) ; `preflight.py` (le premier login fondé dans la console, ADR 0107) | tenue |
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
| 57 | **R1** « It prints "created in <absolute path>". If it then says the code agent is not found by this shell, tell me: I have to install it before I start. » (remplace les n° 57 et 58) | `instance.py` (`said` : « created in {folder} » ; `init` finit sur `preflight.ensure`, qui sort en 1 sans l’agent de code, et sur la ligne `next:`) | tenue |
| 58 | **R1** fondu dans le n° 57 : `init` ne s’arrête plus sur « no Director has a login » (le premier login se crée dans la console) | `preflight.py` (docstring, carte 413) | sans objet |
| 59 bis | **416** « 5. If it is an existing one: ask me, and wait for my answers: the instance's repository and the folder to clone it into. Run: git clone <repository> <folder> » | README « Run an existing instance » (`git clone <the instance's repository>`) ; Gloss. *Instance* ; cadrage 416, décision « Instance existante » : le dépôt de l'instance, jamais celui du produit (garde : `test_an_existing_instance_is_cloned_from_its_own_repository_never_the_products`) | tenue (essai du cadrage 416 : clone puis `start` dans un terminal) |
| 59 | **337** « 6. Do not run `debussy start`. » (n° 5 jusqu'à la carte 416) | `preflight.py` (« qui tape le mot de passe est celui qui s'en sert ») ; cadrage 337, décision 2 (`start` tourne en continu) | tenue |
| 60 | **337** « Tell me to run `cd <absolute path> && debussy start` in my own terminal (a new one if debussy was not found afterwards). » | README « Start a new instance » ; `install.sh` l. 62 (un terminal déjà ouvert ne connaît pas `debussy`) | tenue après P5 |
| 61 | **R1** « it prints the console's address, where I create my login and password, which only I should type. » | `preflight.py` (`door` : le lien `/login#<clé>` ; `first_login` ne demande rien sur un siège local avec console) ; README « Start a new instance » | tenue |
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
| `c_intro1` | **R1** You are the Director: the person who decides. Debussy runs for an instance, a git repository of its own that holds your boards and your agents as files. / Vous êtes le Directeur : celui ou celle qui décide. Debussy tourne pour une instance, un dépôt git à part qui contient vos boards et vos agents, sous forme de fichiers. | Gloss. *Director*, *Instance* ; ADR 0015 | tenue |
| `c_intro2` | **R1** Each instance serves one Product: the repository of code your agents work on. Debussy itself writes nothing there; the agents change it with git, as you would. / Chaque instance sert un Product : le dépôt de code sur lequel travaillent vos agents. Debussy lui-même n’y écrit rien ; les agents le modifient avec git, comme vous le feriez. | Gloss. *Product* ; ADR 0063 (« jamais sur le Product ») | tenue |
| `b_def` | A board gives a card’s states their meaning. It is a file of your instance, and you edit it. / Un board donne un sens aux états d’une carte. C’est un fichier de votre instance, et vous l’éditez. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do_h` | What you write in it / Ce que vous y écrivez | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do1` | The states / Les états par lesquels passe une carte, et les colonnes qui les regroupent. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do2` | What it takes to enter each state: an artifact deposited, or a decision of yours. These are your decision points / Ce qu’il faut pour entrer dans chaque état : un artefact déposé, ou une décision de votre part. Ce sont vos points de décision. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` ; lien vers #artifact | tenue |
| `b_do3` | The card types / Les types de carte qu’il accepte, et l’agent qui fait avancer chaque type. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_do4` | Its steward / Son steward : l’agent qui veille sur le board et tient son fichier. | Gloss. Board, Card type, Steward ; `docs/examples/self.toml` | tenue |
| `b_keep` | **R1** Edit the file and the board changes at Debussy’s next pass. A file with a mistake is refused, and the board keeps its last valid definition. / Éditez le fichier, et le board change au passage suivant de Debussy. Un fichier qui contient une erreur est refusé, et le board garde sa dernière définition valide. | ADR 0017 (« Un fichier édité en une erreur ne laisse donc jamais un board sans ses états ») ; `instance.py` (lecture à la passe) | tenue |
| `ex_h` | Example / Exemple | Navigation, titre ou libellé d’interface | sans objet |
| `b_ex_where` | extract · in your instance’s repository / extrait · dans le dépôt de votre instance | `docs/examples/self.toml` (en-tête : « sous `boards/self.toml` ») | tenue |
| `b_ex_name` | "Self-improvement" / "Auto-amélioration" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l1` | "Framing" / "Cadrage" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l2` | "Building" / "Construction" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l3` | "To validate" / "À valider" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_l4` | "Landing" / "Atterrissage" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_c` | # … the delivered and closed states, the columns / # … les états Livrée et Fermée, les colonnes | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `b_ex_read` | **R1** from lists where a card may come from. when lists what it needs to enter, and all of it must hold. A decision is a decision point: there, the card waits for you. demanded holds what you asked to see first. / from dit d’où une carte peut venir. when dit ce qu’il lui faut pour entrer, et tout doit tenir. Une decision est un point de décision : là, la carte vous attend. demanded tient ce que vous avez demandé à voir d’abord. | Gloss. *Gate* (« open when all hold ») ; `docs/examples/self.toml` ; `board/grammar.py` | tenue |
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
| `d_lives` | **R1** A deposit is never rewritten: a new one makes a new version and the previous one stays readable, unless you prune a finished card. Your decision is tied to the version it judged: a later deposit asks you again. / Un dépôt n’est jamais réécrit : un nouveau fait une nouvelle version et la précédente reste lisible, sauf si vous élaguez une carte finie. Votre décision porte sur la version qu’elle a jugée : un dépôt plus récent vous la redemande. | Gloss. Artifact (« appended and never rewritten ») ; ADR 0060 (fraîcheur, versions) ; `card prune` | tenue |
| `d_do_h` | What you do with it / Ce que vous en faites | Gloss. Mark, Demand, Decision ; ADR 0044, 0113 ; libellés des marques tirés de la console | tenue |
| `d_do` | **R1** You read it and answer its questionnaires. You mark a capture Looks right or Needs adjusting: the mark moves no card. You take the decision that judges it. Before a step, you can ask for an artifact it does not require, a demo for instance: the card then waits for it. / Vous le lisez et répondez à ses questionnaires. Vous marquez une capture Conforme ou À ajuster : la marque ne déplace aucune carte. Vous prenez la décision qui le juge. Avant une étape, vous pouvez demander un artefact qu’elle n’exige pas, une démo par exemple : la carte l’attend alors. | Gloss. *Captures*, *Mark*, *Demand* ; ADR 0044 ; `card demand` ; `locales card` | tenue |
| `d_ex_where` | extract · your board’s file / extrait · le fichier de votre board | `docs/examples/self.toml` ; Gloss. Artifact | tenue |
| `d_ex_l1` | "The framing" / "Le cadrage" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `d_ex_l2` | "The PR" / "La PR" | `docs/examples/self.toml` (étiquettes d’origine en FR ; l’EN les traduit) | tenue |
| `d_ex_read` | Without form, it is a file. A board’s when names it by its id. / Sans form, c’est un fichier. Le when d’un board le nomme par son id. | `docs/examples/self.toml` ; Gloss. Artifact ; `board/grammar.py` (forme par défaut `file`) | tenue |
| `a_def` | **R1** An agent is a file of your instance: its instructions, the tools it may use, its model and how hard that model thinks. When it works, Debussy runs your code agent with those settings. It is not a process that keeps running. / Un agent est un fichier de votre instance : ses consignes, les outils qu’il peut utiliser, son modèle et l’effort de réflexion de ce modèle. Quand il travaille, Debussy lance votre agent de code avec ces réglages. Ce n’est pas un processus qui tourne en permanence. | Gloss. *Agent* (« not a running process ») ; `agent/identity.py` (`instructions`, `allowed_tools`, `model`, `effort`) ; ADR 0067 | tenue |
| `a_posts_h` | The posts it holds / Les postes qu’il tient | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_post1` | The handler / Le handler d’un type de carte : il fait avancer chaque carte de ce type. | Gloss. Agent, Handler, Steward (ADR 0042, 0067, 0073, 0074) | tenue |
| `a_post2` | **R1** The steward of a board: it writes the board’s file from your brief, then looks after it. You can edit the file too. / Le steward d’un board : il écrit le fichier du board à partir de votre brief, puis veille sur lui. Vous pouvez aussi éditer ce fichier. | Gloss. *Steward* ; ADR 0017 (« la session fait tout »), ADR 0074 ; `board edit` | tenue |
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
| `g3see` | **R1** You see init say where it created the instance, then start install and build the console and end on a link that ends in /login# and a key. Open it: the console asks you to Create the first login, with a name and a password of 12 characters at least. / Vous voyez init dire où il a créé l’instance, puis start installer et construire la console et finir sur un lien qui se termine par /login# et une clé. Ouvrez-le : la console vous demande de Créer le premier login, avec un nom et un mot de passe de 12 caractères au moins. | `instance.py` (`said`) ; `preflight.py` (`door`, carte 413, ADR 0107) ; `kernel/director.py` (12 caractères) ; `locales` du shell (« Create the first login » / « Créer le premier login ») | tenue ; à vérifier : non vu dans une console lancée |
| `g3acc` | No agent runs until your agents’ account is signed in for this instance. In the console, open Account and connect it; or in a terminal, run `debussy account login`. / Aucun agent ne tourne tant que le compte de vos agents n’est pas connecté pour cette instance. Dans la console, ouvrez Compte et connectez-le ; ou, dans un terminal, lancez `debussy account login`. | **Essai 324** : sans compte connecté, la session du steward échoue sur « Not logged in · Please run /login » ; `debussy account show` dit `logged out` ; la page Compte de la console dit que les sessions ne peuvent pas tourner et offre « Connecter Claude Code » ; `debussy account login` existe (aide lue). **Le login n’a pas été joué jusqu’au bout** (il passe par le compte du Directeur et son quota). Le nom de l’agent n’est pas écrit : `BANNED` le refuse hors de l’accueil | contrôle : « aucun agent ne tourne » observé ; « connecter » à vérifier de bout en bout |
| `ref` | Concept / Concept | Navigation, titre ou libellé d’interface | sans objet |
| `ref_intro` | Director, instance, Product / Directeur, instance, Product | Page Concepts, introduction (Directeur, instance, Product) ; Gloss. | tenue |
| `g4h` | Create your first board / Créer votre premier board | Navigation, titre ou libellé d’interface | sans objet |
| `g4see` | You see `creating`, the board’s id, then its name. Keep the id: it is what `--board` takes. The board is not ready yet. / Vous voyez `creating`, l’id du board, puis son nom. Gardez l’id : c’est ce que prend `--board`. Le board n’est pas encore prêt. | **Essai 324** : `debussy board create --name "API" --brief …` imprime `creating b0c3s3 « API »: started steward-b0c3s3 run 1` ; `card create --board API` répond « id de board invalide » (l’id est ce que prend `--board`) ; `board create` : `board.py` (« its id is emitted ») | tenue sur `next` ; à vérifier : P3 (`v0.1.0` : `board create --id ID`, sans `--name` seul) |
| `g4ready` | It is ready when its steward has written its file: the board is in `debussy board list`, with its states, and `boards/<id>.toml` is in your instance. Until then, `card create` refuses and says the board is still being created. / Il est prêt quand son steward a écrit son fichier : le board est dans `debussy board list`, avec ses états, et `boards/<id>.toml` est dans votre instance. Avant cela, `card create` refuse et dit que le board est encore en création. | **Essai 324** : tant que le steward n’a pas écrit le fichier, le board n’est pas dans `board list` et `boards/<id>.toml` n’existe pas ; `card create --board <id>` répond « le board … est encore en création : pas encore de carte ». Le board prêt dans la liste avec ses états est vu sur le board de l’instance (`pc7064 … 4 state(s)`), non rejoué sur celui de l’essai (steward échoué, compte non connecté) | observé pour l’attente et le refus ; « prêt = dans la liste + fichier » à vérifier (essai incomplet) ; P3 |
| `g4warn` | This step runs an agent: it spends your quota. / Cette étape fait travailler un agent : elle consomme votre quota. | README « Your agents are sessions under your own … account: they spend your quota » ; l’essai (le steward est un agent) | tenue |
| `g4alt` | **R1** In the console, the instance’s Setup offers another way in: Let the steward propose a board and a team from your Product. Either way, read the board’s file before your first card: it says where the agents will wait for you. / Dans la console, la Mise en route de l’instance offre une autre entrée : Laisser l’intendant proposer un board et une équipe à partir de votre Product. Dans les deux cas, lisez le fichier du board avant votre première carte : il dit où les agents vous attendront. | `instance/setup.py` ; `locales instance` (`setup.title`, `setup.propose`) ; ADR 0117 | tenue ; à vérifier : non vu dans une console lancée |
| `g5h` | Create your first card / Créer votre première carte | Navigation, titre ou libellé d’interface | sans objet |
| `g5do` | Once the board is ready, in the console, on your board: New card. Or from a terminal, with the board’s id, not its name: / Quand le board est prêt, dans la console, sur votre board : Nouvelle carte. Ou dans un terminal, avec l’id du board, pas son nom : | `locales board` : `new` « New card » / « Nouvelle carte » ; **Essai 324** : `--board` prend l’id, et le board doit être prêt ; aide corrigée dans `card.py` (« by id ») | tenue (libellés lus dans les fichiers de langue ; non vus dans une console connectée) |
| `ph_id` | board-id / id-du-board | Valeur fictive : l’id imprimé par `board create` | sans objet |
| `g5see` | You see the card on its board, at its first state. Its agent starts on it. / Vous voyez la carte sur son board, à son premier état. Son agent s’y met. | `card.py` (`create`) ; Gloss. Card. « Son agent s’y met » : non vu (essai incomplet) | à vérifier : essai incomplet |
| `g6h` | Answer its question / Répondre à sa question | Navigation, titre ou libellé d’interface | sans objet |
| `g6do` | **R1** In the console, the Home page lists what waits for you under To deal with. / Dans la console, la page d’accueil liste ce qui vous attend sous À traiter. (« Yours » / « À vous » n’était pas une page) | `locales` du shell (`awaiting` : « To deal with » / « À traiter ») | tenue (fichier de langue) ; à vérifier : non vu dans une console lancée |
| `g6see` | **R1** When an agent needs you, it asks with its options and, usually, the one it recommends. Answer it, or take the decision its step waits for: no agent can. / Quand un agent a besoin de vous, il pose sa question avec ses options et, le plus souvent, celle qu’il recommande. Répondez-lui, ou prenez la décision que son étape attend : aucun agent ne le peut. | `artifact/model.py` (`recommend` facultatif) ; `card/lines.py` (`DIRECTOR_ONLY`) | tenue |
| `ref_dec` | A decision is always yours / Une décision vous revient toujours | Page Concepts, #card (règle « A decision is always yours ») | tenue |
| `g7h` | Stop, then update / Arrêter, puis mettre à jour | Navigation, titre ou libellé d’interface | sans objet |
| `g7do` | Ctrl-C in the terminal where it runs, or from another terminal in the same folder: / Ctrl-C dans le terminal où elle tourne, ou depuis un autre terminal dans le même dossier : | `start.py` : Ctrl-C, ou `debussy stop` du même dossier. **Essai 324** : `debussy stop` répond `stopped (pid …)` et le `start` se termine, code 0 | tenue |
| `g7do2` | To update: / Pour mettre à jour : | Navigation, titre ou libellé d’interface | sans objet |
| `g7see` | **R1** You see update check say whether a newer version is published. update apply moves your instance to it. If debussy start is running, it takes the new version and restarts on it; otherwise the next start runs it. / Vous voyez update check dire si une version plus récente est publiée. update apply y fait passer votre instance. Si debussy start tourne, il prend la nouvelle version et redémarre dessus ; sinon le prochain start la lance. | `checkout.py` (`update apply` : avec un `start` qui tourne, il publie, aligne et redémarre) ; ADR 0064 | tenue |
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

## Docs · Relire et décider

La page « Review and decide » (passe R1) : une carte suivie de sa première question à sa pull request.

| clé | English / Français | source | statut |
|---|---|---|---|
| `doc_review` | Review and decide / Relire et décider | titre | sans objet |
| `doc_review_tab` | Review and decide · Debussy / Relire et décider · Debussy | titre d’onglet | sans objet |
| `doc_review_meta` | How to answer, mark, send back and decide on what your agents file, on one card followed from start to end. / Comment répondre à ce que vos agents déposent, le marquer, le renvoyer et trancher, sur une carte suivie de bout en bout. | résumé de la page | tenue |
| `rv_lede` | This page follows one card from its first question to its pull request: how you answer what an agent files, judge it and send it back. / Cette page suit une carte de sa première question à sa pull request : comment vous répondez à ce qu’un agent dépose, le jugez et le renvoyez. | plan donné par le script ; Gloss. *Card* | tenue |
| `rv_t1` | Where it waits / Où ça attend | titre de la table des matières | sans objet |
| `rv_t2` | Answer / Répondre | titre de la table des matières | sans objet |
| `rv_t3` | Decide / Trancher | titre de la table des matières | sans objet |
| `rv_t4` | Ask ahead / Demander d’avance | titre de la table des matières | sans objet |
| `rv_t5` | Mark / Marquer | titre de la table des matières | sans objet |
| `rv_t6` | Review the diff / Relire le diff | titre de la table des matières | sans objet |
| `rv_t7` | Tell the agent / Parler à l’agent | titre de la table des matières | sans objet |
| `rv_intro1` | The thread: card 41, Paginate /events, on the board API, where cards move from state to state, a state being one step of the work. The card’s handler / Le fil de cette page : la carte 41, Paginer /events, sur le board API, le tableau où les cartes avancent d’état en état, un état étant une étape du travail. Le handler de la carte, l’agent qui la fait avancer, y a déposé un cadrage et un questionnaire : deux artefacts, ce qu’un agent laisse sur une carte pour que vous le lisiez. | exemple fil (STYLE.md) ; Gloss. *Board*, *State*, *Handler*, *Artifact* | tenue |
| `rv_h1` | Where things wait for you / Où les choses vous attendent | titre de section | sans objet |
| `rv_w1` | In the console, Home / Dans la console, l’Accueil les range sous À traiter. Une carte vous pose une question : le bouton dit Répondre. Une carte attend votre verdict : il dit Trancher. | core/console/i18n/locales/en.json shell.home.awaiting, answer, decide ; app.title Home | tenue |
| `rv_w2` | It covers every board: answers first, then verdicts, the longest wait first in each, then the cards whose agent stopped for a missing tool. / La commande couvre tous les boards : les réponses d’abord, puis les verdicts, la plus longue attente en tête de chaque groupe, puis les cartes dont l’agent s’est arrêté faute d’un outil. | help.txt `card awaiting` ; core/cli/debussy_cli/card.py:805 | tenue |
| `rv_h2` | Answer a questionnaire / Répondre à un questionnaire | titre de section | sans objet |
| `rv_adv` | Advised / Conseillée | core/console/layers/card/i18n/locales/en.json card.steps.advised ; core/console/layers/card/app/components/card/QuestionSteps.vue:141 | tenue |
| `rv_a1` | When the agent recommends an option, the console marks it Advised / Quand l’agent recommande une option, la console la marque Conseillée, avec sa raison. Choisissez-en une, Ajouter une note si vous voulez, ou écrivez votre propre réponse sous Autre…. Envoyer les réponses envoie tout le questionnaire en un seul message. | core/console/layers/card/i18n/locales card.steps.advised, addNote, other ; card.questionnaire.send ; core/domain/debussy/artifact/model.py:121 (recommend, why) | tenue |
| `rv_a2` | An answer moves no card. The agent reads it and goes on. The card changes state when its agent moves it, as its board allows. / Une réponse ne déplace aucune carte. L’agent la lit et continue. La carte change d’état quand son agent la déplace, comme son board le permet. | help.txt `card answer` (« nothing moves ») ; 04-facts l.231 | tenue |
| `rv_a3` | --artifact is the questionnaire’s line in the card’s journal. A batch is a JSON list of {artifact, question, option, note}, written whole or not at all. / --artifact est la ligne du questionnaire dans le journal de la carte. Un lot est une liste JSON de {artifact, question, option, note}, écrite en entier ou pas du tout. | help.txt `card answer --artifact`, `--batch` ; 04-facts l.231 (tout ou rien) | tenue |
| `rv_a4` | Each send is told to the agent, which then works on it: that run spends your code agent’s quota. Answers sent together are told once. / Chaque envoi est transmis à l’agent, qui se remet au travail dessus : ce passage consomme le quota de votre agent de code. Des réponses envoyées ensemble ne lui sont transmises qu’une fois. | help.txt `card answer` (« the handler is told once ») ; 03-facts (quota) | à vérifier : qu’un message au handler déclenche toujours un passage qui consomme du quota est déduit, pas lu ligne à ligne |
| `rv_h3` | Take a decision / Trancher | titre de section | sans objet |
| `rv_d1` | A decision is a verdict your board’s file declares, with its options. Say the board API declares a verdict on the framing: / Une décision est un verdict que déclare le fichier de votre board, avec ses options. Mettons que le board API déclare un verdict sur le cadrage : | Gloss. *Decision* (l.536) ; core/domain/debussy/board/grammar.py [[types.decisions]] | tenue |
| `rv_d_where` | extract · a decision of the card type / extrait · une décision du type de carte | libellé d’extrait | sans objet |
| `rv_d_l` | "Framing verdict" / "Verdict de cadrage" | docs/examples/self.toml (« Verdict de cadrage »), adapté au board API | tenue |
| `rv_d_l2` | "Revise the framing" / "Réviser le cadrage" | docs/examples/self.toml (« Réviser le cadrage ») | tenue |
| `rv_d2` | The green option opens the state whose when names this decision: its agent is told, and may now move the card there. Another option moves nothing. The card goes back to its agent with your note, and the verdict is asked again after a new deposit. / L’option verte ouvre l’état dont le when nomme cette décision : l’agent en est averti, et peut désormais y amener la carte. Une autre option ne déplace rien. La carte retourne à son agent avec votre note, et le verdict sera redemandé après un nouveau dépôt. | core/console/layers/card/i18n/locales card.decisions.consequences.back ; core/domain/debussy/cycle/model.py:717-725 ; core/domain/debussy/card/lines.py:146 (decision_told) | tenue |
| `rv_d3` | --seen is the last line of the journal you read, which card show prints. If since then a line deposited, answered, decided, asked for artifacts or moved the card, the decision is refused with STALE, exit code 3, and nothing is sent: you reread, then decide. The console does the same and keeps your note. A progress line or a comment does not count. / --seen est la dernière ligne du journal que vous avez lue, que card show affiche. Si depuis, une ligne a déposé, répondu, décidé, demandé des artefacts ou déplacé la carte, la décision est refusée avec STALE, code de sortie 3, et rien n’est envoyé : vous relisez, puis vous tranchez. La console fait de même et garde votre note. Une ligne d’avancement ou un commentaire ne comptent pas. | core/domain/debussy/card/service.py:1397-1421, _stale ; card/journal.py:189 GATE, 217 changes_gate ; card/views.py:571 (seen ≥ 1) ; cli card.py:541 ; locales card.stale.noteKept, codeHint | tenue |
| `rv_rule_h` | An agent asks for a decision. It cannot record one. / Un agent demande une décision. Il ne peut pas l’enregistrer. | core/domain/debussy/card/lines.py:76-79 DIRECTOR_ONLY ; card/model.py:150 DENIED | tenue |
| `rv_rule` | A session that runs card decide is refused (DIRECTOR_ONLY), and your code agent’s CLI, where it supports one, is launched with a rule that denies the command. This guards against a mistake, not an attack: agents run as your user, and the board’s file, which says where a decision is required, is a file they can write (ADR 0018). / Une session qui lance card decide est refusée (DIRECTOR_ONLY), et la CLI de votre agent de code, quand elle sait en tenir une, est lancée avec une règle qui interdit la commande. Cela protège d’une erreur, pas d’une attaque : les agents tournent sous votre utilisateur, et le fichier du board, qui dit où une décision est requise, est un fichier qu’ils peuvent écrire (ADR 0018). | card/lines.py:76-79 ; card/model.py:150 ; ADR 0018 D2-D3 ; 03-facts « What enforces » (règle de refus absente pour un autre harness) ; board/service.py:1335 | tenue |
| `rv_h4` | Ask for artifacts ahead of a step / Demander des artefacts avant une étape | titre de section | sans objet |
| `rv_k1` | Before a step, you can ask for what you want to see there: a demo. A required one keeps the card out of that step until it is deposited after your request. An optional one is shown to the agent and blocks nothing. / Avant une étape, vous pouvez demander ce que vous voulez y voir : une démo. Un artefact obligatoire tient la carte hors de cette étape tant qu’il n’est pas déposé après votre demande. Un artefact facultatif est montré à l’agent et ne bloque rien. | help.txt `card demand` ; card/service.py _demanded ; cycle/model.py:112 (required / optional) | tenue |
| `rv_k2` | Only types the state lists in its demandable are accepted. Without --for, it aims at the next state. card decide takes the same --ask. In the console, Ask for artifacts / Seuls les types que l’état liste dans son demandable sont acceptés. Sans --for, la demande vise l’état suivant. card decide prend le même --ask. Dans la console, Demander des artefacts, dans le rail de la carte. Cette commande est refusée aux agents aussi. | board/grammar.py:55-56 demandable ; help.txt `card demand --for`, `card decide --ask` ; core/console/layers/card/i18n/locales card.rail.askTitle ; card/lines.py:76 permitted | tenue |
| `rv_h5` | Mark captures and texts / Marquer captures et textes | titre de section | sans objet |
| `rv_m1` | Say the demo comes as captures, screenshots before and after the change. Mark each Looks right / Mettons que la démo arrive en captures, des copies d’écran avant et après le changement. Marquez chacune Conforme ou À ajuster, avec un mot ou sans. Pour désigner un endroit, Zone : glissez pour un rectangle, cliquez pour un point, puis dites ce qui ne va pas. | Gloss. *Captures* ; core/console/layers/card/i18n/locales card.captures.conform, adjust ; card.zone.button, card.zone.mode | tenue |
| `rv_m2` | A text may carry proposals, bullets that open with a marker such as - [P3]. You settle each on its line, Approve / Un texte peut porter des propositions, des puces qui s’ouvrent sur un repère comme - [P3]. Vous tranchez chacune sur sa ligne, Valider ou Invalider, et l’en-tête du texte compte celles qui restent. | Gloss. *Proposal*, *Marker* ; card/proposals.py ; core/console/layers/card/i18n/locales card.review.validate, invalidate ; card.source.tally | tenue |
| `rv_m3` | A mark tells the agent what you think. It moves no card and opens no step: the verdict stays to be taken. / Une marque dit à l’agent ce que vous en pensez. Elle ne déplace aucune carte et n’ouvre aucune étape : le verdict reste à rendre. | Gloss. *Mark* (« A mark moves nothing: no gate, no state »), ADR 0113 | tenue |
| `rv_h6` | Review the diff / Relire le diff | titre de section | sans objet |
| `rv_r1` | The agent pushed its branch and deposited its pull request as a link. The Diff / L’agent a poussé sa branche et déposé sa pull request comme lien. L’onglet Diff lit cette branche face à sa base, dans git, quand vous l’ouvrez. Cliquez le + d’une ligne (Commenter cette ligne), écrivez, puis Ajouter à la revue. | 03-facts (diff lu en direct de git) ; core/console/layers/card/i18n/locales card.tabs.diff, card.diff.comment, card.review.add ; ChangeDiff.vue:171 | tenue |
| `rv_r2` | Comments and marks wait under Pending review / Commentaires et marques attendent sous Revue en attente. Envoyer la revue les envoie tous en un seul message. Quand ils portent sur ce que juge un verdict en attente, les boutons deviennent Envoyer et {option}, par exemple Envoyer et réviser le cadrage, et Envoyer seulement. Le premier envoie la revue et prend cette option, votre revue pour note. | core/console/layers/card/i18n/locales card.review.bar, send, sendBack, sendOnly, back ; app/utils/cardFeedback.ts:187 (cardFeedbackBack) ; ReviewFinish.vue | tenue |
| `rv_h7` | Tell the card’s agent something / Dire quelque chose à l’agent de la carte | titre de section | sans objet |
| `rv_t_n` | It goes to the card’s handler. If the card has none, your message starts one. In the console, Tell the handler / Le message va au handler de la carte. Si la carte n’en a pas, votre message en lance un. Dans la console, Dire au handler, dans l’onglet Échange de la carte. | help.txt `card tell` ; core/console/layers/card/i18n/locales card.talk.tellHandler, card.tabs.talk | tenue |

## Docs · Le fichier du board

La page « Your board’s file » (passe R1) : lire et modifier le fichier d’un board, sur l’exemple du board API.

| clé | English / Français | source | statut |
|---|---|---|---|
| `doc_board_file` | Your board’s file / Le fichier de votre board | titre ou étiquette | sans objet |
| `doc_board_file_tab` | Your board’s file · Debussy / Le fichier de votre board · Debussy | titre ou étiquette | sans objet |
| `doc_board_file_meta` | A board’s TOML file, key by key: its states, conditions, card types, decisions and routines, and how a change takes effect. / Le fichier TOML d’un board, clé par clé~: ses états, ses conditions, ses types de carte, ses décisions, ses routines, et comment une modification prend effet. | `core/domain/debussy/board/grammar.py:1-12` | tenue |
| `bf_lede` | A board is a TOML file in your instance’s repository. This page builds one, then adds a decision point to it. / Un board est un fichier TOML du dépôt de votre instance. Cette page en construit un, puis y ajoute un point de décision. | `board/grammar.py:1-12` ; `docs/GLOSSARY.md` *Board* | tenue |
| `bf_t1` | Where it lives / Où il se trouve | titre ou étiquette | sans objet |
| `bf_t2` | The smallest useful board / Le plus petit board utile | titre ou étiquette | sans objet |
| `bf_t3` | Add a review / Ajouter une revue | titre ou étiquette | sans objet |
| `bf_t4` | Routines / Les routines | titre ou étiquette | sans objet |
| `bf_t5` | Columns / Les colonnes | titre ou étiquette | sans objet |
| `bf_t6` | How a change takes effect / Quand une modification prend effet | titre ou étiquette | sans objet |
| `bf_w1` | Your <a href="../concepts/index.html#board">board</a> is where your cards move. Its file says which states a card goes through, one step of the work each, and what it needs to enter each. It lives in your instance’s repository, apart from your Product’s code, at <code>boards/&lt;id&gt;.toml</code>. / Votre <a href="../concepts/index.html#board">board</a>, le tableau où vos cartes avancent, tient dans un fichier. Il dit par quels états passe une carte, une étape du travail chacun, et ce qu’il lui faut pour entrer dans chacun. Il vit dans le dépôt de votre instance, à part du code de votre Product, sous <code>boards/&lt;id&gt;.toml</code>. | `board/grammar.py:9-12` (fichier `boards/<id>.toml` du dépôt de l’instance) | tenue |
| `bf_w2` | Debussy emits the id when you create the board, such as <code>k7m2qx</code>. A file named by a word, <code>boards/api.toml</code>, is left aside. / Debussy émet l’id quand vous créez le board, par exemple <code>k7m2qx</code>. Un fichier nommé d’un mot, <code>boards/api.toml</code>, est laissé de côté. | `board/service.py:1925` (`NOT_EMITTED`) ; `Gloss. *Issued id*` (six caractères Crockford, `k7m2qx`) ; ADR 0076 | tenue |
| `bf_w3` | The board’s <b>steward</b>, the agent that watches over the board, writes the first version from your brief, which spends your quota. After that, you edit the file by hand or ask the steward. / Le <b>steward</b> du board, l’agent qui veille sur lui et écrit son fichier, en rédige la première version d’après votre brief, ce qui consomme votre quota. Ensuite, vous éditez le fichier à la main ou vous le demandez au steward. | help.txt `board create` (« its Board Steward … writes its file ») ; `board/prompts.py:340-349` ; `agent/templates/board-steward.toml:1-10` | tenue |
| `bf_s1` | Four states, one card type, one decision: “Paginate /events” stops once, for your verdict on its framing. / Quatre états, un type de carte, une décision~: « ~Paginer /events~ » s’arrête une fois, pour votre verdict sur son cadrage. | fichier testé par `debussy board check --file` : « ok « API » : framing → build → landing → delivered » | tenue |
| `bf_s_where` | the API board, whole / le board API, en entier | titre ou étiquette | sans objet |
| `bf_s_revise` | "Revise" / "Réviser" | titre ou étiquette | sans objet |
| `bf_s2` | <code>[[states]]</code> come in order. A card is born in the first. <code>end</code> marks a state where a card has finished. / Les <code>[[states]]</code> se suivent dans l’ordre. Une carte naît dans le premier. <code>end</code> marque un état où une carte a fini. | `board/grammar.py:56-58,80-81` (`[[states]]` dans l’ordre, `end`) | tenue |
| `bf_s3` | <code>from</code> lists the states a card may come from. Without it, any state, which is how a reworked card returns to <code>build</code>. / <code>from</code> liste les états d’où une carte peut venir. Sans lui, de n’importe lequel~: c’est ainsi qu’une carte à reprendre revient à <code>build</code>. | `board/grammar.py:63` (`from`, défaut : partout) | tenue |
| `bf_s4` | <code>when</code> is what must hold to enter. In a list, every condition must hold, and a refused move says what is missing. / <code>when</code> dit ce qui doit tenir pour entrer. Dans une liste, chaque condition doit tenir, et un déplacement refusé dit ce qui manque. | `cycle/judge.py:289-305` (`admit` : toutes les conditions, refus `CONDITION` qui dit ce qui manque) ; `board/grammar.py:64` | tenue |
| `bf_s5` | <code>[[types]]</code> declares a card type. Its <code>handler</code> is the agent that moves each card of the type forward, declared by your instance in <code>agents/card-handler.toml</code>. / <code>[[types]]</code> déclare un type de carte. Son <code>handler</code>, l’agent qui fait avancer chaque carte de ce type, est déclaré par votre instance dans <code>agents/card-handler.toml</code>. | `board/grammar.py:105-109,259-264` (handler, agent déclaré par l’instance dans `agents/<id>.toml`) | tenue |
| `bf_s6` | <code>[[types.artifacts]]</code> are what a card carries: a file without <code>form</code>, the other forms in <a href="../concepts/index.html#artifact">Concepts</a>. / Les <code>[[types.artifacts]]</code> sont ce que porte une carte~: un fichier sans <code>form</code>, les autres formes dans <a href="../concepts/index.html#artifact">Concepts</a>. | `board/grammar.py:113-120` (`form`, défaut file) | tenue |
| `bf_s7` | <code>[[types.decisions]]</code> are yours alone: Debussy refuses one from an agent’s session. A <code>green</code> option opens the condition. A <code>note</code> option moves nothing: the handler reads your note and brings the card back. / Les <code>[[types.decisions]]</code> sont à vous seul~: Debussy en refuse une venue de la session d’un agent. Une option <code>green</code> ouvre la condition. Une option à <code>note</code> ne déplace rien~: le handler lit votre note et ramène la carte. | `card/lines.py:54-56` (`Decide` au Directeur seul) ; `board/grammar.py:166-174,269-272` (green, note ; une décision non verte ne déplace rien) | tenue |
| `bf_forms_h` | The forms of <code>when</code> / Les formes de <code>when</code> | titre ou étiquette | sans objet |
| `bf_f1` | <code>{ artifact = "pr" }</code>: an artifact of that type was deposited on the card. / <code>{ artifact = "pr" }</code>~: un artefact de ce type a été déposé sur la carte. | `board/grammar.py:268` | tenue |
| `bf_f2` | <code>{ decision = "framing" }</code>: your last answer is a green option, given after the last deposit of what it judges. This is a <b>decision point</b>: the card waits for you in the state before. / <code>{ decision = "framing" }</code>~: votre dernière réponse est une option verte, donnée après le dernier dépôt de ce qu’elle juge. C’est un <b>point de décision</b>~: la carte vous attend dans l’état d’avant. | `board/grammar.py:268-271` ; `Gloss. *Decision*` (green, fresh) | tenue |
| `bf_f3` | <code>{ demanded = true }</code>: what you asked to see first, among the state’s <code>demandable</code>, was deposited. / <code>{ demanded = true }</code>~: ce que vous avez demandé à voir d’abord, parmi le <code>demandable</code> de l’état, a été déposé. | `board/grammar.py:54-55,276-281` ; ADR 0044 | tenue |
| `bf_f4` | <code>{ children = "ended" }</code>: every sub-card of the card has reached an end state. / <code>{ children = "ended" }</code>~: chaque sous-carte de la carte a atteint un état de fin. | `board/grammar.py:278-279` ; ADR 0069 | tenue |
| `bf_f5` | <code>{ tested = true }</code>: <code>debussy test</code> passed on the card’s code since it entered its current state. / <code>{ tested = true }</code>~: <code>debussy test</code> est passé sur le code de la carte depuis son entrée dans son état. | `board/grammar.py:280` | tenue |
| `bf_r1` | You want to read the pull request before it lands. Three edits. / Vous voulez lire la pull request avant qu’elle atterrisse. Trois modifications. | titre ou étiquette | sans objet |
| `bf_r_where` | the three edits / les trois modifications | titre ou étiquette | sans objet |
| `bf_r_c1` | # 1. The decision, in the type "change" / # 1. La décision, dans le type "change" | titre ou étiquette | sans objet |
| `bf_r_merge` | "Merge" / "Fusionner" | titre ou étiquette | sans objet |
| `bf_r_rework` | "Rework" / "Reprendre" | titre ou étiquette | sans objet |
| `bf_r_c2` | # 2. A state before landing, entered with the pull request / # 2. Un état avant l’atterrissage, où l’on entre avec la pull request | titre ou étiquette | sans objet |
| `bf_r_c3` | # 3. Landing now waits for your verdict / # 3. L’atterrissage attend désormais votre verdict | titre ou étiquette | sans objet |
| `bf_r2` | Put <code>review</code> before <code>landing</code>: the file’s order is the states’ order. A new pull request deposited after your <i>Merge</i> leaves the verdict no longer fresh, and the card waits for another. / Mettez <code>review</code> avant <code>landing</code>~: l’ordre du fichier est celui des états. Une nouvelle pull request déposée après votre <i>Fusionner</i> fait que le verdict n’est plus frais, et la carte en attend un autre. | `board/grammar.py:56,268-271` (ordre des états ; décision fraîche après le dernier dépôt) ; fichier modifié testé : « framing → build → review → landing → delivered » | tenue |
| `bf_o1` | A <b>routine</b> is a card the board opens by itself, <code>every</code> 1 minute to 7 days. A board has none unless its file declares one. / Une <b>routine</b> est une carte que le board ouvre de lui-même, <code>every</code> de 1 minute à 7 jours. Un board n’en a aucune tant que son fichier n’en déclare pas. | `board/grammar.py:214-218` ; `board/model.py:23-25` (`every` 1m à 7d) ; ADR 0041 D1 | tenue |
| `bf_o_where` | extract / extrait | titre ou étiquette | sans objet |
| `bf_o_title` | "Update the dependencies" / "Mettre à jour les dépendances" | titre ou étiquette | sans objet |
| `bf_o3` | Its conditions must all hold. <code>quota = "ok"</code>: each window of your account’s quota is under 75 % used, <code>"warn"</code>: under 90 %. <code>places</code>: free places left in the board’s capacity. / Ses conditions doivent toutes tenir. <code>quota = "ok"</code>~: chaque fenêtre du quota de votre compte est utilisée à moins de 75~%, <code>"warn"</code>~: à moins de 90~%. <code>places</code>~: des places encore libres dans la capacité du board. | ADR 0041 D1, D4 ; `account/service.py:332-336` (`within`) ; `account/model.py:108` (`WARN_AT, BAD_AT = 0.75, 0.9`) | tenue |
| `bf_o4` | Never two cards in flight, and nothing caught up: after a night switched off, one card, not sixteen. / Jamais deux cartes en vol, et rien n’est rattrapé~: après une nuit machine éteinte, une carte, pas seize. | ADR 0041 D3 (« Jamais deux cartes d’une même routine en vol », « pas seize ») | tenue |
| `bf_o6` | A routine’s card runs its handler while you are away, on your quota. <code>debussy board routine off</code> switches one off on this machine. / La carte d’une routine fait travailler son handler pendant votre absence, sur votre quota. <code>debussy board routine off</code> en coupe une sur cette machine. | ADR 0041 D2, D5 ; help.txt `board routine off` (« on this machine ») | tenue |
| `bf_c1` | Without <code>[[columns]]</code>, a column per state. With them, every state sits in exactly one. / Sans <code>[[columns]]</code>, une colonne par état. Avec, chaque état est dans exactement une colonne. | `board/grammar.py:84-87` | tenue |
| `bf_x1` | While <code>debussy start</code> runs, Debussy reads the boards’ folder every few seconds and adopts a file edited by hand. A file that does not read is refused whole, and the board keeps its last valid definition. <code>debussy board file</code> and the board’s settings page say <i>invalid</i>, and why. / Tant que <code>debussy start</code> tourne, Debussy relit le dossier des boards toutes les quelques secondes et adopte un fichier modifié à la main. Un fichier qui ne se lit pas est refusé en entier, et le board garde sa dernière définition valide. <code>debussy board file</code> et la page de configuration du board disent <i>invalide</i>, et pourquoi. | help.txt `instance reload` (« the engine’s pass every few seconds ») ; `board/service.py:1335-1345` (`sync`) ; help.txt `board file` ; locales board `board.settings.health.invalid`, `board.file.invalid` | tenue |
| `bf_x2` | Check a copy first, then hand it over: / Vérifiez d’abord une copie, puis remettez-la~: | help.txt `board check`, `board edit` (« a mistake changes nothing ») | tenue |
| `bf_x_where` | a typo in the third edit / une faute de frappe dans la troisième modification | titre ou étiquette | sans objet |
| `bf_x3` | The check names the place of the first mistake, in French whatever your console’s language. / La vérification nomme la place de la première erreur, en français quelle que soit la langue de votre console. | sortie réelle de `debussy board check --file` sur le fichier modifié avec la faute `reveiw` ; `cli/debussy_cli/common.py` (raisons en français) | tenue |
| `bf_x4` | Or ask the steward: <b>Ask it for a change</b> on the board’s page, or: / Ou demandez au steward~: <b>Lui demander un changement</b> sur la page du board, ou~: | locales board `board.rule.ask` (« Ask it for a change ») ; help.txt `board tell` | tenue |
| `bf_x5` | The steward edits the same file. Debussy’s template tells it to check the file and commit it alone. / Le steward modifie le même fichier. Le modèle livré par Debussy lui dit de vérifier le fichier et de le commiter seul. | `agent/templates/board-steward.toml:9-10` (le modèle livré ; une instance peut le changer) | tenue |
| `bf_x6h` | With a remote, a draft. / Avec un remote, un brouillon. | titre ou étiquette | sans objet |
| `bf_x6` | When your instance’s repository has a remote, what <code>board edit</code>, the console or an agent’s session writes waits in a <b>draft</b>, a copy on the side, until you publish: <code>debussy instance publish</code> or <b>Publish</b> in the console, which opens a pull request, merges it and brings your instance up to it. Without a remote, the file is written in place. / Quand le dépôt de votre instance a un remote, ce qu’écrivent <code>board edit</code>, la console ou la session d’un agent attend dans un <b>brouillon</b>, une copie à côté, jusqu’à ce que vous publiiez~: <code>debussy instance publish</code> ou <b>Publier</b> dans la console, qui ouvre une pull request, la fusionne et met votre instance à sa hauteur. Sans remote, le fichier est écrit en place. | `Gloss. *Draft*`, `*Publish*` ; `board/service.py:1790-1798` (`_drafted`) ; `instance/__init__.py:147-153` (`drafting` : seulement avec un remote) ; locales instance `instance.draft.writtenBy`, `instance.draft.publish` | tenue |
| `bf_c_c` | # … a second column for landing and delivered / # … une deuxième colonne pour landing et delivered | titre ou étiquette | sans objet |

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
