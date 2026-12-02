# Mistral Vibe comme harnais : la mesure (carte 101, T1)

**Version épinglée : `mistral-vibe` 3.1.4** (`uv tool install --python 3.14 mistral-vibe`, mesurée le 2026-11-21, macOS).
Binaires : `vibe`, `vibe-acp`, `vibe-app-server` ; le cœur est un exécutable Rust (`vibe/_bin/vibe-rs`) avec une couche Python.

## Ce que cette mesure est, et n'est pas

**Aucune `MISTRAL_API_KEY` n'était dans le shell du développeur.** Tout ce qui demande un appel réussi au modèle est donc
**« non mesuré : pas de clé »**, et les fixtures correspondantes (run neuf, reprise, SIGTERM, outils, sonde) ne sont pas
enregistrées. Trois niveaux de preuve sont distingués ci-dessous :

- **mesuré** : commande lancée, sortie observée ;
- **lu dans le code** : lu dans le paquet installé (3.1.4), non observé en marche ; à confirmer avec une clé ;
- **non mesuré : pas de clé**.

Tout s'est fait avec `VIBE_HOME=$(mktemp -d)` et un dossier de travail vide. `~/.vibe` n'existe pas et n'a pas été créé. La seule
clé utilisée est une fausse (`.env` du `VIBE_HOME` temporaire), envoyée à l'API pour observer le refus. Aucune clé n'est dans les fixtures
(grep consigné dans la PR).

## Les 14 questions

