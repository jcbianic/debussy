# ADR 0095 — Les GET lisent à part : une connexion d'écriture sous verrou, une connexion de lecture par thread

**Statut** : proposé (2026-11-24), carte 155 de l'instance medicis, « le verrou unique du ledger : les lectures s'attendent ». La
pile T1a à T3 livre le modèle ; la mesure est dans le relevé de la carte.

## Le problème

Le ledger n'avait qu'une connexion SQLite, sous un seul verrou (`Ledger.lock`) que se partageaient la passe du moteur, tous les GET
et tous les POST. Les lectures d'une page passaient l'une après l'autre : sur D2 (le ledger ×5 de la carte 146), `/cards/counts`
attendait 2,7 s avant les cartes 147 à 151 et 0,03 s seul après, mais 1 à 3 s dès qu'une lecture lente tournait, et le shell, sept
routes, se faisait la queue à lui seul (0,11 s d'attente à vide).

## Les décisions

**D1. Deux sortes de connexions.** Une connexion d'écriture, unique, sous le vrai verrou : c'est celle d'aujourd'hui, avec les
mêmes `transaction()`, `mark()` et `version`. Et, pour les lectures, une connexion par thread, ouverte à la demande, `query_only`,
mêmes pragmas (`busy_timeout`, `foreign_keys`), les fonctions SQL de `Ledger.function()` rejouées (`card_fold`), jamais de
`journal_mode` (le fichier est en WAL) ni de migration. À l'ouverture, `PRAGMA user_version` est comparé au code : un schéma qui
n'est pas le sien est refusé, avec le message de la connexion d'écriture. Fermée avec son thread, et toutes avec le ledger.

**D2. Une portée, posée à un seul endroit.** `Ledger.reading()` dit « ce contexte lit à part » (un `ContextVar`, qui suit le pool de
threads de FastAPI). `ledger.db` reste un attribut, une façade stable : les stores qui l'ont capturé au câblage ne changent pas. Dans
la portée, `with ledger.lock` ne prend rien ; une `transaction()` ouverte dans la portée prend le vrai verrou et fait de `db` la
connexion d'écriture le temps de la transaction. Le middleware du gateway ouvre la portée pour **tout GET sauf `/changes`** (un flux,
qui lit `mark()` sur la connexion d'écriture), y compris les routes des extensions montées par `edges.mount`, qui passent par le même
middleware. Sur `:memory:`, base privée sans lecteur possible, la portée ne fait rien.

**D3. Les lectures se font par instruction, sans instantané par requête (arbitrage 1).** La sémantique reste celle d'aujourd'hui :
chaque instruction voit ce qui est validé à cet instant. On ne tient pas un instantané WAL pendant les parties lentes d'une requête
(git, réseau), qui empêcherait aussi le point de contrôle.

**D4. Le plafond est le GIL, pas le verrou (arbitrage 2).** SQLite relâche le GIL pendant le SQL, pas pendant la construction des
lignes et des vues : la lecture la plus lente de D2 (`/agents/<id>`) est à 63 % du Python. Même avec deux connexions et deux verrous,
une route courte reste à 2,0× à 2,7× de son temps seule sous cette lecture (banc `inproc`, carte 155, T1b). Le critère de 1,2× est donc
hors d'atteinte dans un seul processus ; il se réduit à la contention SQL : `lock-wait` ≈ 0 pendant la lecture lente, lu dans
`Server-Timing`, et le ratio écrit. Un processus de lecture séparé changerait le déploiement : une carte à part, si elle est voulue.

**D5. Un GET qui écrit est toléré, renvoyé à la connexion d'écriture (arbitrage 3).** Une écriture hors transaction dans un GET
échoue bruyamment (`attempt to write a readonly database`) : elle se corrige en l'entourant d'une `transaction()`, qui prend le vrai
verrou. Une `transaction()` ouverte par un GET reste permise, à une condition : si la décision d'écrire repose sur une lecture, celle-ci
entre dans la transaction (le vrai verrou, qui la protégeait, ne couvre plus les lectures). La garde `test_a_get_writes_nothing`
(aucune `transaction()` dans la portée, sans liste d'exceptions) n'est ajoutée que lorsque le recensement est vide.

## Le recensement des GET qui écrivent

Relevé en jouant la suite gateway avec un ledger en fichier (`DEBUSSY_TEST_LEDGER=file`), chaque `transaction()` ouverte dans la
portée et chaque refus de `query_only` notés (`DEBUSSY_TEST_CENSUS=<fichier>`, `core/conftest.py`) :

- **`GET /account` (Claude Code) : `Accounts.show` écrit** le compte vu (`AccountStore.saw`, un `INSERT … ON CONFLICT`) à chaque
  lecture. C'était un échec de `query_only`, corrigé : `saw` s'entoure de sa `transaction()`, et la décision d'écrire ne repose sur
  aucune lecture antérieure (l'écriture est inconditionnelle). **Il reste donc un GET qui écrit** : le recensement n'est pas vide,
  **la garde attend**, et une carte de suite est proposée : sortir cette écriture du GET (la passe d'Account qui sonde déjà Claude Code
  inscrirait le compte vu, `show` ne ferait que lire).
- Les autres routes ne font ni écriture refusée ni transaction. Le seul autre point trouvé, `Ids.adopt` sous `Templates.adopted`, est
  celui de `FixtureIds` : le registre de la suite inscrit un mot de fixture au premier `known` ; le `Ids.known` de production n'écrit
  rien, et le recensement l'écarte.
- `Ledger.version`, que `GET /instance/upkeep` lit (`Runtime.about`), prenait le vrai verrou : dans la portée, il lit désormais
  `user_version` sur la connexion de lecture (c'est le fichier qui le dit, quelle que soit la connexion). Sans cela le shell attendait
  la passe.

## Les alternatives écartées

- **Un verrou lecteurs/écrivain** : une seule connexion ne lit pas en parallèle.
- **Un pool de connexions pour tout** : la sémantique des quelque 310 sites d'écriture change, pour aucun gain.
- **`reading()` posé brique par brique** : le souci fuit dans les briques, et le prochain GET l'oublie.
- **Un cache des lectures** : il traite le symptôme route par route.
- **Raccourcir seulement les prises de la passe** : les GET resteraient en série. (C'est la suite T4, conditionnelle, de la carte 155 :
  elle libère les POST du Directeur, que cette décision ne touche pas.)
- **Un instantané par requête** (D3) et **un processus de lecture séparé** (D4).

## Ce que cela garantit, et ce que cela ne garantit pas

Un GET n'attend plus le verrou, ne peut ni écrire hors transaction ni migrer, et refuse un schéma qui n'est pas celui du code. Il ne
voit que ce qui est validé, jamais une écriture à demi faite ; mais deux lectures d'une même requête peuvent voir deux états (D3). Les
POST, la passe et `mark()` restent sous le vrai verrou, et l'attendent.
