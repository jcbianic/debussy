# ADR 0118 — Les hooks d'un agent : un catalogue de l'instance, des noms dans l'agent

**Statut** : proposé (2026-12-08), carte 428 de l'instance medicis. Architecte : Farrenc. Construit par T1 (la tranche verticale), puis T2
(`agent edit --add-hook/--remove-hook`) ; la page de l'agent y dit la raison du refus et « hooks non tenus » (une ligne des permissions du Rail, sans liste détaillée). Amende, chacun par une ligne :

- **0052 D7** : le hook `PreToolUse` mis de côté devient possible, agent par agent. La consigne et `debussy test` restent la voie de l'instance.
- **0090 D7** : `Traits.unheld` gagne le genre `hook`.
- **0042 D2** : la version compte les noms de hooks.

Il s'appuie sur **0066** (le nom contre la définition), **0098** (le catalogue à la racine), **0075** (l'environnement du hook) et **0018**
(déclaré, pas prouvé).

## Le problème

Une garde automatique (bloquer une commande, contrôler une écriture) ne se pose aujourd'hui qu'à l'échelle de toute l'instance, à la main
dans `.claude-instance/settings.json`. Le Directeur ne peut pas donner à un agent précis ses propres gardes, ni savoir depuis Debussy
lesquelles un agent a vraiment.

## Les décisions

**D1. Le catalogue `hooks.toml`.** À la racine de l'instance, sur le modèle de `mcp.toml`. Une table par hook, nommée selon la grammaire d'un
nom de serveur, trois clés et pas d'autre, toutes obligatoires : `event` (`PreToolUse` ou `PostToolUse` en v1), `matcher` (une ligne, `*`
pour tous les outils) et `command`, une clé de lieu sous `instance:` vers un script exécutable par son shebang, sans arguments ni shell.
Un fichier illisible ne définit rien et dit pourquoi (`hooks.toml.<nom> : …`). Le script est vérifié à la résolution : absent ou non
exécutable, il refuse le lancement, car Claude Code échouerait sans rien bloquer (code 126 ou 127, une erreur non bloquante) et la garde
sauterait sans bruit. Pas de `args`, d'`env` ni de `timeout` en v1 : le hook tourne dans l'environnement du run (0075).
Le cache par `stat` est celui de `mcp.toml`, extrait en `Catalogue` : c'est son deuxième usage.

**D2. L'agent nomme, il ne définit pas.** Une clé `hooks = ["no-full-tests"]` du fichier d'agent, avec la grammaire d'un nom de serveur.
`hooks` entre dans `VERSIONED`, en dernier ; une liste absente ou vide ne compte pas, donc un agent sans hooks ne change pas d'empreinte.
Une affectation garde les *noms* de sa naissance et les *définitions* se relisent à chaque lancement, comme `mcp` : une reprise garde ses
hooks, et un hook ajouté vaut pour la prochaine mission, pas pour celles en cours. Un modèle de `debussy-templates` peut nommer un hook,
jamais le définir.

**D3. Un seul `--settings`.** `Kit.hooks` porte les hooks résolus (`Hook(event, matcher, command)`, `command` une clé de lieu, jamais un
chemin). L'adaptateur Claude émet un seul `--settings` : les hooks de l'instance d'abord, tels que `settings.json` les écrit, puis ceux de
l'agent, regroupés par événement, le chemin absolu mis entre quotes. Il le fait à chaque run, reprise comprise. L'ordre sert la lecture, pas la
priorité : Claude Code lance les hooks en parallèle et le refus l'emporte.
**Mesuré sur Claude Code 2.1.339** (`docs/research/mesures-t0-428.md`) : deux sources dans un `--settings` s'exécutent toutes (M1) ; un refus
de l'instance ou de l'agent empêche l'outil, et un `allow` de l'agent ne lève pas le refus de l'instance (M2a, M2b, M2c) ; `--resume` avec le
`--settings` repassé applique les hooks, sans lui la reprise n'en a aucun (M3, M3').

**D4. Fermé, pas ouvert.** Un nom absent du catalogue, un catalogue illisible, un script absent ou non exécutable : le propriétaire refuse le
lancement (`LaunchTerms.refused`, à côté de `paused`). Session ne parle pas de hooks : un `refused` donne `Held("REFUSED", raison)`, le
message attend et la réponse du `tell` dit la raison. La passe ne lance rien tant que `refused` dure. Seuls les agents qui nomment un hook
sont touchés : un `hooks.toml` cassé n'arrête jamais toute l'instance. La règle est écrite une fois, dans `Hooks.resolve`, et la vue
(`AgentView.hooks_problem`, `agent show`) reprend la même raison. Elle vaut quel que soit le harnais.

**D5. Vibe : non tenu.** `vibe.TRAITS.unheld` gagne `hook`, `identity.unheld` rend un `Unheld("hook", nom)` par hook nommé et
`AgentView.hooks_unheld` le dit. L'adaptateur Vibe ignore `kit.hooks`, rien n'est traduit (0090).

**D6. Une garde contre l'erreur, pas une barrière.** Le hook tourne avec les droits du Directeur, hors des permissions de l'agent : c'est
pourquoi seul le Directeur écrit le catalogue, et le fichier d'agent ne porte que des noms. Un agent en `bypassPermissions` qui a Bash peut
réécrire `hooks/` (0018). Sur un atelier distant (0106), le script est cherché sous la racine `instance:` du runner, qui ne le vérifie pas.

## Ce qu'on a refusé

- du code ou des définitions dans le fichier d'agent ;
- un hook de board ;
- `args`, `env` et `timeout` en v1, et d'autres événements que `PreToolUse` et `PostToolUse` ;
- la liste des hooks sur la ligne du run : elle demanderait une migration, la version dit déjà les noms ;
- le refus écrit comme une retenue de Session : `_keep_hold` l'effacerait à chaque passe, et la passe la réécrirait aussitôt ;
- faire échouer un run plutôt que retenir le message : un run échoué par passe.

## Plus tard

- déplacer `.claude-instance/settings.json` dans `hooks.toml` (bit `+x` sur `ledger-guard.py`, événement lu sur stdin) ;
- une vue du catalogue en lecture seule dans la console ;
- la raison d'un refus visible sur la carte (aujourd'hui : la réponse du `tell`, `agent show` et la page de l'agent) ;
- la page et le lancement ne lisent pas les mêmes noms : le lancement résout ceux gardés à la naissance de la mission, la page ceux du fichier actuel. Si le Directeur retire le nom fautif du fichier, la page se tait alors que la mission en cours reste refusée ;
- les mots de chaque genre de `unheld` dans un seul catalogue : ils sont éparpillés en cinq endroits.