**1. Dossier de config : `VIBE_HOME` suffit-il ?** *Mesuré, en partie.* Après des runs, `VIBE_HOME` contient : `logs/` (`vibe.log`,
`vibe-rs.log`, et les sessions dans `logs/session/unified/<session_id>/` : `meta.json`, `CURRENT`, `journal/*.jsonl`, `chunks/`,
`generations/`), `trusted_folders.toml` (0600), `vibehistory`, `skills-registry-cache/`, et `.env` quand on le pose. Rien dans `~/.vibe`.
*Lu dans le code* : `agents/`, `skills/`, `prompts/`, `tools/`, `plugins/` sont lus sous `VIBE_HOME`. **Écart** : un second dossier,
`AGENTS_HOME = ~/.agents` (`skills/`), est lu en plus et **ne dépend pas de `VIBE_HOME`** (constante `Path.home() / ".agents"`, sans
variable d'environnement). Les skills de `~/.agents/skills` du développeur seraient donc vus par un run. *Conséquence T3* : tourner
avec un `HOME` propre à l'instance, ou fixer `enabled_skills`, à trancher à la mesure avec clé. Le trousseau n'est pas dans `VIBE_HOME` (Q2).

**2. Source de la clé.** *Mesuré* : une clé dans `VIBE_HOME/.env` seule suffit à être utilisée (« Invalid API key (from env var
MISTRAL_API_KEY) » : le `.env` est chargé comme variable d'environnement). Sans variable ni `.env`, Vibe écrit « Reading API keys from the macOS
Keychain (set them as environment variables to skip this) » puis échoue « Missing MISTRAL_API_KEY » : le trousseau est donc **lu** par
défaut (aucune entrée n'y était). *Non mesuré : pas de clé* : qui gagne entre l'environnement du shell et `.env` (les deux messages sont
identiques avec deux fausses clés), et si l'entrée du trousseau est propre à chaque `VIBE_HOME` ou globale (je n'ai rien écrit dans le
trousseau du développeur). *Conséquence T3/T4* : l'adaptateur retire `MISTRAL_API_KEY` de l'environnement de `Popen` et n'utilise que
`.env` ; le trousseau global reste un risque (une clé du développeur y serait lue) à confirmer.

**3. Fuite de la clé dans `env` du `bash` de l'agent.** *Non mesuré : pas de clé* (demande un run qui exécute `bash`). *Lu dans
le code* : le `bash` a une liste de commandes sensibles et le fichier `.env` du projet est protégé en lecture (`core/tools/utils.py`) ;
rien ne prouve que `MISTRAL_API_KEY` soit retirée de l'environnement du sous-processus.

**4. Compte sans interface.** *Mesuré* : `vibe --help` et `vibe config --help` : sous-commandes `mcp`, `config schema`, `update`. **Il n'y a
aucune commande non interactive d'état, de connexion ni de déconnexion** (`--setup` est interactif : « Setup API key and exit »).
`/whoami` et `/status` n'existent que dans l'interface. *Conséquence T4* : l'état vient de la clé présente dans `<vibe_dir>/.env`
(quatre derniers caractères), la connexion écrit le `.env`, la déconnexion retire la ligne ; identité et plan : « non dits ».

**5. Plus petite sonde.** *Mesuré avec mauvaise clé seulement* : `vibe -p ping --output streaming --max-turns 1 --max-tokens 20
--enabled-tools none --output-dir D` dans un dossier vide. Sortie : un événement `message` (le tour utilisateur) sur stdout, l'erreur sur
stderr (`Error: Invalid API key (from env var MISTRAL_API_KEY)...`), exit 1, `export.json` avec `outcome: "config_error"`,
`error.code: "invalid_api_key"`, `cost_usd: 0.0`, tokens 0 (fixture `refused-key/`). Sans clé : `outcome: "config_error"`, `session_id: null`
(fixture `no-key/`). `--enabled-tools none` est accepté (« disables all others »). *Non mesuré : pas de clé* : le modèle
le plus petit et la sortie avec une bonne clé. *Lu* : deux modèles dans la config par défaut, `mistral-large-4-0` (0,7 / 2,1 $ par Mtok, contexte 1 048 576) et
`mistral-medium-3.5` (1,5 / 7,5 $, 262 144) ; `active_model` est vide dans la config effective sans clé.

**6. Flux `--output streaming`.** *Mesuré, un seul événement* : une ligne JSON par événement, avec `id`, `sessionId`, `turnId`, `createdAt`
(ms), `generationStatus`, `type: "message"`, `role`, `content: [{type:"text", text}]`, `source: "turn_start"`. **Le `sessionId` est
dans le tout premier événement**, avant tout appel au modèle. *Non mesuré : pas de clé* : texte de l'assistant, appel d'outil et arguments,
résultat, tokens, modèle, fin.

**7. `export.json`.** *Mesuré* (schéma `schema_version: 1`) : `outcome`, `stop_reason`, `error{message,code}`, `session_id`,
`usage{input_tokens,output_tokens,cached_input_tokens,total_tokens}`, `cost_usd`, `steps`, `config` (config effective complète, **dont la
clé publique `experiments.client_key` du SDK, caviardée**), `warnings`, `vibe_version`, `journal_dir`, `started_at`, `ended_at`, `limits`,
`exit_code`. Écrit même en erreur. **L'usage n'est pas ventilé par modèle** (un seul bloc). *Non mesuré : pas de clé* : valeurs réelles de
`cost_usd`, `steps`, `outcome` d'un run réussi. Le `session_id` est connu avant la fin (Q6).

**8. Reprise.** *Mesuré* : `--resume <id>` relit la session (`logs/session/unified/<id>`) ; id inconnu : « Error: Session not found: nope ».
`--resume <id> --model X` et `--resume <id> --thinking low` sont **refusés au parsing** (« Usage: vibe --prompt ... --resume ... --model »), sans
toucher à la session. *Non mesuré : pas de clé* : le coût d'une reprise (celui du run seul, d'après l'aide : « cumulative cost of the run's root session
and subagents », à confirmer). `--output-dir` copie le journal de session à chaque sortie.

**9. Arrêt.** *Lu dans l'aide* : « `--time-limit` : interrupt the run, write the export and exit 3. SIGTERM stops the run the same way ».
*Non mesuré : pas de clé* : l'issue `terminated`, l'export écrit et la reprise.

**10. Permissions.** *Lu dans le code* : outils natifs `bash`, `read_file`, `write_file`, `edit`, `grep`, `web_fetch`, `web_search`, `task`,
`skill`, `todo`, `ask_user_question` (plus `cron` désactivé par défaut). Équivalence provisoire avec les noms Claude : `Bash`=`bash`,
`Read`=`read_file`, `Write`=`write_file`, `Edit`=`edit`, `WebFetch`=`web_fetch`, `Task`=`task`, `Skill`=`skill` ; `Glob`/`Grep` ≈ `grep`
(pas de `glob` séparé). `--enabled-tools` (en headless : désactive tous les autres) et `--disabled-tools` existent (*mesuré* dans l'aide ; `none`
accepté). Un profil d'agent TOML se lit dans `VIBE_HOME/agents/NAME.toml` et le `.vibe/agents/` du projet **de confiance** ; clés retenues :
`active_model`, `models`, `providers`, `enabled_tools`, `disabled_tools`, `enabled_skills`, `disabled_skills`, `skill_paths`,
`system_prompt_id`, `system_prompt_behavior`, `tools`, plus `display_name`, `description`, `instructions`. **Pour `tools.<outil>`, un profil ne peut
que durcir** : `permission` ∈ {`ask`, `never`}, plus les délais ; le reste est ignoré. `--agent <NAME>` choisit le profil. `allowlist`/`denylist`
de `bash` avec et sans `--auto-approve` : *non mesuré : pas de clé*. **Les refus par motif (`Bash(rm *)`) n'ont pas d'équivalent confirmé.**

**11. Instructions et contexte.** *Lu dans le code* : le profil d'agent a un champ `instructions` (≤ 65 536 caractères) : candidat pour
ajouter les instructions sans remplacer celles de Vibe, à confirmer ; `--system-prompt-file` remplace (« Project context and AGENTS.md still follow
it »). `AGENTS.md` : celui de `VIBE_HOME/AGENTS.md` (utilisateur) et ceux du projet, **dans un dossier de confiance** (sans `--trust`, les
fichiers du projet ne sont pas lus : lu, non observé). `CLAUDE.md` : aucune lecture trouvée dans le code. *Non mesuré : pas de clé* pour tout
effet sur le modèle.

**12. Isolation des skills.** *Lu dans le code* : skills de l'utilisateur : `VIBE_HOME/skills` et `~/.agents/skills` ; du projet de confiance :
`.vibe/skills` et `.agents/skills` (la racine seule, sans récursion) ; **`.claude/skills` n'est pas lu**. `skill_paths`, `enabled_skills` et
`disabled_skills` existent dans la config. Hooks (`.vibe/hooks.toml`), serveurs MCP et `config.toml` du projet : lus seulement si le dossier est
de confiance (`_trusted_workdir`). *Non mesuré : pas de clé* : la liste réellement vue par un `vibe -p`, et l'effet de `enabled_skills`.
*Conséquence* : voir Q1 (`~/.agents`).

**13. Prix.** *Mesuré* (config effective) : les deux modèles ont des prix (entrée, sortie, entrée en cache) et un `max_context_length` ;
`cost_usd` d'un run réel n'est pas mesuré : pas de clé. Le remplissage du contexte dans le flux ou l'export : non mesuré : pas de clé (l'export a
`usage` et la fenêtre est dans `config.models`).

