# Le siège et ses ateliers : faire travailler une seconde machine

Cette page enchaîne, de bout en bout, ce qu'il faut faire pour qu'un second Directeur fasse tourner **ses** cartes sur **sa** machine, avec son compte Claude
et ses dépôts, pendant que l'instance reste chez vous : d'abord le siège (la porte des ateliers, le login du pair), puis l'atelier (`join`, les clones,
`serve`), puis la vérification, les limites et la sortie. La console, elle, se rend joignable comme le dit [le siège sur le réseau local](le-siege-sur-le-reseau.md).

## Le vocabulaire

Le produit dit **siège** pour l'instance qui tient le ledger, fait tourner le moteur et sert la console, et **atelier** pour un Debussy sur la machine d'un
Directeur, qui exécute les runs du siège sans tenir de ledger (glossaire, « Hub and runners »). On n'emploie ici ni *host*, ni *client*, ni *server*.
Les commandes, elles, parlent anglais : le siège y est le *Hub*, l'atelier y est le *runner* (`debussy runner …`). Cette phrase est la seule
correspondance ; la suite n'emploie que « siège » et « atelier ».

Il n'y a pas de « mode » à basculer. Une instance devient siège dès qu'elle ouvre sa porte des ateliers, et une machine devient atelier dès qu'un dossier
l'a jointe. C'est toujours l'atelier qui appelle le siège : aucun port ne s'ouvre chez lui.

## Prérequis

- **Au siège**, une version qui contient `debussy runner` : `v0.2.0`, la version publiée, ou une nightly depuis `v0.2.0-nightly.18` (`debussy instance show` affiche la
  version). Rien de plus ancien ne le contient. Ce trou-là est réglé.
- **Chez le pair**, la même version, épinglée à l'installation :

  ```
  curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | sh
  ```

  Sans `DEBUSSY_VERSION`, le script installe la dernière version publiée ; si le siège tourne sur une nightly, épinglez-la au même numéro que celui de
  `debussy instance show` (`DEBUSSY_VERSION=v0.2.0-nightly.19 sh`). Le dépôt est public : l'installation n'exige pas de `gh auth login`. Le pair a aussi `claude` (Claude Code) connecté sous **son** compte, et `gh auth`
  qui lit et pousse sur les dépôts des boards dont il recevra des cartes.
- **Entre les deux**, un chemin réseau jusqu'à la porte des ateliers (étape suivante), **et** l'accès du pair à la console, avant même de l'inviter. Sur deux
  machines, ce n'est pas un supplément : le lien d'invitation s'ouvre dans la console, c'est là que le pair choisit le mot de passe que `runner join` lui
  demandera, et c'est là qu'il crée ensuite ses cartes. Deux voies, toutes deux dans [le siège sur le réseau local](le-siege-sur-le-reseau.md) : une adresse
  privée en `[listen]` (ou `--listen`), ou un tunnel SSH ou un VPN depuis le poste du pair.

## Le siège : ouvrir la porte, inviter le pair

Tout se fait **au terminal du siège**, dans le dossier de l'instance.

### 1. Ouvrir la porte des ateliers

Dans `debussy.toml` de l'instance :

```toml
[runners]
listen = "192.168.1.20"   # une adresse privée du siège, jugée comme [listen] ; la boucle locale (127.0.0.1) passe aussi
port = 3152               # facultatif : 3152 par défaut
```

La porte parle TLS et refuse les mêmes adresses que `[listen]` (`0.0.0.0`, un nom, une adresse publique). Si une autre instance tourne déjà sur la machine,
donnez-lui d'autres `[ports]` (`gateway`, `console`) et un autre `port` de porte.

### 2. Démarrer, relever l'empreinte

`debussy start` imprime, au démarrage, la ligne :

```
runners: the door listens on 192.168.1.20:3152, fingerprint <sha256>
```

L'empreinte est celle du certificat de la porte, fait au premier démarrage puis relu (`<runtime>/runners/tls/cert.pem`). C'est elle que le pair épingle :
notez-la. On la relit aussi plus tard, sans redémarrer :

```
debussy runner list
```

imprime d'abord la ligne `hub` du siège (créée avec le ledger), puis une ligne par atelier, puis `door fingerprint <sha256>` (la même empreinte).

### 3. Inviter le pair

```
debussy director invite alice --name "Alice" [--listen 192.168.1.20]
```

**Avant d'inviter, la console doit être joignable par le pair.** Le lien est celui de la console : `http://<adresse de [listen]>:<port de la console>/welcome#…`,
avec le port de `[ports]`. Tant que `[listen]` est la boucle locale (le défaut), le lien porte `127.0.0.1` et ne s'ouvre pas depuis la machine du pair.
Posez donc `[listen]` (ou `--listen`, que `invite` accepte comme `start`) sur l'adresse privée du siège, ou transmettez le lien tel quel et faites arriver le
pair jusqu'à la console par un tunnel SSH, en gardant le même port des deux côtés (voir [le siège sur le réseau local](le-siege-sur-le-reseau.md)).
Un lien ouvert sur un port ou une adresse que le pair n'atteint pas bloque tout : sans mot de passe choisi, pas de `join`.

