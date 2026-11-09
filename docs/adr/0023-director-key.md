# ADR 0023 — La passerelle demande la clé du Directeur : un obstacle pour une session, pas une preuve

**Statut** : proposé (2026-11-09, le Directeur : « que les agents ne puissent pas contacter le gateway en se faisant passer pour le
directeur, ou en tout cas leur compliquer un peu la vie »). Amende l'ADR 0018 dans ses conséquences (la passerelle n'est plus sans
authentification) ; ses décisions D1 à D3 tiennent.

## Le contexte

- La passerelle écoute sur `127.0.0.1` et prend pour le Directeur quiconque l'atteint (ADR 0018). Une session qui fait
  `curl http://127.0.0.1:3151/…`, ou le même `curl` sur le relais de la console (`http://127.0.0.1:3150/api/…`), agit en Directeur
  sans rien avoir à déclarer.
- Le Directeur veut qu'une session ne le puisse plus, ou au moins qu'il lui en coûte : qu'un agent qui le fait le fasse exprès.
- L'ADR 0018 a pesé « un jeton pour la passerelle » : c'est un fichier de l'utilisateur, qu'une session lit ; il ne prouve rien. Il
  reste un obstacle : aller chercher un secret pour parler en Directeur n'est plus une erreur, c'est un acte délibéré, qu'un agent
  honnête ne commet pas et qui se voit.
- Le chemin est navigateur → console → passerelle. La console relaie `/api/**` à la passerelle et rend ses pages côté serveur
  (SSR) : ses premières lectures partent de son propre processus, pas du navigateur.

## Les décisions

**D1. Une clé du Directeur, dans le runtime de l'instance.** `<runtime>/director.key` : un secret aléatoire, lisible par son seul
utilisateur, fait au premier besoin (`debussy start`, avant de lancer la passerelle ; la passerelle elle-même si elle démarre seule),
puis relu d'un démarrage à l'autre (`Settings.director_key`). Supprimée, une nouvelle clé est faite au démarrage suivant, et chaque
navigateur la présente à nouveau. Elle n'entre dans l'environnement d'aucun processus : une session hérite de celui de la passerelle
qui la lance.

**D2. La passerelle ne répond qu'à qui la présente, pour une journée.** Une porte devant chaque route : sans session, 401
(`UNAUTHENTICATED`), sauf `/health` (la passerelle est-elle là : `debussy start` et `stop` le demandent) et `/director` (où l'on
demande si on en a une, et où l'on donne la clé). La clé donnée (`POST /director {key}`), la passerelle pose une **session** : un
cookie qui porte sa fin, dans 24 heures, signée de la clé (HMAC), si bien que c'est la passerelle, pas le navigateur, qui décide
qu'elle est finie, et que personne ne la prolonge sans la clé ; la clé elle-même ne quitte pas le runtime. Le cookie est HttpOnly,
SameSite=Lax, nommé d'après la clé (`debussy-<empreinte>`) pour que deux instances d'une même machine gardent chacune le sien (un
navigateur ne distingue pas les ports). La règle est dans la passerelle (`debussy_gateway/director.py`) ; la console ne connaît pas
la clé.

**D3. La console relaie le cookie et mène à sa porte.** Le navigateur envoie le cookie à la console, qui le relaie avec chaque
requête `/api/**` ; pendant le rendu côté serveur, ses lectures le portent aussi (`useGateway`, par qui lit chaque `use*Api`). Avant chaque
page, elle demande à la passerelle si ce navigateur présente la clé (`GET /director`) ; sinon, elle mène à `/login`, hors du cadre
(son en-tête et sa barre latérale lisent la passerelle), où la clé se colle, ou arrive par le lien que `debussy start` affiche :
`http://127.0.0.1:3150/login#<clé>`, dans le fragment, qu'aucun serveur ne reçoit. La clé donnée, la page qui était demandée.
Quand la journée est finie, la lecture suivante est refusée (401) et la console revient à sa porte, la page montrée gardée
(`useGateway`).

**D4. Un obstacle, jamais une frontière : l'ADR 0018 (D3) tient.** La clé rend plus difficile, pour une session, de parler à la
passerelle en Directeur ; elle ne l'empêche pas : une session tourne sous l'utilisateur du Directeur et lit `<runtime>/director.key`,
et ni le CLI qu'elle appelle (`env -u DEBUSSY_SESSION_ID debussy …`) ni le registre (`sqlite3`) ne passent par la passerelle. Le
code, les docs et la console disent « la clé du Directeur », jamais qu'elle protège ou sécurise quoi que ce soit.

## Les options pesées

- **Une clé par démarrage, en mémoire seulement** (le jeton de Jupyter) : rien sur le disque, mais une clé à redonner à chaque
  redémarrage (une mise à jour en est un), à passer à la passerelle sans fichier ni environnement. Plus de travail pour un obstacle à
  peine plus haut : une session lit la mémoire ou l'environnement des processus de son utilisateur.
- **Un mot de passe choisi par le Directeur**, son empreinte gardée : un formulaire de plus, et une empreinte qu'une session remplace
  par celle de son choix. Rien de plus qu'une clé.
- **La console tient la clé, la passerelle ne connaît que la console** : la console porterait une règle (qui est le Directeur), et la
  clé serait dans l'environnement de son processus. La règle reste à la passerelle (D2).
- **Plus de rendu côté serveur**, pour que seul le navigateur lise la passerelle : toute la console changée pour une porte ;
  `useRequestFetch` suffit.

## Ce qui ferait revenir sur cette décision

Ce qui ferait revenir sur l'ADR 0018 : une passerelle qui écoute ailleurs que sur `127.0.0.1`, une deuxième personne, un droit qui
doit tenir face à une session détournée. La clé n'y suffit plus : il faut alors un autre utilisateur du système pour les sessions,
et un CLI qui, dans une session, passe par la passerelle.

## Conséquences

- `kernel/settings.py` : `Settings.director_key()`. `debussy_gateway/director.py` : la porte (`opens`) et `/director`, posée par
  `app.py` ; `create_app(key=None)` n'en pose aucune, pour les tests qui parlent à la passerelle directement. `debussy start` fait la
  clé avant la passerelle et affiche le lien de la console.
- La console : `app/pages/login.vue` (et son présentateur `AppDirectorKey`), `app/middleware/director.global.ts`, et chaque `use*Api`
  lit par `useGateway` (`app/composables/`), qu'ESLint compte parmi les effets (un composant ne l'appelle pas).
- Qui parle à la passerelle sans la console (les e2e) se présente d'abord : `POST /director {key}`, puis le cookie reçu.
- Pas de déconnexion : une session finit au bout d'une journée ; pour changer la clé, le Directeur la supprime et redémarre (les
  sessions qu'elle a signées ne valent plus rien).
- Le CLI ne change pas : dans une session, `env -u DEBUSSY_SESSION_ID debussy …` reste le Directeur (ADR 0018).
