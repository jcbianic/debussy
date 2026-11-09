# ADR 0020 — Le compte : Claude Code le tient, Debussy le montre et demande à Claude Code de s'y connecter

**Statut** : accepté (2026-11-09) : le Directeur en a demandé la fusion.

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

**D1. Le compte est celui de Claude Code ; Debussy n'en garde rien.** Il est un par machine : celui du `claude` que les sessions font
tourner (`DEBUSSY_CLAUDE`). Ni table, ni jeton, ni cache : chaque lecture demande à Claude Code (`claude auth status --json`), et n'en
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
se connecter demande une personne.

**D4. Se connecter et se déconnecter sont des actes du Directeur.** Refusés à une session (`DIRECTOR_ONLY`) : un garde contre une
erreur, pas une frontière (ADR 0018). Et pas de déconnexion tant qu'une session tourne (`RUNNING`) : son prochain tour échouerait.

**D5. Le compte se lit quand on le regarde.** Le lire lance un processus : la console le lit à l'ouverture de sa page et après un
acte, jamais à chaque tic ; son entrée de navigation ne lit rien. Comme la console n'écoute que sur la machine, l'email se montre en
clair.

## Ce qui reste hors de cet ADR

- **Le quota et la consommation** du compte (les fenêtres de 5 h et de 7 j que la V4 sondait) : un prochain pas, sur ce module.
- **Un compte par instance** (un `CLAUDE_CONFIG_DIR` dans l'état de l'instance, pour que deux instances d'une même machine tournent
  sous deux comptes) : il changerait D1, et demanderait que le runner des sessions le reçoive aussi.
- **Un « compte attendu »** (refuser de lancer une session sous un autre compte) : la V4 l'annonçait sans le vérifier.