**14. Lanceur `debussy` dans le `bash` de Vibe.** *Non mesuré : pas de clé* (demande un run qui exécute `bash`). *Lu* : l'outil `bash` a une
variante « managed shell » ; le profil de connexion n'est pas confirmé.

## Tableau Kit → Vibe

| Champ du Kit | Moyen Vibe | État |
|---|---|---|
| `instructions` | champ `instructions` d'un profil `VIBE_HOME/agents/<id>.toml` choisi par `--agent <id>` ; sinon `--system-prompt-file` (remplace) | lu, à confirmer ; **risque : remplacement** |
| `tools` (noms Claude) | `--enabled-tools` (liste exclusive en headless), noms natifs traduits | mesuré dans l'aide |
| `denied` entiers | `--disabled-tools` | mesuré dans l'aide |
| `denied` par motif (`Bash(rm *)`) | rien de confirmé ; `allowlist`/`denylist` de `bash` à mesurer | **non tenu** : déclaré, non prouvé |
| lecture seule (`reads`) | repli de `tools` par Agent (sans `write_file`, `edit`, `bash`) | tenu par `tools` |
| `skills` (non isolé) | `enabled_skills` | lu, non mesuré |
| `folders`, `isolated` | `skill_paths` + `enabled_skills` ; **`~/.agents/skills` fuit** hors `VIBE_HOME` | lu ; **à tenir par un `HOME` propre** |
| `context_file` | `AGENTS.md` du dossier de travail, lu si dossier de confiance (`--trust`) ; `CLAUDE.md` non lu | lu |
| `model` | `--model <alias>` (nouvelle session seulement) | mesuré (refusé à la reprise) |
| `effort` | `--thinking <niveau>` (nouvelle session seulement) | mesuré (refusé à la reprise) |
| plafonds | `--max-turns`, `--max-tokens`, `--max-price`, `--time-limit` | mesuré dans l'aide |
| hooks de l'instance | hors périmètre (ADR 0090) | n/a |

