# ADR 0090 — Le harnais : les sessions de Debussy tournent sur plus d'un CLI d'agent

**Statut** : accepté (2026-11-21), cadrage de la carte 101 validé par le Directeur. **Remplace** l'ADR 0009 D24 (« Couple to Claude
Code; no harness-adapter layer »). **Amende** l'ADR 0013 D10 (un adaptateur d'`AgentRunner` par harnais), l'ADR 0066 (l'isolation des
skills se dit par harnais) et, au ticket 4 de la carte 101, l'ADR 0020 (le compte d'un harnais).

## Le contexte

L'ADR 0009 couplait la Guildery à Claude Code et refusait toute couche d'abstraction : une migration serait une réécriture des scripts.
Depuis, Session a une couture réelle, `AgentRunner` (`launch`, `send`, `observe`, `kill`), avec deux adaptateurs (`ClaudeLocal`,
`FakeAgent`). Mais ce qui la traversait était la ligne de commande de Claude Code : la brique Agent composait `--agents`,
`--append-system-prompt`, `--plugin-dir`, `--settings`, `--setting-sources`, `--disallowedTools=` (`Agent.args`, `Library.isolation`),
Session les gardait sans les lire (`Start.args`), `ClaudeLocal` les passait. Le Directeur veut faire tourner des agents sur Mistral
Vibe ; la mesure (`docs/research/vibe-harnais.md`) montre que Vibe tient le mode non interactif, la reprise, l'export du coût et des
plafonds natifs.

## Les décisions

**D1. Le harnais est le CLI d'agent sur lequel une session tourne** (glossaire : *Harness*). Deux : `claude` (Claude Code) et `vibe`
(Mistral Vibe). Le mot « runtime » reste au Debussy qui tourne sur un host (ADR 0064).

**D2. La couture reste `AgentRunner`, quatre verbes ; un adaptateur par harnais, dans la brique Session**, à plat : `session/claude.py`,
`session/vibe.py`, `session/fake.py`, le superviseur `_supervise.py` commun. Un aiguilleur (`Harnesses`, un `AgentRunner`) choisit
l'adaptateur par le harnais du lancement ; `Sessions` n'en sait rien.

**D3. Ce qui traverse la couture est le Kit, dans les mots d'aucun harnais** (glossaire : *Kit*) : les instructions de l'agent, le
fichier du contexte du dépôt, les outils qu'il a, ceux qu'il n'a jamais (entiers ou par motif), ses skills (des noms, ou les dossiers
de ceux installés quand il est isolé), le modèle et l'effort qu'il déclare. La brique Agent le calcule à chaque lancement et ne compose
aucune option ; chaque adaptateur le traduit. Les hooks de l'instance sont ceux du dossier Claude, lus par l'adaptateur Claude seul.

**D4. Le vocabulaire des outils est celui de Claude Code** (`Bash`, `Read`, `Edit`, `Write`, `WebFetch`, `Task`, `Skill`, motifs
`Bash(rm *)`). Les fichiers d'agents ne changent pas ; l'adaptateur Vibe traduit dans les deux sens, le Kit vers ses outils, son flux
vers ces noms. C'est une dette, nommée : un vocabulaire propre à Debussy viendra s'il faut un troisième harnais.

**D5. Le harnais est fixé à la naissance de la session**, comme son propriétaire et son rôle : une session Claude ne se reprend pas
dans Vibe. Il vient de la clé `harness` du fichier de l'agent (absente : `claude`) ; toute session d'avant est `claude` ; une relève
garde celui de la session qu'elle remplace. Il ne fait pas de version de l'agent, comme le modèle.

**D6. L'id natif.** Un harnais qui ne laisse pas choisir l'id de sa session (Vibe) le rend à l'observation ; Session le garde et
reprend par lui. Un run perdu avant de l'avoir rendu laisse une session sans reprise : son run suivant ouvre une session neuve du
harnais, et la trace le dit.