La commande ne tourne que dans un terminal (elle sort en 3 sinon : ne la lancez pas depuis une session d'agent). Elle imprime le lien où le pair choisit
son mot de passe (douze caractères au moins) ; ce lien sert une fois, pendant vingt-quatre heures, et vaut un mot de passe tant qu'il n'a pas servi.
Le détail (réinitialiser, révoquer) est dans [le siège sur le réseau local](le-siege-sur-le-reseau.md#inviter-réinitialiser-révoquer).

### 4. Ce qu'on transmet au pair

Par un canal tenu, trois choses :

| Quoi | D'où |
|---|---|
| l'adresse de la porte : `https://<adresse>:3152` | `[runners] listen` et `port` |
| l'empreinte de la porte | la ligne `runners:` de `debussy start`, ou `door fingerprint` de `debussy runner list` |
| le lien d'invitation | `debussy director invite` |

Le login (`alice`) s'y ajoute. Le pair ouvre le lien, choisit son mot de passe, puis passe à la suite de cette page : l'atelier.

## L'atelier : joindre, cloner, servir

Sur la machine du pair, avec l'adresse, l'empreinte et le login reçus. Les quatre pas se font dans **un même dossier**, celui de l'atelier ; choisissez-le et
n'en bougez plus (`.debussy-runner/` s'y crée, relatif au dossier courant). Ce n'est pas qu'une commodité : un `join` ne renouvelle l'atelier que depuis son dossier, avec l'identifiant
 et le jeton de son `runner.toml` ; de tout autre dossier, il en crée un nouveau et **retire l'ancien**, définitivement (voir « Rejoindre autrement »).

1. **Joindre.**

   ```
   debussy runner join https://<adresse>:3152 --fingerprint <empreinte> --login alice [--name <nom>]
   ```

   La commande demande le mot de passe choisi dans le navigateur (toujours demandé), puis imprime
   ``joined https://<adresse>:3152 as runner <id>; `debussy runner serve --folder .debussy-runner` takes its orders``. Elle écrit `.debussy-runner/runner.toml`
   (droits `0600`) : l'adresse, l'identifiant de l'atelier, son jeton et l'empreinte épinglée. Sans `--fingerprint`, dans un terminal, elle affiche l'empreinte
   que montre la porte et demande de la confirmer : comparez-la à celle du siège. Hors d'un terminal, `--fingerprint` est obligatoire. `--name` nomme l'atelier
   (par défaut, le nom de la machine) : c'est ce nom que la console affichera. Un second `join` dans le même dossier garde l'identifiant.

2. **Cloner, soi-même.** L'atelier ne clone jamais. Pour chaque dépôt des boards dont il recevra des cartes, le clone se fait à la main, à l'endroit que
   l'atelier attend : `.debussy-runner/runs/clones/<nom>`, où `<nom>` est ce qui suit le `/` de `owner/name`.

   ```
   git clone https://github.com/jcbianic/debussy .debussy-runner/runs/clones/debussy
   ```

   Sans ce clone, la carte ne démarre pas (voir « Pas encore »).

3. **Servir.**

   ```
   debussy runner serve
   ```

   L'atelier prend les ordres du siège en boucle, chaque seconde (le siège n'inscrit un battement que toutes les 25 s), et son travail va sous `.debussy-runner/runs`. Laissez ce terminal ouvert :
   `Ctrl-C` l'arrête (`stopped`). `--once` prend ce qui attend une fois, puis s'arrête. `--folder` de `join` et de `serve` (`list` n'en a pas) désigne un autre dossier que
   `.debussy-runner`.

## Vérifier que le passage a marché

1. **Au siège**, dans le dossier de l'instance :

   ```
   debussy runner list
   ```

   L'atelier y est une ligne `<nom> <login> beat <horodatage> protocol <n> ready`, avec un battement de moins de 90 s. Un atelier qu'on n'entend plus depuis
   90 s est absent : la raison d'absence remplace `ready`. La console le montre aussi, en lecture seule : Observabilité › Ateliers.
2. **Le pair entre dans la console sous son login** (voir [le siège sur le réseau local](le-siege-sur-le-reseau.md)) et crée une carte. Une carte est adressée
   au Directeur **qui la crée sous son login** : ses sessions tournent alors sur son atelier vivant. L'onglet des changements de la carte dit « à l'atelier
   <nom> » pour chaque dépôt, et « À l'atelier <nom> : rien de poussé » avant toute poussée. `debussy card show --id <n>` donne `director <login du pair>`.
3. **Ce qui reste au siège.** Une carte créée au terminal du siège (Directeur anonyme) ou par une routine reste partagée et tourne au siège, comme le travail
   partagé (stewards, routines). Si la carte du pair ne dit jamais « à l'atelier », c'est presque toujours qu'elle a été créée sous un autre login.

## Répéter sur une seule machine

Pour essayer sans deuxième machine : la porte en `127.0.0.1` (`[runners] listen = "127.0.0.1"`) et l'atelier dans un autre dossier de la même machine, avec
l'adresse `https://127.0.0.1:3152`. Si une instance tourne déjà sur la machine, d'autres `[ports]` (`gateway`, `console`) et un autre `[runners] port` pour
l'instance d'essai. Ne faites jamais cet essai sur l'instance qui tient vos vraies cartes : ouvrir sa porte et y laisser un login de test ne se défait pas
(un login n'est jamais réattribué). Créez une instance jetable (`debussy init --folder <dossier>`) et défaites-la ensuite.

## Limites et sortie

### L'atelier absent

Un atelier qu'on n'entend plus depuis 90 s est absent : `debussy runner list` remplace `ready` par `silencieux depuis <horodatage>`. Ses cartes **attendent**
son retour, sans repli sur le siège : relancez `debussy runner serve` dans son dossier, et la ligne redevient `ready` au battement suivant. Aucune commande
dédiée ne sort un atelier ni ne ramène ses cartes au siège : voir « Pas encore ».

### Le certificat refait

Le certificat de la porte est fait une fois (`<runtime>/runners/tls/`, valable dix ans) et jamais refait de lui-même. Chaque atelier en épingle l'empreinte à
son `join`. Si le dossier `runners/tls/` du runtime du siège disparaît (runtime recréé ou nettoyé), le prochain `debussy start` en fait un autre : la ligne
`runners:` donne une **nouvelle empreinte**, et chaque atelier échoue à `serve` jusqu'à refaire son `join` :

```
debussy runner join https://<adresse>:3152 --fingerprint <nouvelle empreinte> --login alice
```

dans le même dossier, avec le mot de passe du pair. Le `join` relit `runner.toml` et présente l'identifiant et le jeton qu'il y trouve : l'atelier doit garder
son identifiant. Gardez donc ce dossier et son `runner.toml` : ils sont l'atelier.

### Rejoindre autrement : l'ancien atelier est retiré

Un Directeur n'a qu'un atelier vivant. Un `join` qui ne présente pas l'identifiant et le jeton de cet atelier (autre dossier, `runner.toml` supprimé ou perdu,
jeton qui ne correspond plus) **retire l'atelier vivant et en crée un nouveau**, avec un nouvel identifiant. Le retrait est définitif : `debussy runner list`
montre l'ancien `retiré depuis <horodatage>`, il ne revient pas, et le siège refuse d'y faire naître quoi que ce soit. Les cartes dont les sessions tournaient
sur lui n'ont pas de commande pour être reprises (voir « Pas encore »). Ne supprimez donc pas `runner.toml` pour « repartir propre » et ne refaites pas le
`join` d'un autre dossier, sur la même machine comme sur une autre : sauf si vous voulez précisément ce remplacement.

### Ce que cette page n'a pas répété

Chaque commande ci-dessus a été confrontée à son `--help` et au code de la version `v0.2.0-nightly.19`. La **répétition de bout en bout n'a pas eu lieu** : elle
demande de jouer `debussy director invite` dans un terminal et de créer le premier login (dans le navigateur, par le lien que `debussy start` imprime ; avec `[runners] listen` sur une IP privée, `start` le demande au terminal), ce qu'un agent ne fait pas. Les lignes de sortie citées (`runners:`,
`door fingerprint`, `joined … as runner …`, `silencieux depuis …`) sont recopiées du code, pas d'une exécution ; la variante sur deux machines, le
refus d'un `join` sur une ancienne empreinte restent à éprouver.

