# ADR 0098 — Les connecteurs MCP d'un agent : l'instance les définit, l'agent les nomme, le lancement isole

**Statut** : accepté (2026-11-26), cadrage de la carte 185 validé par le Directeur. **Amende** l'ADR 0090 (le Kit gagne `mcp`) et
l'ADR 0066 (ce que l'isolation d'une session écarte : les connecteurs du compte, en plus des skills du dépôt). Le numéro est le premier
libre de `next` à la rédaction : à revérifier à la fusion. Les sections « Connexion distante » (T1c) et « État » (T2) viendront avec
leurs tickets. La section « Mesures (carte 352, T1) » consigne M1 et M2 (a, b, c).
libre de `next` à la rédaction : à revérifier à la fusion. La section « Connexion distante » (T1c, carte 352) amende D2 ; « État » (T2) est venue avec son ticket.

## Le contexte

Toutes les sessions reçoivent tous les connecteurs du compte Claude et des plugins de l'instance (23 sur `mauricio`). Le Directeur ne
peut pas dire « cet agent a droit à GitHub, pas à Gmail ». On calque le schéma des skills : l'instance définit, l'agent nomme, le
lancement isole.

## Les décisions (T1b : les serveurs locaux)

**D1. Nom d'un serveur** : `^[a-z][a-z0-9-]{0,39}$`. Sans `_`, le nom ne peut pas être ambigu dans `mcp__<serveur>__<outil>`.
Mesuré (T0, `claude` 2.1.332) : le `-` est gardé tel quel ; le `.` et l'espace d'un connecteur du compte deviennent `_`
(`claude.ai Gmail` → `claude_ai_Gmail`).