**D7. Le coût et les lectures.** Un résumé de run dit si ses chiffres sont ceux du run (Vibe) ou cumulés sur la session (Claude, dont
la soustraction ne change pas). Un harnais qui ne rapporte ni quota, ni contexte, ni outils à l'init laisse ces lectures vides : rien
n'est inventé, rien n'est jugé (`missing`, `renews`).

**D8. Un dossier par harnais et par instance**, ignoré par git, qui ne tient que la connexion, les journaux de session et ce qu'un
lancement exige d'y écrire : `.claude-instance/` (ADR 0020 D11) et `.vibe-instance/` (`DEBUSSY_VIBE_DIR`, passé comme `VIBE_HOME`).
L'exécutable est `DEBUSSY_VIBE` (défaut `vibe`). La clé Mistral du shell est retirée de l'environnement des runs et des commandes du
compte : une instance ne tourne que sous son compte.

**D9. Le compte a un second port, un adaptateur par harnais** : état, connexion, déconnexion, vérification. Le compte Mistral se
connecte par une clé API, écrite dans le dossier de l'instance, jamais montrée (ses quatre derniers caractères), jamais dans le
ledger. Se connecter et se déconnecter restent des actes du Directeur ; pas de déconnexion tant qu'une session de ce harnais tourne.
Le quota et le compte attendu restent ceux de Claude.

