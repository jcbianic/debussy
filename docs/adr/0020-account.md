# ADR 0020 — Le compte : Claude Code le tient, Debussy le montre et demande à Claude Code de s'y connecter

**Statut** : accepté (2026-11-09) : le Directeur en a demandé la fusion. Amendé : D10 (2026-11-10), D11 (2026-11-14), D12 (2026-11-22, carte 101 : le compte d'un harnais ; 2026-12-01, carte 286 : le quota Mistral), D13 (2026-12-12, carte 463 : les providers ajoutés ; la connexion trouvée sur la machine, [P4] et D11), D1 et D9 (ADR 0126 : la page se dessine sur ce que Claude Code a dit la dernière fois).

Les sessions tournent sous un compte Claude Code, et `v5` ne disait rien de lui : pour savoir qui est connecté, sur quelle offre, ou
pour se connecter, il fallait sortir de Debussy et lancer `claude` à la main. Cet ADR dit où le compte se range dans `v5` et ce que
Debussy en fait.

## Le contexte : ce que faisait la V4

La V4 (`main`) avait deux choses sous le mot « compte » :

- **le compte Claude Code de la machine**, en lecture seule (`guildery.domain.account`, `guildery.service.account`) : la sortie de
  `claude auth status --json`, dont quatre champs seulement étaient gardés (`loggedIn`, `email`, `orgName`, `subscriptionType`),
  gardée 60 s en cache et montrée par la console avec le quota (l'email masqué, `j***@gmail.com`, parce que la console de la V4
  s'ouvrait au réseau local sans login). Ni login, ni logout : il fallait un terminal ;
- **le login de la console elle-même** (`console_login`, `guildery_gateway/auth.py`) : un mot de passe, des appareils, des cookies
  signés, pour une console ouverte au réseau local.

La console de `v5` n'écoute que sur `127.0.0.1` (`debussy_cli/stack.py`), et l'identité y est déclarée, jamais prouvée (ADR 0018) :
le second n'a pas lieu d'être ici. Reste le premier, et ce qui lui manquait : se connecter et se déconnecter.

Claude Code se connecte en deux temps (`claude auth login`) : il écrit une adresse où la personne se connecte, puis attend sur son
entrée le code que cette page affiche. Quand le navigateur de la machine finit la connexion de lui-même, Claude Code se termine sans
code. `claude auth logout` déconnecte la machine ; `claude auth status --json` dit qui est connecté.

## La décision

**D1. Le compte est celui de Claude Code ; Debussy n'en garde rien.** Il est un par instance (D11) : celui du `claude` que les sessions font
tourner (`DEBUSSY_CLAUDE`), dans le dossier de l'instance. Ni table, ni jeton, ni cache : chaque lecture demande à Claude Code (`claude auth status --json`), et n'en
garde que ce qu'une personne lit : connecté ou non, comment (`authMethod`, `apiProvider`), qui (`email`, `orgName`), sur quelle
offre (`subscriptionType`), jusqu'à quand (`loginExpiresAt`). L'identifiant d'organisation, les dossiers de Claude Code et ses jetons
ne passent jamais.

**D2. Un module, pas une brique.** Sans table, le compte n'est pas une brique (ADR 0014) : il est un module du domaine comme
l'instance (ADR 0015), `debussy.account`, dont seul le paquet s'importe du dehors (`Accounts`, `wire`), câblé par `build.py`
(`Debussy.account`), servi par ses trois bords : `debussy account show|login|logout`, `/account` à la passerelle, la page Compte
de la console. Il se tient au-dessus de Session, qu'il lit pour savoir si une session tourne.

**D3. Se connecter se fait en deux temps, sur les deux bords.** `Accounts.login` lance `claude auth login` et rend l'adresse ;
`Accounts.code` lui passe le code et rend le compte une fois Claude Code connecté. La connexion en cours vit dans le processus qui l'a
lancée : la passerelle pour la console, la commande pour un terminal. Un code vide suffit quand la connexion s'est finie d'elle-même ;
un code refusé la termine, une nouvelle connexion remplace celle en cours. Sans terminal, `debussy account login` est invalide (2) :
se connecter demande une personne. *Amendé* (2026-11-09) : Debussy ne connecte Claude Code qu'à un abonnement Claude (`claude auth
login`, sans `--console`) ; le Directeur n'utilise pas la Console Anthropic, et le choix entre les deux n'était qu'une complication.
Pour changer de compte, on se déconnecte puis on se connecte.

**D4. Se connecter et se déconnecter sont des actes du Directeur.** Refusés à une session (`DIRECTOR_ONLY`) : un garde contre une
erreur, pas une frontière (ADR 0018). Et pas de déconnexion tant qu'une session tourne (`RUNNING`) : son prochain tour échouerait.

**D5. Le compte se lit quand on le regarde.** Le lire lance un processus : la console le lit à l'ouverture de sa page et après un
acte, jamais à chaque tic ; son entrée de navigation ne lit rien. Comme la console n'écoute que sur la machine, l'email se montre en
clair.

**D6. Le quota se lit dans les runs, jamais avec un jeton** (amendement, 2026-11-09). La V4 lisait le jeton OAuth de Claude Code
(`~/.claude/.credentials.json`, ou le trousseau) et appelait un point d'accès non documenté. `claude -p "/usage"` ne donne que le coût
de la session qu'il lance. Mais Claude Code rapporte le quota dans le flux de chaque run (`--output-format stream-json`), un
`rate_limit_event` : pour chaque fenêtre (5 h, 7 j…), la part utilisée, sa réinitialisation, un statut (`allowed`,
`allowed_warning`, `rejected`). Session garde la dernière lecture de chaque run, un fait qu'il ne lit pas (`Sessions.rate_limits()`) ;
le compte montre la plus récente, avec son âge, et une fenêtre dont la réinitialisation est passée depuis est marquée telle.

**D7. À froid, une sonde, quand on regarde.** Sans session récente, la lecture vieillit, et l'usage du Directeur hors de Debussy
(un terminal, claude.ai) entame le même quota. Une lecture de plus de 30 min est périmée ; quand une personne la regarde (la console,
`debussy account quota`), la **sonde** la relit : le plus petit `claude -p` qui fasse parler Claude Code (haiku, sans outil, sans
réglage, sans serveur MCP, dans un dossier vide, rien de gardé ; quelques secondes, de l'ordre du millième de dollar), au plus une
fois par 30 min, ou tout de suite sur demande. Sa lecture et son dernier essai sont dans le ledger (D10), que le CLI et la
passerelle lisent tous deux. Lire le quota ne lance rien : la console peut le montrer en permanence.

**D8. Le quota a une mémoire, et le compte devient une brique** (amendement, 2026-11-09). Le quota montré maintenant ne dit pas
comment il se consomme : il faut garder ses lectures. La passe du moteur (`Debussy.sweep`, toutes les 2 s dans la passerelle) garde
la lecture la plus récente, d'un run ou de la sonde, quand elle est plus récente que la dernière gardée : une par tranche de 5
minutes (la plus récente de la tranche remplace celle d'avant), 31 jours, une ligne par fenêtre (`quota_samples` : l'instant, la
fenêtre, la part utilisée, sa réinitialisation). L'historique d'une période (24 h, 7 j, 30 j) en prend la plus récente de chaque
intervalle (5 min, 30 min, 1 h), et marque le point où la fenêtre est repartie depuis le précédent (la réinitialisation de celui-ci
est passée) : une courbe ne les relie pas. Avec une table, le compte est une brique (ADR 0014), au-dessus de Session : D1 tient pour
le compte lui-même (ni jeton, ni cache de qui est connecté), D2 est remplacé. Servi par `debussy account quota-history`,
`/account/quota/history` et l'onglet Quota de la page Observabilité, où mène la carte du quota de l'en-tête.

**D9. Le compte attendu de l'instance : un avertissement, pas une porte** (amendement, 2026-11-09). Debussy tourne sous un seul
compte, celui de Claude Code ; mais une instance peut dire sous lequel ses sessions doivent tourner : son email, choisi par le
Directeur (la page Compte, `debussy account expect --email E | --none`, `PUT /account/expected`), gardé dans le ledger de l'instance
(la table `account`, une ligne), local à la machine et jamais dans `debussy.toml`, qui se partage. La même ligne garde le dernier
compte vu, l'email que Claude Code donnait et quand, noté à chaque lecture du compte. D1 s'en trouve amendé, sans cache pour autant :
la page Compte demande toujours à Claude Code qui est connecté, le dernier compte vu ne sert qu'à comparer entre deux lectures, et à dessiner
la page en attendant sa réponse (ADR 0126). Quand
ils diffèrent (l'email lu sans sa casse ; déconnecté n'est pas un autre compte), la page Compte et la carte du quota dans l'en-tête
l'avertissent : les sessions consomment le quota d'un autre compte. Rien n'est refusé, les sessions tournent. Pour que l'en-tête le
voie sans lire le compte à chaque tic (D5), la passe du moteur redemande (D10) à Claude Code qui est connecté au plus une fois par 30 min,
et seulement quand un compte est attendu : un changement de compte fait dans un terminal se voit au plus 30 min plus tard.

**D10. Lire le quota ne touche que le ledger** (amendement, 2026-11-10). La lecture de la sonde et son dernier essai étaient dans
`<runtime>/quota.json`, lu puis réécrit en place par deux processus, la passerelle et le CLI, que seul un verrou propre à chacun
protégeait : un lecteur pouvait trouver le fichier à moitié écrit. Ils passent dans le ledger (`quota_probe`, une ligne, écrite dans
une transaction ; une sonde qui ne dit rien garde la lecture d'avant). Et c'est la passe du moteur, non plus la lecture du quota, qui
redemande à Claude Code qui est connecté quand c'est dû (D9) ; une personne qui regarde (`probe`) le redemande aussi. Lire le quota,
que la console relit en boucle, ne lit plus de fichier et ne lance plus de processus. Un `quota.json` d'avant n'est plus lu : la
sonde suivante remplit le ledger.

**D11. Un compte Claude par instance** (amendement, 2026-11-14). Le compte n'est plus celui de la machine (`~/.claude`) : chaque
instance a son dossier Claude Code, et deux instances d'une même machine tournent sous deux comptes (celle de Mauricio sous le compte
de Libon, Conservatorium sous le compte personnel). D1 en est amendé : « un par machine » devient « un par instance ».

- **Le dossier** est `.claude-instance/`, caché, à la racine de l'instance (`.claude/` est pris : c'est le dossier de projet de
  Claude Code, que lisent les agents de l'instance), fait au besoin. `DEBUSSY_CLAUDE_DIR` le place ailleurs (un chemin relatif se lit
  depuis la racine de l'instance) ; sans instance, `<runtime>/.claude-instance`. Il n'y a **plus de repli sur `~/.claude`**
  (`Settings.claude_dir`).
- **Il est passé à Claude Code** comme `CLAUDE_CONFIG_DIR` : aux sessions (`session/runner.py`), aux commandes `auth` et à la sonde
  (`account/claude.py`). Les transcripts se cherchent dans `<dossier>/projects`. Sur macOS, les identifiants de Claude Code sont au
  trousseau, par dossier de config : deux dossiers, deux connexions.
- **Il ne contient que la connexion et les transcripts.** Aucun `CLAUDE.md`, aucune commande, aucun skill : Debussy n'y copie ni n'y
  lie rien de `~/.claude`, les sessions ne voient plus le `CLAUDE.md` global de l'utilisateur ni ses skills ; ce que l'instance veut
  leur donner, elle l'injecte.
- **Les réglages propres à la machine vont dans `.env.local`**, à la racine de l'instance, jamais versionné : `DEBUSSY_GATEWAY_PORT`,
  `DEBUSSY_CONSOLE_PORT`, `DEBUSSY_CLAUDE_DIR` (`KEY=value`, `#` ignoré ; les autres clés ne sont pas lues). La priorité : l'environnement du
  shell, puis `.env.local`, puis `debussy.toml` (les ports), puis le défaut. Il est lu avec `Settings` (`kernel.instance.read_local`) et
  versé dans `Settings.env` : chaque commande, `debussy start` et les sessions qu'il fait tourner l'ont.
- **Git** : `debussy instance init` écrit (ou complète) le `.gitignore` de l'instance : `.env.local` et `/.claude-instance/`, le dossier
  tenant des identifiants. `debussy instance show` dit le dossier retenu.
- **La reconnexion** : une instance déjà en marche perd sa connexion à la première mise à jour (le dossier neuf est vide) ; il faut se
  reconnecter **une fois par instance**, par la page Compte ou `CLAUDE_CONFIG_DIR=<dossier> claude auth login`. Rien n'est migré.

**D12. Le compte d'un harnais** (amendement, 2026-11-22, carte 101 ; ADR 0090 D9). Les sessions tournent sur plus d'un CLI d'agent : le
compte est celui du CLI d'un harnais, et la brique le dit une fois, par un second port, `Provider` (`account/provider.py`), dont chaque
harnais a un adaptateur. D1 en est amendé : « le compte Claude Code » devient « le compte du CLI de chaque harnais ».

- **Le port** : `status()` (connecté, méthode, identité et plan quand le CLI les dit, indice de la clé, échéance, source), `login()` (une
  adresse facultative, et ce qu'on attend : un `code` ou une `key`, puis `answer`, `ended`, `cancel`), `logout()`, `probe(dossier)` (la plus
  petite exécution du CLI qui prouve que le compte marche). `account/claude.py` est l'adaptateur Claude : rien ne change pour lui, et le
  quota lit les lignes de sa sonde.
- **Mistral Vibe, par clé API seule** (`account/vibe.py`). Vibe n'a aucune commande non interactive d'état, de connexion ni de déconnexion
  (`docs/research/vibe-harnais.md`, Q4) : l'état est la **clé présente** dans `<vibe_dir>/.env` (`MISTRAL_API_KEY`, le dossier de
  l'instance, D8 de l'ADR 0090), montrée par ses **quatre derniers caractères** ; l'identité et l'échéance ne sont pas dites, et
  la page ne les invente pas. *Amendé (2026-11-23, carte 122)* : le **plan** est celui que Vibe a gardé de son `/whoami` dans
  `<vibe_dir>/whoami_cache.json` (entrée sous le sha256 de la clé, 32 caractères) : `chat` est l'abonnement, `api` l'API, vide tant que Vibe
  n'a pas tourné ; un fichier lu, aucun appel au réseau, l'âge de l'entrée ignoré. La connexion par le navigateur de Vibe n'est plus hors
  périmètre : `vibe --setup` (voir *Se connecter*).
- **Se connecter par `vibe --setup`** (amendement, 2026-11-23, carte 122) : `Accounts.setup`, un verbe à part que seul le CLI appelle
  (`debussy account login --harness vibe`, le gateway n'a pas de terminal ; le port `Provider` ne change pas, le protocole `Setup` est
  à part). Vibe prend le terminal de l'appelant sous `VIBE_HOME=<vibe_dir>` et `VIBE_TEST_DISABLE_KEYRING=1`, sans `MISTRAL_API_KEY` ni autre
  `VIBE_*` du shell ; le `.env` est ensuite remis en 0600, et sans clé dedans c'est `NO_KEY` (2). La console montre cette commande au-dessus
  de la clé collée, sans bouton. La déconnexion dit que la clé n'est pas révoquée chez Mistral.
- **Se connecter par une clé collée** montre l'adresse constante `https://console.mistral.ai/api-keys` et attend la clé ; elle est écrite de façon atomique,
  en mode 0600, sans toucher aux autres lignes du `.env`, puis essayée par la sonde. Une clé que Vibe refuse est retirée (`KEY_REFUSED`).
  **Se déconnecter** retire la ligne de la clé, et elle seule. Les deux restent des actes du Directeur (`DIRECTOR_ONLY`), et la
  déconnexion est refusée (`RUNNING`) tant qu'une session **de ce harnais** tourne : une session Claude ne retient pas la clé Mistral, ni
  l'inverse.
- **La clé ne se montre jamais** : ni dans une vue, ni dans une trace, un journal, une erreur, le ledger. Elle ne traverse l'interface
  qu'une fois, dans le corps de la route du code (`POST /account/login/code`, `code`) ou saisie sans écho au terminal ; ce que Vibe dit en
  est lavé avant d'être gardé ou montré ; l'environnement du `vibe` lancé n'a pas la clé du shell.
- **Vérifier** (`Accounts.check`, `POST /account/check`, `debussy account check`) essaie le compte avec la sonde du CLI et ne garde rien :
  il rend le compte, si ça a marché, pourquoi sinon, et quand. Elle dépense un peu (de quota pour Claude, de jetons pour Mistral).
- **Le quota d'un harnais passe par `Meter`** (*amendé 2026-12-01, carte 286 ; accord du Directeur*) : un protocole à part, comme `Setup`
  (`measure()` rend les fenêtres du quota, ou lève `DomainError` quand il n'a pas pu être lu). Claude le lit comme avant (sa sonde) ;
  Mistral Vibe lit le **forfait du mois** chez Mistral : `GET <api>/billing/budget`, et `GET <api>/billing/subscription` quand `payg_enabled`
  n'est pas dit. L'adresse est `https://api.mistral.ai/v1`, ou `DEBUSSY_MISTRAL_API` (les tests et l'e2e, un faux Mistral). Cet appel
  **ne se fait jamais pour une clé dont le plan en cache est `api`** (pas de forfait : « facturée à l'usage », sans réseau) ; la clé ne
  passe que dans l'en-tête `Authorization`, le délai est de 5 s, il ne lance aucun processus et **ne dépense rien**. Un 403 se lit au
  statut seul (le corps n'est pas lu : « usage non lisible ») ; une erreur ne dit que le statut, lavée de la clé, jamais le corps. La
  fenêtre est `month` (`usage_percentage` est de 0 à 100, observé), sans allure.
- **Ce qui reste à Claude seul** : le compte attendu (D8), l'allure, la barrière (jusqu'au ticket « barrière par harnais ») et l'historique
  (jusqu'à la relecture périodique, cartes suivantes). Le compte attendu de Mistral reste hors périmètre.
- **Les bords** : `show`, `login`, `code`, `logout`, `check`, `quota` et `probe` prennent le harnais (`claude` par défaut ; CLI `--harness`, passerelle
  `?harness=`) ; la page Compte a une section « Mistral Vibe » à côté de celle de Claude Code. Le compte Claude garde sa forme ; celui
  d'un harnais à clé est une `KeyAccount` (indice, source), sans rien de ce que son CLI ne dit pas.

**D13. Les providers ajoutés** (amendement, 2026-12-12, carte 463). L'instance garde dans le ledger les providers que le Directeur y a
ajoutés (`account_providers`, SCHEMA_V6) ; une instance neuve n'en a aucun.
- **Un provider non ajouté n'a pas de quota** : `quota` rend un `Quota` vide, `probe` ne mesure rien, `sample` ne sonde ni ne demande `auth status`.
  `holds` et `within` suivent, puisqu'ils lisent `quota`. La règle vit à un seul endroit du service (`_added`) ; la sonde n'est pas limitée
  à « ajouté et connecté » : `forget()` (D12) efface déjà l'échec d'un provider ajouté mais déconnecté à sa reconnexion.
- **Ajouter, retirer** : `providers()`, `add`, `remove`, réservés au Directeur (`DIRECTOR_ONLY`). `remove` refuse `RUNNING` tant qu'une session
  du harnais tourne ; sinon il déconnecte, oublie la sonde et retire la ligne. Une connexion réussie (`code`, `setup`, un login fini seul que `show`
  constate), y compris par la CLI, ajoute son provider.
- **L'amorce des instances existantes** : la migration pose une marque (`account_seed`) sur un ledger qui a déjà servi (une ligne dans `account`,
  `quota_probe` ou `quota_samples`). Tant qu'elle est là, tous les providers comptent comme ajoutés (le comportement d'avant). La première
  passe (`sample`) demande `status()` à chacun, ajoute ceux qui sont connectés, puis efface la marque ; si un `status()` échoue, la marque reste
  et la passe suivante recommence. Un `add` ou un `remove` lance d'abord l'amorce.
- **Les bords** : `GET /account/providers`, `PUT` et `DELETE /account/providers/{harness}` ; l'en-tête de la console ne dessine la carte de quota
  que des providers ajoutés.

**Ce que la machine a déjà (carte 463, T4, 2026-12-12).** D11 tient : l'instance a son compte, et **Claude ne copie jamais d'identifiants** de la
machine. Ce qui s'ajoute n'en copie aucun :
- `found(harness)` dit ce que la machine a hors de l'instance : Claude Code connecté dans son dossier à lui (`auth status` sans
  `CLAUDE_CONFIG_DIR`), ou une clé Mistral dans `~/.vibe/.env` ou `MISTRAL_API_KEY`, par ses quatre derniers caractères, sa source et le type
  que Vibe a en cache. Lu **à la demande** (à l'ouverture du choix ou d'une section non connectée), **rien n'est gardé**, jamais dans la passe ni dans
  une session ; le trousseau n'est jamais lu.
- `adopt(harness)` est le seul acte, au clic. Claude : `auth login`, que le navigateur déjà connecté à claude.ai conclut ; rien n'est copié.
  Mistral : la clé de la machine est copiée dans le `.env` de l'instance (0600) puis essayée comme une clé collée ; refusée, elle n'est pas gardée,
  et le fichier de la machine n'est jamais écrit. Rien de trouvé : INVALID `NOTHING_FOUND`.

## Ce qui reste hors de cet ADR

_Levés par l'ADR 0085 : agir sur le quota et le rythme (la porte `PACE`, le mode de consommation)._

- **Agir sur le quota** (retenir les sessions quand une fenêtre approche de sa limite, comme les portes de la V4) : le quota est
  montré, aucune règle ne s'en sert encore.
- **Le rythme** (la part utilisée contre la part écoulée de la fenêtre, et où elle arriverait à sa réinitialisation, que la V4
  montrait) : l'historique le laisse voir, aucune règle ne le calcule encore.
- **Refuser une session sous un autre compte que celui attendu** : D9 avertit, ne refuse pas ; la V4 l'annonçait sans le vérifier.