**D2. `mcp.toml`, à la racine de l'instance**, commité : une table par serveur, avec `command` (texte), `args` (liste) et `env` (liste
de noms `^[A-Z_][A-Z0-9_]*$`). Une clé inconnue, un `env` écrit en table (donc avec des valeurs), un nom de `kernel.work.CONTEXT`
(ADR 0075) ou `url` mêlé à `command` rendent le fichier entier illisible. Un fichier illisible ne définit rien : les agents qui
nomment des serveurs partent sans aucun (on ferme plutôt que d'ouvrir) et la raison est dite (`AgentView.mcp_problem`,
`debussy agent show`, le rail de l'agent). Le fichier est relu quand son `stat` change : un ajout est pris au lancement suivant, sans
redémarrage (mesuré : la config est reprise à chaque lancement, même en `--resume`).

**D3. Valeurs des variables** : lues dans `<instance>/.env.local` (`kernel.dotenv.read`) à chaque lancement, jamais dans le shell ni
dans `settings.env`. Une variable absente : le serveur est écrit sans elle et le run part quand même.

**D4. Fichier de configuration** : `<runtime>/mcp/<sha256[:16]>.json`, en 0600 dans un dossier en 0700, écrit de façon atomique et
nommé par son contenu, jamais purgé (il contient ce que `.env.local` contient, déjà sur disque). Aucune valeur n'est dans le Kit, donc
aucune dans le ledger, ni dans l'environnement du run : elles ne sont que dans l'environnement du serveur MCP. C'est déclaré, pas
prouvé (ADR 0018) : l'agent peut lire ce fichier.

**D5. `Kit.mcp: dict[str, McpServer] | None`.** `None` (clé absente du fichier d'agent) : rien n'est passé, la ligne de commande est
la même octet pour octet, les connecteurs du compte restent. `{}` : mode strict, aucun serveur. Sinon `--mcp-config <fichier>
--strict-mcp-config`. Mesuré : le mode strict écarte les connecteurs claude.ai du compte, ceux d'un `.mcp.json` du dépôt et d'un
plugin ; on n'ajoute donc pas `ENABLE_CLAUDEAI_MCP_SERVERS=false`.

**D6. Noms et définitions.** Les noms viennent de l'agent que la mission garde (sa version) ; les définitions, du `mcp.toml` du moment.
Un serveur nommé mais non défini est retiré du lancement.

**D7. Outils restreints.** Si l'agent restreint ses outils, `ClaudeLocal` ajoute `mcp__<serveur>` (mesuré : cette forme développe tous les
outils du serveur) à `tools` pour chaque serveur donné dont aucun outil n'est déjà nommé : une restriction écrite outil par outil n'est
jamais élargie. Un agent qui ne restreint pas ses outils n'en reçoit aucun ajout.

**D8. Vibe** ignore `kit.mcp` ; son état affiché sera `non lu` (T2) et il ne produira aucune ligne d'attention.

**D9. Version de l'agent** : `mcp` entre dans `VERSIONED`, retiré de l'empreinte quand il vaut `None` : aucun agent existant ne change
de version ; `mcp = []` diffère de l'absence de clé.

## Connexion distante (T1c, carte 352)

**Amende D2.** Une table de `mcp.toml` se définit par `command` (serveur local) **ou** par `url` (serveur distant), jamais les deux : sa
sorte se déduit de cette clé. Un serveur distant admet `url`, `transport` (`http` par défaut, `sse` admis), `env` et `headers`.

- **`url`** est en `https`, ou en `http` vers `localhost`, `127.0.0.1` ou `[::1]` seulement.
- **`headers`** est une table nom → gabarit. Chaque valeur contient au moins une `${VAR}`, chaque `${VAR}` est déclarée dans `env`, et le
  texte autour est admis (`"Bearer ${TOKEN}"`). Un en-tête écrit en dur, qui serait un secret commité, rend le fichier illisible.
- **Lancement.** `<runtime>/mcp/*.json` porte `type`, `url` et `headers`, ces derniers remplis depuis `.env.local` (D3 et D4 valent
  tels quels : 0600 dans un dossier 0700). Un en-tête dont une variable manque est omis, comme une variable `env` d'un serveur local. Une
  seule méthode, `McpServer.config`, traduit un serveur en entrée `mcpServers`.
- **Le lancement n'écrit rien chez Claude Code, et n'a pas de login OAuth.** Un agent reçoit un serveur distant par un en-tête que
  `.env.local` fournit, dans le `<runtime>/mcp/*.json` de son run (M2a = non : `claude mcp login` ne lit pas ce fichier). **Le login (T4,
  ci-dessous) amende cela** : `debussy account login --mcp` écrit bien le serveur dans les réglages de Claude Code, en portée locale d'un
  dossier à lui, et lance son login OAuth. M1 = non : aucun connecteur `claude.ai …` n'est connecté par Debussy.
- **Une version antérieure de Debussy** lit `url` comme une clé qu'elle ne connaît pas : le fichier est illisible, donc elle ferme.
- **Console.** Une pastille de sorte (`local`, `distant`) paraît sur le catalogue et dans « Attacher » ; la page d'un serveur distant
  montre son url et les gabarits de ses en-têtes, jamais une valeur.

## Login d'un serveur distant (T4, carte 352)

**Amende la section précédente.** `debussy account login --mcp <serveur>` (et la région de la console) déclare le serveur que `mcp.toml`
définit à Claude Code, **avec exactement** son nom, son url et ses en-têtes (le jeton est rangé sous cette empreinte : M2b), puis lance
`claude mcp login <nom> --no-browser`, relaie l'adresse et attend l'URL de redirection collée. Un serveur `command` n'a pas de login
(INVALID `LOCAL_SERVER`), un nom que `mcp.toml` ne définit pas non plus (NOT_FOUND `NO_SERVER`, un connecteur `claude.ai …` compris).

- **Où.** `claude mcp add --scope local`, lancé depuis `<runtime>/mcp-login/`, avec le `CLAUDE_CONFIG_DIR` de l'instance : jamais la portée
  user. Claude Code range un serveur local par dossier de travail (`projects[<dossier>]` du `.claude.json`).
- **Isolation, mesurée avec le vrai `claude` 2.1.337** (dossier Claude jetable, hors de l'instance ; `<runtime>/mcp-login/` avec `notion`
  ajouté ; un banc `<runtime>/benches/12`, un clone `<runtime>/clones/trunk` et son worktree `<runtime>/clones/wt`, un parent
  `<runtime>`) : `claude mcp list` depuis `mcp-login` montre `notion` ; depuis le banc, le worktree, le clone et le parent, il répond « No MCP
  servers configured ». Une session `claude -p … --output-format stream-json` sans `--mcp-config`, lancée depuis le banc et depuis le
  worktree, a `mcp_servers: []` dans son `init` ; depuis `mcp-login`, `[{notion, source: local}]`. **Un agent sans clé ne reçoit donc pas
  le serveur du login**, tant que son dossier de travail n'est ni `mcp-login` ni dessous. Le test de T4 ne prouve que ce qu'il peut
  prouver avec le faux : la portée `local`, un dossier `<runtime>/mcp-login`, et qu'il n'est l'ancêtre d'aucun banc ni clone ni copie.
  Cette mesure est faite à la main : elle est à refaire si Claude Code change sa règle de portée.
- **Ce que la valeur d'un en-tête laisse.** `mcp add` reçoit la valeur de l'en-tête sur sa ligne de commande, le temps de l'appel, et
  Claude Code la garde dans le `.claude.json` du dossier Claude de l'instance (`projects[<runtime>/mcp-login]`, sa sortie l'affiche
  `[REDACTED]`). **Elle n'est jamais retirée** quand une table est renommée, change d'url ou disparaît de `mcp.toml` : seul le prochain
  login du même nom la remplace (`mcp remove` d'abord). Debussy ne la cite dans aucune erreur ni aucune vue.

## État (T2)

**D10. Une règle d'état, pure, dans Agent** (`model.connectors`), sur les runs terminés des 30 derniers jours. Session garde, à la fin de
chaque run, ce que l'`init` et les appels ont dit de chaque serveur (`run_servers`, V20 ; `runs.servers`, la liste donnée, `''` si le Kit
ne disait rien) sous une clé unique : `server_key`, tout caractère hors `[A-Za-z0-9_-]` devient `_` (`claude.ai Gmail` et
`mcp__claude_ai_Gmail__…` se rejoignent, mesuré en M4). Le statut inconnu d'un `init` se lit `pending`.
- Verdict d'un run : `connecté` (un appel réussi, ou `connected` à l'`init`) ; `en échec` (`failed` ou `needs-auth` à l'`init`, aucun appel réussi) ;
  sinon aucun. Un appel en échec seul ne juge rien : ce peut être une erreur métier.
- État d'un serveur : le verdict du dernier run qui en a un, sinon `inconnu` ; `non défini` l'emporte sur l'historique.
- Agent à clé : seuls les runs où le serveur était donné comptent. Fuite (`non déclaré`) : un serveur vu sans avoir été donné au dernier run
  strict terminé de l'agent, donc la ligne disparaît dès qu'un run propre suit.
- Agent sans clé : les serveurs vus qui ont été appelés ou sont en échec ; les autres sont nommés dans `idle` (des noms, plus un compte, depuis le point UX 68 : la console les liste). `suggested` : les serveurs appelés ;
  `to_define` : ceux que `mcp.toml` ne définit pas.
- Ordre : en échec, non défini, inconnu, connecté, non lu ; à égalité, par nom. `problems` = en échec + non défini + fuites.
- Vibe : `non lu`, aucun problème, aucune fuite.

**D11. Pas de rattrapage** : l'historique commence avec les runs qui se terminent après la migration V20 ; un run arrêté à la main ne garde
rien. **D13.** Le nom affiché d'un connecteur est sa clé normalisée (`claude_ai_Gmail`). **D14.** La lecture ne touche que le ledger, et
`mcp.toml` quand son `stat` a bougé : aucune trace, aucun processus.

## Catalogue (T1, carte 307)

Une règle pure, `model.catalogue`, rassemble par serveur ce que `model.connectors` juge pour chaque agent.

- **Section de l'instance** = serveurs définis ∪ nommés. Un serveur nommé sans être défini est `undefined`. Sinon son état est le pire
  de ceux des agents qui le nomment ; nommé par personne, le pire des lignes « compte » (agents sans clé) qui l'ont vu, et `unknown` à
  défaut. Ordre `WORST_FIRST`, puis le nom.
- **« Vus dans les runs »** : les clés ni définies ni nommées, tirées des lignes des agents sans clé et des fuites, triées par appels.
  Leur `source` est `claude.ai` (préfixe `claude_ai_`) ou `account`. Une ligne y entre si un run l'a appelée **ou** l'a vue en échec
  (champ `failed`, carte 352, T2) : un connecteur du compte en `needs-auth` n'est jamais appelé, et il doit rester visible.
  **Amendé (point UX 68)** : un connecteur du compte vu par un agent sans clé y entre aussi quand personne ne l'a appelé, sinon la
  Bibliothèque annonçait zéro connecteur à une instance qui en reçoit ; la console nomme la section « Du compte ». Une fuite n'y entre
  qu'appelée, comme avant.
- **`mcp_failed` ne compte que la section de l'instance** (carte 352, T2) : un échec n'est un souci de l'attention que pour un serveur
  défini ou nommé, même s'il n'a été vu que par un agent sans clé. Les autres échecs restent sous « Vus dans les runs ». L'attention
  ne propose plus de commande de login tant que le domaine n'en porte pas (T4) ; son acte `connectors` ouvre la page des connecteurs.
- **Usages par agent** : mode (`strict`, `account`, `unread`), état, appels, dernier run. Les appels d'un serveur sont la somme de ses
  usages, son dernier run le plus récent.
- **Variables** : un serveur dit ses variables (`env`) présentes ou absentes, par leur nom. `.env.local` est lu par
  `Connectors.present(names)`, qui ne rend que des noms (`kernel.dotenv.present`) : aucune valeur ne sort de l'adaptateur, donc aucune
  vue ne peut la porter. **Amende D14** : la lecture touche le ledger, le `stat` de `mcp.toml` et les noms de `.env.local`.
- `to_fix` compte une fois chaque serveur de l'instance en échec, non défini ou dont une variable est absente.

## Attache (T2, carte 307)

- **`edit` est la seule écriture** de la clé `mcp` : `connect`, `disconnect`, `strict`, `account`, une écriture (`Folder.write`) calculée
  sur le texte relu sous le verrou des agents, donc deux attaches n'en perdent aucune. La même clé n'écrit rien.
- **Le passage en strict est gardé par le domaine.** Un `connect` sur un agent sans clé est refusé (REFUSED `STRICT`) sans `strict`, et
  le refus dit ce que l'agent perdrait : ni la CLI, ni l'API, ni un agent ne le font sans le vouloir. `model.strict_plan` (pure) en
  dit le détail (`AgentConnectors.strict`) : ce qu'il garde (les serveurs définis, préremplis s'ils sont appelés), ce qu'il perd.