*Amendé (2026-11-23, carte 122).* La clé vient de `vibe --setup`, que `debussy account login --harness vibe` lance dans le terminal
de l'appelant (`VIBE_HOME` du dossier de l'instance, `VIBE_TEST_DISABLE_KEYRING=1` pour que la clé aille au `.env` et non au trousseau),
ou d'une clé collée (`--key`, page Compte). La console ne lance rien : elle montre la commande. Le **plan** (`chat`: l'abonnement,
`api`: l'API) n'est plus « non dit » : il est lu dans `<vibe_dir>/whoami_cache.json`, où Vibe garde sa réponse `/whoami` sous le
sha256 de la clé (32 premiers caractères hexadécimaux) ; Debussy ne fait aucun appel au réseau, ignore l'âge de l'entrée, et le plan est
vide (« inconnu tant que Vibe n'a pas tourné ») quand l'entrée manque ou concerne une autre clé. L'identité et l'échéance restent non dites.
La déconnexion retire la clé du dossier sans la révoquer chez Mistral, et le dit.

**D10. Vibe est épinglé par sa mesure.** La version mesurée est celle que la doc de recherche nomme ; ses flux enregistrés sont les
fixtures des tests ; changer de version refait la mesure.

## Ce que la mesure a fixé pour Vibe

Version épinglée : `mistral-vibe` 3.1.4 (`docs/research/vibe-harnais.md`). La mesure est **partielle** : aucune `MISTRAL_API_KEY` n'était
disponible, donc tout ce qui demande un appel réussi au modèle est marqué « non mesuré : pas de clé, à confirmer au ticket 3 ». Trois
niveaux de preuve : *mesuré* (commande lancée, sortie observée), *lu* (lu dans le paquet installé, non observé en marche), *non mesuré*.

**Mesuré.**

- **Pas de commande de compte.** Vibe n'a aucune commande non interactive d'état, de connexion ni de déconnexion (`--setup` est
  interactif ; `/whoami` et `/status` n'existent que dans l'interface). Le compte Mistral tient donc à la clé de `<vibe_dir>/.env`
  (ses quatre derniers caractères) ; l'identité, le plan et l'échéance sont « non dits ».
- **Un `.env` seul suffit** : `VIBE_HOME/.env` est chargé comme variable d'environnement. Sans clé ni `.env`, Vibe lit le **trousseau
  macOS** : une clé du développeur qui s'y trouverait serait utilisée par un run, contre « une instance ne tourne que sous son compte »
  (D8). Le trousseau est lu, et nous ne l'écrivons jamais.
- **Le `sessionId` est dans le tout premier événement du flux** (`--output streaming`), avant tout appel au modèle : l'id natif est
  connu avant la fin du run (D6).
- **L'export** (`export.json`, `schema_version: 1`) s'écrit même en erreur ; son usage **n'est pas ventilé par modèle** ; une clé refusée
  donne exit 1, `outcome: config_error`, `error.code: invalid_api_key`, `cost_usd: 0`.
- **La reprise** (`--resume <id>`) refuse `--model` et `--thinking` dès l'analyse des options, sans toucher à la session : le modèle et
  l'effort ne valent qu'à la naissance ; un id inconnu donne « Session not found ».
- **Les plafonds natifs** existent : `--max-turns`, `--max-tokens`, `--max-price`, `--time-limit` ; `--enabled-tools` (liste exclusive
  en mode non interactif, `none` accepté) et `--disabled-tools` aussi.
- **Les deux modèles par défaut ont un prix et une fenêtre de contexte** (config effective).
- **`~/.agents/skills` est lu en plus de `VIBE_HOME`**, et rien ne le redirige (le chemin est `Path.home() / ".agents"`) : `VIBE_HOME` ne
  suffit pas à isoler les skills.

**Lu dans le code, non observé** (à confirmer avec une clé) : les outils natifs (`bash`, `read_file`, `write_file`, `edit`, `grep`,
`web_fetch`, `web_search`, `task`, `skill`…) et leur équivalent provisoire dans les noms de Claude (D4) ; un profil d'agent TOML
(`VIBE_HOME/agents/<id>.toml`, choisi par `--agent`) dont le champ `instructions` ajoute sans remplacer, et qui ne peut que durcir les
permissions d'un outil ; **Vibe ne lit pas `CLAUDE.md`, mais `AGENTS.md`**, et seulement d'un dossier de confiance ; `.claude/skills`
n'est pas lu, `.vibe/skills` et `.agents/skills` du projet ne comptent que d'un dossier de confiance, comme ses hooks et ses serveurs MCP.

**Ce que le Kit devient chez Vibe** (champ par champ ; le Kit, lui, reste neutre) :

| Champ du Kit | Chez Vibe | État |
|---|---|---|
| `instructions` | champ `instructions` d'un profil choisi par `--agent` ; `--system-prompt-file` remplacerait celles de Vibe | lu ; effet : non mesuré : pas de clé, à confirmer au ticket 3 |
| `tools` | `--enabled-tools`, noms natifs traduits | mesuré dans l'aide |
| `denied`, entiers | `--disabled-tools` | mesuré dans l'aide |
| `denied`, par motif (`Bash(rm *)`) | aucun équivalent confirmé | **non tenu** : déclaré, non prouvé, comme la lecture seule de l'ADR 0079 ; `allowlist`/`denylist` de `bash` : non mesuré : pas de clé, à confirmer au ticket 3 |
| lecture seule (`reads`) | repli de `tools` par Agent (sans écriture ni `bash`) | tenu par `tools` |
| `skills`, `folders`, `isolated` | `enabled_skills`, `skill_paths` | lu ; **`~/.agents/skills` fuit** : à tenir par un `HOME` propre à l'instance ; effet : non mesuré : pas de clé, à confirmer au ticket 3 |
| `context_file` | `AGENTS.md` du dossier de travail, dossier de confiance ; `CLAUDE.md` non lu | lu ; non mesuré : pas de clé, à confirmer au ticket 3 |
| `model`, `effort` | `--model`, `--thinking`, à la naissance seulement | mesuré |
| hooks de l'instance | hors périmètre | n/a |

**Le compte Mistral** : `status` = présence de la clé dans `<vibe_dir>/.env` (quatre derniers caractères) ; `login` = écriture atomique
(0600) de la clé dans ce `.env`, autres lignes gardées, puis vérification ; `logout` = retrait de la ligne ; `probe` = la plus petite
exécution `vibe -p` (`--max-turns 1`, `--max-tokens` bas, `--enabled-tools none`) dont la sortie avec une bonne clé est **non mesurée :
pas de clé, à confirmer au ticket 3** (avec une mauvaise clé : mesurée, exit 1, `invalid_api_key`).

**Non mesuré : pas de clé, à confirmer au ticket 3** : qui gagne entre l'environnement du shell et `.env`, et si le trousseau est propre
à chaque `VIBE_HOME` ou global ; la fuite de la clé dans le `env` du `bash` de l'agent ; la forme du flux complet (texte, appel d'outil,
résultat, tokens, fin) et les fixtures d'un run neuf, d'une reprise, d'un run avec outils et de la sonde ; les valeurs de l'export d'un run
réussi (`cost_usd`, `steps`, `outcome`) et le coût d'une reprise ; le SIGTERM (issue `terminated`, export écrit, reprise) ; le remplissage
du contexte ; `command -v debussy` dans le `bash` de Vibe (ADR 0075). Le ticket 3 ne se clôt pas sur ces points sans une clé.