## Pas encore

Ce qui ne marche pas encore à l'atelier, avant de joindre. Aucune carte ouverte ne porte ces trous, sauf mention contraire ; le premier à cadrer est le premier
de la liste, parce que c'est le seul qui immobilise des cartes sans prévenir.

| Trou | Ce qu'on en ressent |
|---|---|
| **Sortir un atelier.** Aucune commande dédiée ne sort un atelier ni ne ramène son Directeur ou ses cartes au siège (seul un `join` d'un autre dossier retire l'atelier, et il en crée un autre). | Un atelier arrêté retient toutes ses cartes (absent, sans repli sur le siège). Carte à venir. |
| **Transférer une carte.** Le transfert n'a pas de commande. | Impossible de confier une carte à un autre Directeur ou au siège. |
| **Cloner.** L'atelier ne clone jamais, et rien ne dit où cloner, hors de cette page. | La carte ne démarre pas tant que le clone manque. |
| **Un service.** `runner serve` tourne au premier plan, sans launchd ni systemd. | Un terminal fermé rend l'atelier absent après 90 s. |
| **Ce qu'un atelier ne sait pas faire.** Pas de serveur de carte, ni de `run`, `test` ou `card artifact --run`, ni d'autre harnais que Claude Code. | Une partie des cartes ne peut pas y tourner. |
| **La version.** Réglé : `debussy runner` est dans la version publiée `v0.2.0` (et dans les nightlies depuis `v0.2.0-nightly.18`). | Rien : la page se suit sur ces versions. |