- **`strict_plan(id, keep)` se calcule pour une clé donnée** : ce que la clé `keep` garde, ce qu'elle perd (les connecteurs du compte qu'elle
  ne nomme pas, appelés ou en échec) et combien jamais appelés. Ce qu'on attache n'est jamais perdu. La CLI (refus, exit 3) et la console
  (la boîte de dialogue, à chaque case cochée, par `GET /agents/{id}/strict?keep=…`) montrent ce plan sans le recalculer. Le mode d'une clé
  (`strict`, `none`, `account`, `unread`), les décomptes du catalogue et les serveurs attachables sont de même dits par la brique.
- **Détacher le dernier serveur écrit `mcp = []`** : l'agent reste strict, sans aucun serveur ; il ne revient pas aux connecteurs du
  compte. Pour y revenir, `account` retire la clé. La console le dit (le mode « aucun », la note de l'onglet) et le toast d'un détachement
  n'offre pas « Annuler » : seul le passage en strict a un retour.
- **`account` retire la clé** : le retour aux connecteurs du compte, le fichier rendu octet pour octet. Refusé (INVALID `MCP`) avec
  `connect`, `disconnect` ou `strict`.
- **`strict` seul écrit `mcp = []`** sur un agent sans clé, après le même plan de pertes que le passage en strict, et n'écrit rien sur
  un agent qui a une clé : le mode « aucun » est la forme vide de `strict`, sans nouveau verbe (carte 352, T7a).
- L'effet vient à la prochaine mission (D6) : `mcp` est dans `VERSIONED`, une mission née avant garde sa version.

## Mesure par outil (T3, carte 307)

D11 s'étend : le détail par outil commence avec les runs qui se terminent après la migration 120 (`session.SCHEMA_V26`), sans rattrapage.

- `run_tools(run_id, server, tool, ok, ko)` garde, à la fin du run et au même appel que `run_servers`, les appels par outil
  (`mcp__<serveur>__<outil>`, `trace.MCP_TOOL` en lit les deux). `runs.tools` vaut 1 pour un run qui a gardé ce détail, NULL pour un run
  terminé avant : c'est le patron de `runs.instructions` (V21), et il dit d'où part le détail sans lire d'horloge de migration.
- `Sessions.server_usage(server, days=30)` rend les jours (zéros compris, pris de `run_servers`, donc valables aussi avant la migration),
  les outils (avec les rôles qui les ont appelés et le départ du dernier run), `since` (la fin du premier run à `tools = 1`) et `before`
  (les appels des runs sans détail). Le jour est celui du départ du run, comme la série de `agent costs`.
- `debussy agent connectors --name <serveur>` imprime une ligne par outil, `tools since <jour>` et une ligne « before <jour>, no detail »
  pour les runs d'avant.

## Mesures (carte 352, T1)

`claude` 2.1.337, 2026-12-04, macOS. Dossier Claude : celui de l'instance (`CLAUDE_CONFIG_DIR`). Dossier de travail : `/tmp/card-352/mesures/`
(hors dépôt), avec un `.mcp.json` qui déclare `fuite` (stdio). Aucun jeton, aucune valeur d'en-tête ni identifiant d'organisation n'est
imprimé ni consigné ; les adresses d'autorisation sont coupées avant leur `?`.

Ligne commune, lue à la seule ligne `system/init` (noms et statuts de `mcp_servers`) :
`claude -p ok --model haiku --output-format stream-json --verbose --max-turns 1 --no-session-persistence --setting-sources "" [options]`.

### M1 : un lancement strict garde-t-il un connecteur claude.ai nommé ?

Forme du connecteur (`claude mcp list`, `claude mcp get "claude.ai Gmail"`) : scope « claude.ai config », transport http, hôte
`gmailmcp.googleapis.com`. Témoin sans option : les quatre connecteurs du compte, jamais `fuite` (en attente d'approbation, donc absent).

| Candidat | Options en plus | `init` |
|---|---|---|
| (i) | `--mcp-config m1.json --strict-mcp-config`, `gmail` = `{"type":"http","url":"https://gmailmcp.googleapis.com/mcp/v1"}` | `gmail: connected`, rien d'autre |
| (i) contre-essai | même nom, autre chemin d'url | `gmail: failed` |
| (i) contre-essai | `docs`, `stripe`, `inklyne` déclarés par l'url de leur connecteur | `docs: failed`, `stripe: needs-auth`, `inklyne: needs-auth` (alors que `claude.ai Inklyne` est connecté dans le compte) |
| (ii) | `--settings '{"allowedMcpServers":[{"serverName":"claude.ai Gmail"}]}'`, avec et sans strict ; variantes `claude_ai_Gmail`, `Gmail`, `serverUrl` | `[]` : la liste d'admission ferme tout, Gmail compris |
| (iii) | ligne de (i) + `ENABLE_CLAUDEAI_MCP_SERVERS=true` | identique à (i) : D5 tient, le strict écarte toujours le compte |

**Verdict M1 : non, au sens voulu.** Aucun candidat ne garde *le connecteur claude.ai* : (ii) l'écarte, (iii) ne change rien. (i) donne
un serveur *déclaré* par nous, qui se connecte pour Gmail seulement : le même nom d'hôte en `docs`, `stripe` ou `inklyne` ne reprend pas
le jeton du compte. Le succès de Gmail n'est donc pas une reprise générale du connecteur du compte ; sa cause reste inconnue : ce n'est
pas un jeton `mcpOAuth` (M2b : aucune entrée `gmail`). Nom sous lequel Gmail paraît en (i) : `gmail`, jamais `claude_ai_Gmail`.

### M2 : le login d'un connecteur distant

- **Aide** : `claude mcp login [options] <name>`, « Authenticate with an MCP server (HTTP, SSE, or claude.ai connector) » ; une seule
  option, `--no-browser` (« Print the authorization URL instead of opening a browser … paste the redirect URL back when prompted »).
  **Pas d'option `--mcp-config`** (`error: unknown option '--mcp-config'`).
- **M2a : non.** `claude mcp login linear --no-browser` avec un serveur défini seulement dans `m2.json` répond
  `No MCP server named "linear". Configured servers: …` : la commande ne lit que les portées de Claude Code (user, project, claude.ai,
  plugins). Un serveur de `.mcp.json` non approuvé est refusé de même (« awaiting approval »).
- **Invite exacte**, sur un connecteur claude.ai (`claude mcp login "claude.ai Stripe" --no-browser`, stdin fermé, interrompu) :

  ```
  Visit this URL to authorize:
    https://claude.ai/api/organizations/<org>/mcp/start-auth/<id>?<query elided>

  Once authorized on claude.ai, the connector will be available the next time you start Claude Code.
  ```

  Pas de code à recoller pour un connecteur claude.ai : l'autorisation se finit sur claude.ai. L'invite « paste the redirect URL » d'un
  serveur propre n'a pas pu être relevée (aucun serveur défini dans les portées) : relevée ensuite (voir ci-dessous).
- **Invite d'un serveur propre** (relevée par le Directeur, `notion`, `https://mcp.notion.com/mcp`) :
  `claude mcp add --transport http notion https://mcp.notion.com/mcp` écrit « Added HTTP MCP server notion … to local config » (portée
  **locale d'un projet**, dans le `.claude.json` du dossier Claude, `[project: …]`) ; puis `Starting authentication for "notion"…`,
  `Visit this URL to authorize: <url>`, `Waiting for authorization… (^C to cancel)`, `Or paste the redirect URL here: `, et, une fois
  fini, `Authenticated with "notion". Its tools are now available in Claude Code.` L'invite demande **l'URL de redirection**, pas un code.
- **M2b : la clé du jeton est le nom plus une empreinte de la configuration.** Où : sur macOS, l'élément du trousseau
  `Claude Code-credentials-<8 hex>`, avec `<8 hex>` = les 8 premiers hex du sha-256 du chemin de `CLAUDE_CONFIG_DIR` (ici `1fc95154` ;
  sur Linux, `$CLAUDE_CONFIG_DIR/.credentials.json`). Sa valeur est un JSON à deux clés, `claudeAiOauth` et `mcpOAuth`. Les clés de
  `mcpOAuth` ont la forme `<nom>|<16 hex>` (`notion|eac663…`, `inklyne|…`, `stripe|…`, `plugin:hostinger:hostinger|…`) ; les champs
  (noms seuls) d'une entrée complète : `accessToken`, `refreshToken`, `expiresAt`, `clientId`, `issuer`, `redirectUri`, `scope`,
  `serverName`, `serverUrl`, `discoveryState` ; une entrée sans login n'a que `accessToken`, `discoveryState`, `serverName`, `serverUrl`.
  Les connecteurs claude.ai (`claude.ai Gmail`…) n'y figurent pas sous ce nom. Contre-essais, sans nouveau login (sessions `-p` strictes
  avec `--mcp-config`, `notion` connecté au départ) :

  | Configuration | `init` | Clé lue |
  |---|---|---|
  | `notion`, même url | `notion: connected` | `notion\|eac663…` |
  | `notion2`, **même url**, autre nom | `needs-auth` | `notion2\|eac663…` : même empreinte, autre nom, jeton absent |
  | `notion`, **autre url** (`…/mcp/other`) | `needs-auth` | `notion\|1400bf…` : autre empreinte |
  | `notion`, même url, **un en-tête en plus** | `needs-auth` | l'empreinte couvre aussi les en-têtes |

  Le jeton de `notion\|eac663…` reste intact après chaque contre-essai : un contre-essai ne le perd pas, il crée seulement une entrée
  vide à côté. **Conclusion** : renommer une table `mcp.toml`, changer son url ou ses en-têtes demande un nouveau login, et l'ancien jeton
  reste orphelin dans le trousseau. À noter : `Gmail` de M1 (i) se connecte sans entrée `mcpOAuth` ; la cause reste inconnue.
  Piège de mesure : Claude Code garde un cache `mcp-needs-auth-cache.json` dans le dossier Claude, **par nom** de serveur : un seul
  échec `needs-auth` sous un nom masque ensuite le bon jeton pour ce nom (`notion: needs-auth` à tort), jusqu'à l'expiration du cache. Les
  mesures retirent à la main l'entrée qu'elles ont écrites. Le faux `claude` de T4 n'a pas à l'imiter, mais Debussy peut y rencontrer
  ce faux `needs-auth` après un essai raté.
- **M2c : oui.** Depuis `/tmp/card-352/mesures/`, la ligne commune avec `--mcp-config m2.json --strict-mcp-config` (`notion` seul,
  `type http`, la même url) donne `notion: connected`, deux fois de suite ; sans strict, `notion` plus les quatre connecteurs du compte
  (dont `claude.ai Stripe: needs-auth`). Le login fait par `claude mcp add` + `claude mcp login` dans **une portée de projet local** vaut
  donc pour une session stricte qui redéfinit le même serveur, à même nom, url et en-têtes (dossier Claude identique).
  Mesure faite sans retirer `notion` des portées (à retirer par le Directeur : `claude mcp remove notion`, dans le projet `libon-tempo`).

### Ce que les mesures décident pour T3 à T6

- **T6 (sorte `account`) : retirée**, puisque M1 = non. Les agents sans clé qui appellent un connecteur du compte restent sans clé ; T2
  les rend silencieux. T6 garde le lien « Ouvrir claude.ai ↗ » du designer.
- **T4 et T5 (login depuis Debussy)** : M2a = non (`mcp login` ne trouve pas un serveur défini dans `--mcp-config`), mais M2b et M2c = oui :
  un jeton obtenu une fois sert aux sessions strictes. T4 doit donc **déclarer le serveur dans une portée de Claude Code avant le login**
  (`claude mcp add --transport http <nom> <url>`, **avec exactement** le nom, l'url et les en-têtes de `mcp.toml`, puisque l'empreinte les
  couvre), puis lancer `claude mcp login <nom> --no-browser` et relayer l'adresse ; l'invite attend l'**URL de redirection** collée, pas
  un code (le faux `claude` imite les lignes ci-dessus). Cela écrit dans une portée de Claude Code, que la règle « on n'écrit pas dans
  ces portées » interdit pour l'`add` du dossier de l'instance : l'ajout doit se faire en portée **locale d'un dossier précis** (celui d'où
  T4 lance le login, hors de tout projet des agents), jamais en portée user, pour ne rien donner aux agents sans clé (que le dossier de
  travail d'un agent ne voit pas ce serveur se mesure avec le vrai `claude` : section « Login d'un serveur distant (T4) »). M1 = non : aucun
  connecteur claude.ai n'est connecté par Debussy. Un
  changement de nom, d'url ou d'en-têtes d'une table rend le jeton orphelin : l'attention doit dire « à reconnecter ». Décision
  d'architecture à confirmer par le Directeur avant T4.
- **T3 (sorte `url`)** : se limite aux en-têtes lus dans `.env.local` (`url`, `headers` avec `${VAR}`). On n'écrit pas dans les portées de
  Claude Code (`claude mcp add` élargirait aux agents sans clé). Version minimale de `claude` pour `mcp login` : 2.1.336 ; 2.1.337 l'a.

## Risques

- Un connecteur qui fuit malgré le mode strict (plugin, `.mcp.json`) : mesuré absent avec cette ligne de lancement ; l'état
  `non déclaré` (T2) le surveillera.
- Une reprise sans `--mcp-config` n'affiche aucun connecteur du compte à l'`init` (m3d) : cause non élucidée, sans effet ici puisqu'un
  agent à clé passe sa config à chaque lancement.
