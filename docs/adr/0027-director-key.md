# ADR 0027 — La passerelle ne répond qu'au Directeur, sa clé ou son login : un obstacle pour une session, pas une preuve

**Statut** : accepté (2026-11-28, verdict de cadrage de la carte 223) ; proposé le 2026-11-09 (le Directeur : « que les agents ne puissent pas contacter le gateway en se faisant passer pour le
directeur, ou en tout cas leur compliquer un peu la vie » ; « le cookie peut-être avoir une durée de vie de 24h ? après je suis ok
pour avoir un système de login mdp » ; « si on garde l'identifiant ça permet à terme de nommer le directeur »). Amende l'ADR 0018
dans ses conséquences (la passerelle n'est plus sans authentification) ; ses décisions D1 à D3 tiennent.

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

**D1. Les secrets du Directeur, dans le runtime de l'instance** (`kernel/director.py`, `Settings.director`), lisibles par son seul
utilisateur, et dans l'environnement d'aucun processus (une session hérite de celui de la passerelle qui la lance) :
- **la clé**, `<runtime>/director.key`, un secret aléatoire fait au premier besoin (`debussy start`, avant de lancer la passerelle ;
  la passerelle elle-même si elle démarre seule), puis relu d'un démarrage à l'autre. Elle signe les sessions (D2). Supprimée, une
  nouvelle est faite au démarrage suivant, et les sessions qu'elle a signées ne valent plus rien ;
- **le login**, `<runtime>/director.login` : le nom du Directeur et un mot de passe gardé haché (scrypt), qu'il pose dans un
  terminal (D4).

**D2. La passerelle ne répond qu'au Directeur, pour une journée.** Une porte devant chaque route : sans session, 401
(`UNAUTHENTICATED`), sauf `/health` (la passerelle est-elle là : `debussy start` et `stop` le demandent) et `/director` (où l'on
demande si on en a une et ce qui ouvre la porte, et où on l'ouvre). La porte ouverte (`POST /director`), la passerelle pose une
**session** : un cookie qui porte sa fin, dans 24 heures, signée de la clé (HMAC), si bien que c'est la passerelle, pas le
navigateur, qui décide qu'elle est finie, et que personne ne la prolonge sans la clé ; la clé elle-même ne quitte pas le runtime. Le
cookie est HttpOnly, SameSite=Lax, nommé d'après la clé (`debussy-<empreinte>`) pour que deux instances d'une même machine gardent
chacune le sien (un navigateur ne distingue pas les ports). Un mauvais essai n'est répondu qu'après une seconde. La règle est dans
la passerelle (`debussy_gateway/director.py`) ; la console ne connaît aucun secret.

**D3. La console relaie le cookie et mène à sa porte.** Le navigateur envoie le cookie à la console, qui le relaie avec chaque
requête `/api/**` ; pendant le rendu côté serveur, ses lectures le portent aussi (`useGateway`, par qui lit chaque `use*Api`). Avant
chaque page, elle demande à la passerelle si ce navigateur a une session (`GET /director`) ; sinon, elle mène à `/login`, hors du
cadre (son en-tête et sa barre latérale lisent la passerelle), puis, la porte ouverte, à la page qui était demandée. Quand la
journée est finie, la lecture suivante est refusée (401) et la console revient à sa porte, la page montrée gardée (`useGateway`).

**D4. Le login du Directeur ouvre la porte, une fois posé ; la clé, avant.** Le Directeur le pose avec `debussy director password
--name <nom>` : le mot de passe, demandé deux fois sans écho, se tape dans un terminal et ne se passe pas (une session, qui n'en a
pas, est refusée : 3). Une fois posé, `/login` demande un identifiant et un mot de passe (que le navigateur peut retenir), la clé
n'ouvre plus la porte et ne sert plus qu'à signer les sessions, et `debussy start` n'affiche plus que l'adresse de la porte. Avant,
la porte s'ouvre avec la clé : `debussy start` affiche le lien qui la donne, `http://127.0.0.1:3150/login#<clé>`, dans le fragment,
qu'aucun serveur ne reçoit, ou on la colle sur `/login`. Le nom est celui du Directeur : Debussy pourra le montrer un jour. Changer le
mot de passe ne ferme pas les sessions ouvertes ; supprimer la clé, si.

**D5. Un obstacle, jamais une frontière : l'ADR 0018 (D3) tient.** La clé et le login rendent plus difficile, pour une session, de
parler à la passerelle en Directeur ; ils ne l'empêchent pas : une session tourne sous l'utilisateur du Directeur, lit
`<runtime>/director.key` et signe une session elle-même, ou remplace `<runtime>/director.login` par le sien ; et ni le CLI qu'elle
appelle (`env -u DEBUSSY_SESSION_ID debussy …`) ni le registre (`sqlite3`) ne passent par la passerelle. Le code, les docs et la
console disent « la clé », « le login » du Directeur, jamais qu'ils protègent ou sécurisent quoi que ce soit.

## Les options pesées

- **Une clé par démarrage, en mémoire seulement** (le jeton de Jupyter) : rien sur le disque, mais une clé à redonner à chaque
  redémarrage (une mise à jour en est un), à passer à la passerelle sans fichier ni environnement. Plus de travail pour un obstacle à
  peine plus haut : une session lit la mémoire ou l'environnement des processus de son utilisateur.
- **La clé seule, chaque jour** : avec une session d'une journée, retrouver chaque matin le lien de `debussy start` est pénible ; un
  mot de passe se tape, et le navigateur le retient. Il ne protège pas plus qu'une clé (D5) : c'est l'usage qui le choisit.
- **Le mot de passe posé depuis la console** : la passerelle offrirait de le changer à qui tient une session ; le terminal le tient
  hors de portée d'une session, qui n'en a pas.
- **La console tient le secret, la passerelle ne connaît que la console** : la console porterait une règle (qui est le Directeur),
  et le secret serait dans l'environnement de son processus. La règle reste à la passerelle (D2).
- **Plus de rendu côté serveur**, pour que seul le navigateur lise la passerelle : toute la console changée pour une porte ;
  `useRequestFetch` suffit.

## Ce qui ferait revenir sur cette décision

Ce qui ferait revenir sur l'ADR 0018 : une passerelle qui écoute ailleurs que sur `127.0.0.1`, une deuxième personne, un droit qui
doit tenir face à une session détournée. La clé et le login n'y suffisent plus : il faut alors un autre utilisateur du système pour
les sessions, et un CLI qui, dans une session, passe par la passerelle.

## Conséquences

- `kernel/director.py` : `Credentials` (`key`, `login`, `set_login`), `Settings.director`. `debussy_gateway/director.py` : la porte
  (`opens`) et `/director`, posée par `app.py` ; `create_app(credentials=None)` n'en pose aucune, pour les tests qui parlent à la
  passerelle directement. `debussy_cli/director.py` : `debussy director password`. `debussy start` fait la clé avant la passerelle
  et affiche la porte de la console.
- La console : `app/pages/login.vue` (et son présentateur `AppDoor`), `app/middleware/director.global.ts`, et chaque `use*Api` lit
  par `useGateway` (`app/composables/`), qu'ESLint compte parmi les effets (un composant ne l'appelle pas).
- Qui parle à la passerelle sans la console (les e2e) ouvre d'abord la porte (`POST /director`), puis présente le cookie reçu.
- Pas de déconnexion : une session finit au bout d'une journée.
- Le CLI ne change pas : dans une session, `env -u DEBUSSY_SESSION_ID debussy …` reste le Directeur (ADR 0018).