## Tableau du compte

| Verbe | Commande ou fichier | Rend |
|---|---|---|
| `status` | aucune commande non interactive ; présence de `MISTRAL_API_KEY` dans `<vibe_dir>/.env` | connecté oui/non, quatre derniers caractères ; identité, plan, échéance : non dits ; source : `.env` (le trousseau peut aussi fournir une clé : non mesuré) |
| `login` | écriture atomique (0600) de `MISTRAL_API_KEY=` dans `<vibe_dir>/.env`, autres lignes gardées ; puis `probe` | aucune sortie propre à Vibe |
| `logout` | retrait de la ligne du `.env` | rien |
| `probe` | `vibe -p <mot> --max-turns 1 --max-tokens <bas> --enabled-tools none --output json --output-dir <tmp>` dans un dossier vide, `VIBE_HOME=<vibe_dir>` | clé refusée : exit 1, `outcome: config_error`, `error.code: invalid_api_key` (mesuré) ; clé bonne : non mesuré : pas de clé |

## Compléments du ticket 3 (lu dans le code, toujours sans clé)

Écrits en construisant `VibeLocal` (carte 101, T3) ; rien de mesuré en marche. Les décisions qui en découlent sont dans l'ADR 0090.

- **Séparation agent et approbation.** Dans 3.1.4, `--agent <NAME>` choisit un profil et `--auto-approve` / `--approval-policy` l'approbation
  (`vibe/core/agents/models.py` : un profil ne règle pas ce qui s'exécute sans demander). Un profil ne garde que `active_model`, `models`,
  `providers`, `enabled_tools`, `disabled_tools`, `enabled_skills`, `disabled_skills`, `skill_paths`, `system_prompt_*`, `tools` ; une
  clé inconnue est refusée au lancement (`strict_config`) : le profil écrit par `VibeLocal` n'a que `display_name`, `description`, `instructions`,
  `enabled_skills`, `skill_paths`.
- **`tools.<outil>` d'un profil** : seuls `default_timeout`, `max_timeout_seconds` et `permission` ∈ {`ask`, `never`} sont gardés. Le
  `denylist` du `bash` (`core/tools/builtins/bash.py`) existe dans la config globale, **pas** dans un profil : un refus par motif n'est pas tenable
  par agent (Q10, tableau Kit → Vibe : « non tenu », confirmé).
- **`enabled_skills`** (`core/skills/manager.py`, `_apply_filters`) : liste non vide = seuls ces noms (globs et `re:`) ; **liste vide = aucun filtre**.
  `skill_paths` ajoute des dossiers à chercher, un skill par sous-dossier. `AGENTS_HOME` (`~/.agents`) se calcule à l'import depuis `Path.home()`.
- **Le flux `--output streaming`** a la forme des entrées publiques de l'app-server (`vibe/app_server/models.py`) : `message`, `reasoning`,
  `effect` (un appel d'outil : `detail.toolName`, `detail.kind`, `detail.input`, `state.status`, `state.outputText`, `toolCallId`), `notice`.
  Seul le premier événement (un `message` utilisateur) a été vu en marche. Les noms d'outils natifs lus dans les modèles d'effets : `bash`,
  `read_file`, `write_file`, `edit`, `grep`, `web_search`, `web_fetch`, `skill`, `todo`, `task`. Les fixtures de
  `tests/fixtures/vibe/derive-du-code/` en sont tirées à la main.

## Le cache du plan (`whoami_cache.json`, carte 122, lu dans le code de 3.1.4)

Version épinglée : **3.1.4**, celle que `core/domain/tests/test_account_vibe_contract.py` vérifie (le test est sauté sans Vibe installé).
Vibe garde la réponse de `GET /api/vibe/whoami` (clé API) dans `<VIBE_HOME>/whoami_cache.json` (`vibe/setup/auth/whoami.py`) :

```json
{"<sha256(clé)[:32]>": {"format": 3, "stored_at_timestamp": 1763900000, "payload": {"plan_type": "chat", "plan_name": "INDIVIDUAL", "...": "..."}}}
```

- **Index** : `sha256(clé en UTF-8).hexdigest()[:32]` (`api_key_principal`) ; un test de contrat le compare à Vibe.
- **`plan_type`** : `api`, `chat` ou `mistral_code` (`AccountPlanKind`). `chat` + `plan_name` `INDIVIDUAL` est Pro, `api` l'API payante ;
  Debussy ne retient que `plan_type`, `chat` s'affichant « abonnement » et `api` « API ».
- **Âge** : Vibe l'ignore au-delà de 6 h et refait l'appel ; Debussy **ne tient pas compte de l'âge** : le type de la clé ne change pas.
  `format` (3) n'est pas lu non plus ; un `payload` sans `plan_type` texte vaut « inconnu ».
- **Absent** : tant que Vibe n'a pas tourné (ou si l'entrée est d'une autre clé), le plan est vide et dit « inconnu tant que Vibe n'a pas
  tourné ». Aucun appel au réseau côté Debussy.
- **Non mesuré** : le contenu réel pour une clé du navigateur et pour une clé créée à la main (T0, qui demande le Directeur) ; ce format est
  lu dans le code, non observé.

## Le budget Mistral (`GET billing/budget`, carte 286, ticket 1)

Mesuré le 01/12/2026 avec la clé `chat` de l'instance (plan TEAM), en-tête `Authorization` seul, délai de 5 s ; fixtures dans
`core/domain/tests/fixtures/vibe/billing/chat/`. Les cas sans clé `api` ni 403 possibles sont **dérivés du code** (`derive-du-code/billing/`).

- **Unité de `usage_percentage`** : 0–100 (observé 7,51 pour un `initial_budget` de 510 EUR ; en 0–1 ce serait 751 %, sans blocage).
- **`reset_at`** : instant UTC `…Z`, le 1er du mois suivant (`2027-01-01T00:00:00Z`). Vibe le type `str | None`.
- **Clé `chat`** : `vibe_budget` rempli, `payg_enabled` vaut `false` (pas nul : le repli sur `billing/subscription`, `vibe_payg_enabled`,
  n'a pas été vu). La réponse porte en plus `api_budget` et des champs à plat, ignorés par Vibe.
- **Clé `api`** : non observée. Vibe ne lit jamais le budget d'une clé qui n'est pas `chat` ; `vibe_budget` nul ou `initial_budget ≤ 0` = pas de forfait.
- **403** : non observé. Vibe le lit au statut seul, le corps n'est jamais lu.

## À refaire avec une clé

Q2 (priorité, trousseau), Q3, Q5 (bonne clé, modèle le plus petit), Q6, Q7 (valeurs), Q8 (coût), Q9, Q10 (`allowlist`/`denylist`), Q11
(`instructions`, `AGENTS.md`/`CLAUDE.md` sans `--trust`), Q12, Q13, Q14, et les fixtures run neuf, reprise, SIGTERM, outils, sonde. Le
ticket T3 ne devrait pas démarrer sur ces points sans cette mesure.