**Amendé par le ticket 3 (`VibeLocal`)** : toujours pas de clé, donc rien de plus *mesuré* ; ce qui suit est *lu dans le code* de
mistral-vibe 3.1.4 et tenu par l'adaptateur, ou déclaré **non tenu**. Les fixtures de flux (`tests/fixtures/vibe/derive-du-code/`) sont
fabriquées d'après ce code, non observées, et le lecteur `session/vibe_stream.py` est écrit sur elles : à confirmer avec une clé.

- **Isolation des skills : tenue par le filtre, non par un `HOME` propre.** `~/.agents/skills` est lu quel que soit `VIBE_HOME`
  (`Path.home() / ".agents"`). Un `HOME` propre à l'instance l'écarterait, mais prendrait avec lui l'identité git et la connexion `gh` des
  agents, que Claude garde : refusé. Le profil de l'agent donne `enabled_skills` (les noms que le Kit lui accorde) et, isolé, `skill_paths` (une
  copie de ses skills installés, rangée par son contenu dans `<vibe_dir>/skill-sets/`), et un agent isolé n'a pas `--trust`, si bien que
  `.vibe/skills`, `.agents/skills`, les hooks, les serveurs MCP et le `config.toml` du dépôt ne sont pas lus. **Limites** : une liste
  `enabled_skills` vide active *tous* les skills (`core/skills/manager.py`) : un agent sans skill reçoit un nom qu'aucun skill n'a
  (`debussy:none`) ; et un skill de `~/.agents/skills` qui porte le même nom qu'un skill accordé passerait. Non observé : « tenu, non prouvé ».
- **Refus par motif : non tenu** (confirmé par le code). Un profil d'agent ne garde de `tools.<outil>` que les délais et une `permission`
  qui durcit (`ask`, `never`) : pas de `denylist`/`allowlist` de `bash`. `Bash(rm *)` n'a donc aucun équivalent, et couper `bash` refuserait plus
  que demandé : le motif est **ignoré** par `VibeLocal` (déclaré, non prouvé, comme la lecture seule de l'ADR 0079). Les refus entiers
  (`WebFetch`) tiennent par `--disabled-tools`.
- **`CLAUDE.md` : non lu par Vibe.** Tenu pour un agent isolé : le fichier de contexte que la brique Agent écrit est versé dans les
  `instructions` du profil (limite de Vibe : 65 536 caractères ; au-delà le lancement échoue, rien n'est coupé en silence). **Non tenu**
  pour un agent qui n'est pas isolé : le `CLAUDE.md` du dépôt n'atteint pas Vibe (son `AGENTS.md` si le dossier est de confiance, `--trust`).
- **`.claude/skills` n'est pas lu** : les skills d'un agent non isolé qui n'existent que là ne sont pas chez Vibe (non tenu).
- **Le modèle** : `--model` ne reçoit que le modèle que l'agent déclare (un alias de Vibe) ; le modèle par défaut de l'instance est celui de
  Claude et n'est jamais donné à Vibe. Une session de Vibe démarrée sans modèle affiche ce défaut : son nom ne dit pas ce qui a servi.
- **L'approbation** : `--auto-approve`, l'équivalent de `bypassPermissions` pour des sessions autonomes.
- **La clé** : un lancement exige `MISTRAL_API_KEY` dans `<vibe_dir>/.env` (sans elle, Vibe lirait le trousseau macOS, où une clé du
  développeur pourrait être) ; la `MISTRAL_API_KEY` du shell et toute variable `VIBE_*` sont retirées de l'environnement du run, puis `VIBE_HOME` est
  celui de l'instance. Qui gagne entre le shell et `.env` n'a plus à être mesuré : le shell est retiré.
- **L'arrêt** : le SIGTERM va au groupe, superviseur compris, comme pour Claude : pas de code de sortie écrit, le ledger dit `stopped` ; l'export
  `terminated` de Vibe est lu s'il a eu le temps de l'écrire. Non observé.
- **Rien n'est jugé de ce que Vibe ne dit pas** (D7) : ni outils à l'init (donc les `expects` du propriétaire ne se vérifient pas sur une
  session Vibe), ni remplissage du contexte (donc pas de relève par le seuil), ni coût par modèle (le coût du run est estimé au modèle demandé).
- **Le journal** : le transcript d'un run est le dossier de la session dans `<vibe_dir>/logs/session/unified/<id natif>`.
- **Preuve de bout en bout : non faite, pas de clé.** Aucun agent `harness = "vibe"` n'a répondu : l'id de session et le coût ne sont pas
  consignés. Un faux `vibe` rejoue les fixtures dérivées et fait tourner `VibeLocal` et le superviseur (lancement, observation, arrêt, reprise).

## Amendé (2026-11-27, carte 196, T4b) : le harnais se change depuis la page de l'agent

- **Le Directeur change le harnais d'un agent depuis sa page** (`PATCH /agents/{id}`, `{harness}`), après une confirmation qui dit ce qui est
  remis au défaut et ce que le harnais visé ne tient pas de ce que le fichier déclare : les interdits par motif, les connecteurs `mcp`, la
  relève au seuil de contexte (`identity.unheld`). `claude` s'écrit en retirant la clé ; demander le harnais en place n'écrit rien.
- **Le modèle et l'effort sont retirés dans le même acte**, dans la même écriture du fichier : ce sont des mots du harnais quitté, et le
  fichier ne dit jamais `vibe` avec `opus`. Si la requête en donne, ils restent sur Claude Code et sont refusés sur Vibe.
- **Le changement est refusé tant que le harnais ne peut pas lancer** (`REFUSED HARNESS`, `409`), avec les mots de `Sessions.harnesses()`
  (la même règle que le garde du lancement) ; la page grise le segment et donne ces mots avec un lien vers le compte.
- **Les missions en cours gardent leur harnais** (D5) : le changement vaut pour les prochaines sessions ; « Relever » fait naître la
  mission suivante du fichier tel qu'il est.
- La preuve de bout en bout (une mission Vibe qui répond) reste à faire : elle se fait à la démo de la carte 196.

## Amendé (2026-11-30) : un harnais se dit par ses adaptateurs, jamais par son nom

D2 donnait un adaptateur par harnais, mais les règles autour comparaient encore des noms (`harness == "vibe"` dans Session, Agent, Compte, la
CLI) : un troisième harnais aurait été une retouche de chacune.

- **Chaque adaptateur dit ce qu'est son harnais, une fois.** Le port `AgentRunner` gagne `traits()` : la clé du harnais, le nom que lui donne
  une personne, s'il donne son propre id (D6), si ses modèles sont ceux que Debussy nomme, s'il garde le prompt de la naissance, ce qu'il ne
  tient pas d'un Kit (`pattern`, `connector`, `relief` ; D7). Le port `Provider` du compte gagne `about` : le harnais, le code de son
  `NOT_FOUND`, la ligne « non connecté », la clé qu'est sa connexion s'il se connecte par une clé.
- **Les règles demandent ces faits.** Session les lit de son runner, les briques au-dessus de `Sessions.harnesses()` (`HarnessView`). La liste
  des harnais n'est écrite nulle part : ce sont les adaptateurs donnés à `wire`, le premier étant celui d'une session qui n'en nomme aucun
  (D5), et, pour le compte, celui que l'instance attend et dont le quota est lu (D9).
- **La grammaire d'un fichier d'agent ne connaît plus les harnais** : `harness` est un nom ; qu'il existe, Session le dit, et le fichier qui en
  nomme un inconnu ne se lit pas (`BAD_AGENT`, comme avant).
- **Le garde** : `test_a_harness_is_named_by_its_adapters_alone` (`HARNESS_NAMED`). Un harnais inventé par un test (`zed`) traverse Session.
- **Reste dû** : le vocabulaire des outils est toujours celui de Claude Code (D4) ; `session/stream.py` et la table des fenêtres de contexte
  parlent son flux ; le quota et le compte attendu restent ceux du compte principal ; `debussy start` ne vérifie que son CLI ; la console
  compare encore des noms par endroits.

## Hors périmètre

La traduction des hooks et des serveurs MCP d'un harnais à l'autre ; les sous-agents natifs (la délégation reste `debussy session
tell`) ; l'interface interactive, ACP, `--agent-socket` et `run-server` de Vibe ; les messages lus pendant un run ; le quota Mistral et
son compte attendu ; la connexion Mistral par navigateur ; un troisième harnais.

## Options écartées

- **Le harnais par instance** : coûte autant et interdit le mélange, qui est le besoin (des rôles chez Mistral, d'autres chez Claude).
- **Un vocabulaire d'outils propre à Debussy** : migrer tous les fichiers d'agents pour aucun gain aujourd'hui.
- **ACP comme couture commune** : un protocole interactif, des ponts jeunes (ADR 0009 l'avait vu).
- **Garder `Launch.args` et ajouter ceux de Vibe** : la fuite doublée.
- **Un sous-paquet `session/harness/`** : les gardes d'architecture ne lisent que les fichiers du dossier de la brique.

## Conséquences

La brique Agent ne connaît plus Claude Code ; `session/claude.py` porte ce qu'il en sait, mesures comprises. Les `args` déjà gardés
(sessions, assignations) restent lus par l'adaptateur Claude pour les lignes d'avant et ne sont plus écrits.

## Amendé (2026-12-03, carte 334) : un troisième harnais, `managed`, et le trait `cloud` (ADR 0115)

- **D1.** Un harnais est le CLI **ou la plateforme** d'agent sur lequel une session tourne. Trois : `claude`, `vibe` et `managed` (Claude
  Managed Agents) ; « un troisième harnais » sort du hors-périmètre.
- **D2.** `session/managed.py`, son lecteur pur `session/managed_stream.py` et sa pompe `session/_pump.py`, que le superviseur lance comme
  un CLI ; `account/managed.py` pour le compte. `Traits` gagne `cloud` : le harnais fait tourner ses sessions sur la plateforme de son
  fournisseur, hors de toute machine de l'instance. Les règles qui en dépendent lisent ce trait (0115 D2).
- **D3.** Le Kit devient un agent de la plateforme, un par contenu, gardé dans le dossier du harnais. Il gagne `outgoing`, les dépôts
  partants de son propriétaire, qu'un harnais local ignore (0115 D9).
- **D4.** La dette reste : la plateforme nomme ses outils presque comme Claude Code, et l'adaptateur les y ramène. Un vocabulaire propre à
  Debussy ne paierait rien de plus aujourd'hui.
- **D6, D7.** L'id natif est celui de la session de la plateforme, écrit par la pompe dans sa première ligne ; le coût est le `list_cost`,
  cumulé sur la session (`per_run=False`) ; `unheld` vaut `pattern`, `connector`, `relief`, et les skills de l'instance ne sont pas portés.
- **D8, D9.** Le dossier `.managed-instance/` (`DEBUSSY_MANAGED_DIR`), une clé collée, sans quota ; la clé d'Anthropic du shell est
  retirée de l'environnement de la pompe et des commandes du compte.
- **D10.** La plateforme est épinglée par sa mesure, comme Vibe : son API est en bêta.
