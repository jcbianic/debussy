# ADR 0107 — Un login par Directeur ; la console du hub sur le réseau local

**Statut** : accepté (2026-11-28), carte 223 de l'instance medicis (T3 de la suite « plusieurs Directeurs » : « hub joignable sur le
réseau local, un login par Directeur »). Remplace les décisions D1, D2 et D4 de l'ADR 0027 (acceptée en l'état le même jour) et amende
l'ADR 0018 : D1 se scinde, D2 tient, D3 tient avec une exception nommée.
*Amendé par la carte 413* (D3, D4, D7) : la clé fonde le premier login et le renouvelle, sans plus ouvrir de session ; sur un hub local
avec console, `debussy start` ne demande plus le premier login au terminal : il imprime `/login#<clé>` et la console le fonde (D3, et la
ligne « Taper le mot de passe au terminal » des options pesées).
*Amendé par la carte 449* (D3) : les logins se gèrent au terminal du siège **ou** depuis la console, sur la machine du siège seulement.
*Amendé le 2026-12-14* (D7) : la console compresse ce qu'elle répond à un navigateur d'une autre machine (pages, catalogues, relais de
`/api`), jamais à celui du hub : la boucle locale n'y gagne rien.

## Le contexte

- Après la carte 222, le domaine connaît des Directeurs nommés (`director:<login>`). Mais le hub n'écoute que sur `127.0.0.1` et sa
  porte (ADR 0027) ne connaît qu'un login : un second Directeur ne peut ni joindre la console depuis son poste, ni s'y présenter sous
  son nom, et la passerelle agit en `DIRECTOR` pour tout le monde.
- Les Directeurs sont pairs (réponse du Directeur sur la carte 219) : il n'y a pas de rôle d'administrateur.
- Le hub est la machine qui tient le ledger, les médias, la passe du moteur, la passerelle et la console. Tout le travail des agents
  y reste jusqu'à l'atelier sur le poste (carte 223, T4).
- Ni TLS ni exposition publique : TLS est hors du périmètre de la carte 219.

## Les décisions

**D1. Un login par Directeur, dans `<runtime>/directors.json`.** Le module `Directors` du noyau (`kernel/director.py`,
`Settings.directors`) remplace `Credentials` et `Settings.director`. Le fichier est lisible par son seul utilisateur (0600), hors du
ledger, écrit à côté puis mis en place par `os.replace`, chaque lecture-modification-écriture sous `flock` (le CLI et la passerelle
l'écrivent tous deux). Un compte porte :
- un **login** : l'identifiant immuable `[a-z][a-z0-9-]{0,31}`, le `<login>` de `director:<login>` ;
- un **nom** affiché, à part, et une image facultative ;
- un mot de passe haché (scrypt) d'**au moins 12 caractères** ;
- une **génération**, qui monte à chaque mot de passe posé ou réinitialisé et à chaque révocation.

Un login révoqué reste dans le fichier et n'est **jamais réattribué** : le journal ne change jamais d'auteur.

**D2. Le badge est le cookie de la porte.** Il porte un login, une génération et une fin (24 heures), signés de la clé :
`<login>.<génération>.<fin>.<HMAC-SHA256(clé, login|génération|fin)>`, comparé en temps constant. La signature quitte la passerelle
pour le noyau (`Directors.reads(badge)`). Un badge est refusé s'il est falsifié, fini, ou d'une génération passée. La passerelle relit
`directors.json` quand son `stat` change : une révocation tombe dès la requête suivante. Le cookie reste HttpOnly, SameSite=Lax, nommé
d'après la clé ; le drapeau `Secure` est impossible sans TLS.

**D3. Le mot de passe se pose par une invitation à usage unique.** `debussy director invite <login> [--name NOM]` imprime
`http://<adresse de la console>/welcome#<secret>` : le secret est dans le fragment, qu'aucun serveur ne reçoit. Il fait 32 octets
aléatoires, gardés hachés avec leur fin (24 heures), une seule en cours par login. Le Directeur choisit son mot de passe dans son
navigateur (`POST /director/welcome`), l'invitation est consommée. Le **premier** login suit la même idée : sur un hub qui n'écoute que
la boucle locale (ni console ni porte des runners hors de `127.0.0.1`) et qui a une console, `debussy start` n'en demande rien au terminal
et imprime `…/login#<clé>` ; la console le fonde (`POST /director/found`) avec la clé du lien, qu'elle retire de la barre d'adresse. Sur un hub
exposé, ou sans console, le terminal le demande comme avant. Le même verbe **réinitialise** : sur un login existant, le mot de
passe est effacé, la génération monte, les badges tombent aussitôt. Sur un login révoqué, il est refusé. `debussy director revoke`
ferme les badges du compte ; `list` n'imprime aucun secret. `debussy director password` disparaît. Ces commandes sont refusées dans une
session et hors d'un terminal (3) : quiconque tient le terminal du hub gère les comptes, sans rôle d'administrateur.
*Carte 449* : la console invite aussi (`POST /director/logins/{login}/invite`), à une condition : le navigateur est sur la machine du siège.
Ce fait, la console seule le voit (le socket du navigateur) ; elle le pose sur chaque requête qu'elle relaie (`x-debussy-at-hub: 1|0`,
écrasé s'il vient d'un navigateur) et la passerelle le lit, sans l'en-tête comme avec `0` : `409 NOT_AT_HUB`. Une session du siège peut
forger l'en-tête comme elle forge un badge, ce que D9 accepte déjà. La console n'invite qu'avec `reset=False` : un login **actif** est refusé
(`ACTIVE`), son mot de passe ne se réinitialise qu'au terminal ; seul un nouveau login, ou le lien refait d'un invité, passe par elle. Le mot de
passe n'est jamais tapé par celui qui crée le compte, sauf le premier login d'un hub exposé ou sans console, que `debussy start` demande
au terminal du hub (celui qui le tape est celui qui s'en servira) ; sur un hub local avec console, la console le fonde.
*Carte 449, révocation* : la console révoque aussi (`POST /director/logins/{login}/revoke`), sous la même condition « au siège » (`409 NOT_AT_HUB`).
`revoke` refuse le **dernier login actif** (`409 LAST_LOGIN`, code 3 au terminal), **partout** : la règle est écrite une fois dans `Directors`,
sous son verrou, qui la tient contre deux révocations simultanées. Pour fermer les badges du dernier login, on le réinitialise (`debussy director
invite`). Un login invité ou déjà révoqué ne compte pas comme actif ; un login révoqué ne se réattribue jamais. La console, sur son propre login,
revient à la porte à la lecture suivante (401).

**D4. La clé signe, et fonde le premier login ; elle n'ouvre aucune session.** *(Amendé par la carte 413 ; D4 disait : tant qu'aucun login
n'existe, la clé ouvre encore la porte.)* La porte ne connaît que le badge. Tant qu'aucun login n'existe (révoqués compris) et que le hub
n'est pas exposé, la clé *fonde* : `POST /director/found {key, login, name, password}` crée le premier login (`Directors.found`), pose son
badge, et **renouvelle la clé** sous le même verrou, dans cet ordre : vérifier, écrire la nouvelle clé, ajouter le login (un arrêt entre les
deux laisse une clé neuve et aucun login, jamais un login que la clé imprimée signerait encore). Le lien imprimé meurt donc avec la
fondation, et le cookie prend le nom de la nouvelle clé. La route répond 409 `EXISTS` dès qu'un login existe ou que le hub est exposé, **sans
comparer la clé** (elle n'est pas un oracle) ; une mauvaise clé répond 401 `WRONG_KEY` après la pause. Un refus (`EXISTS`, `REVOKED`,
`LOGIN`, `NAME`, `PASSWORD`) ne touche pas à la clé. Tant que personne n'a fondé, la clé imprimée peut fonder sans date de fin : même
fenêtre qu'une invitation en attente, risque accepté par la carte 413. Changer un mot de passe ou
révoquer ferme les badges du compte, ce qui amende l'ADR 0027 (D4 : « changer le mot de passe ne ferme pas les sessions »).

**D5. La reprise de `director.login`.** À la première lecture, `director.login` devient le premier login : son nom s'il est un login
valide, sinon sa forme réduite (`Jean Bianic` donne `jean-bianic`), le nom restant pour l'affichage ; le haché et l'image
`director.avatar.*` passent à ce login. Le fichier est renommé `director.login.old`, non supprimé. `debussy start` le signale une fois,
avec la commande qui réinitialise si le mot de passe fait moins de 12 caractères (un mot de passe juste mais trop court n'ouvre plus).

**D6. Les essais de mot de passe coûtent le même à tous.** Un login inconnu coûte un scrypt, comme un login connu (haché factice).

**D7. La console écoute sur le réseau local ; elle seule.** `[listen] address` de `debussy.toml`, l'option `--listen` de
`debussy start`, la variable `DEBUSSY_LISTEN_ADDRESS`. La passerelle reste sur `127.0.0.1`. Le hub refuse de démarrer (1), avant de
lancer quoi que ce soit et en disant pourquoi, sur une adresse non spécifiée (`0.0.0.0`, `::`), un nom plutôt qu'une adresse IP, une
adresse non privée, `--dev` hors du bouclage, ou sans aucun login actif. Exposée, la porte ne laisse la clé fonder rien (D4). La console vérifie `Host`
(l'adresse et le port écoutés, rien d'autre) et `Origin` (présente et étrangère : refusée). Les mauvais essais sont sérialisés par login
et un sémaphore borne scrypt. *Compromis :* la pause d'un mauvais essai est tenue dans le verrou du login, si bien qu'une machine du réseau qui envoie N essais faux sur `jc` met le vrai `jc` en file pendant N secondes. Accepté : l'alternative (une pause hors verrou, ou par adresse) laisse deviner plus vite un mot de passe, et le réseau est privé ; un déni de connexion passager vaut mieux qu'une porte qui cède. La console compresse ce qu'elle répond à un navigateur d'une autre machine : ses pages, ses catalogues et le relais de `/api`, en brotli (qualité 4) ou en gzip, un flux d'événements jamais, ce qui est déjà compressé (les fichiers du build) tel quel ; au hub, rien, la boucle locale ne gagnant rien à ce que le processeur paierait (amendement du 2026-12-14). Ces règles, de la console et du démarrage, ne sont pas des règles du domaine. *(Construites aux tickets 2
et 3 de la carte ; cet ADR les fixe.)*

**D8. L'appelant est établi depuis le réseau, déclaré au hub.** L'ADR 0018 D1 se scinde : une requête qui arrive par la porte porte
l'appelant `director:<login>` que le badge **établit**. Au hub (session, CLI, moteur), il reste **déclaré**. *(La passerelle qui le
transmet à chaque route : ticket 2 de la carte.)*

**D9. L'ADR 0018 tient.**
- **D2 tient** : `NOT_YOURS` et `DIRECTOR_ONLY` gardent d'une erreur, pas d'un adversaire.
- **D3 tient, avec une exception nommée** : la porte est une frontière contre une **machine du réseau qui ne tient aucun secret**.
  Elle n'en est une ni contre une session du hub, ni contre un pair. Le login n'est présenté comme protection contre rien d'autre.
- **Un agent du hub peut signer un badge pour n'importe quel pair**, puisqu'il lit `director.key` sous le même utilisateur du
  système. Le journal dit donc qui *déclare* avoir agi, pas qui a agi. Cela reste vrai jusqu'à l'atelier sur le poste (T4), qui sort
  les agents des Directeurs de cette machine ; l'atelier du hub devra encore passer sous un autre utilisateur du système.
- Tout tourne sur le compte Claude du hub jusqu'à T5.

## Les options pesées

- **Un rôle d'administrateur** : une hiérarchie que le modèle refuse (les Directeurs sont pairs).
- **Un secret de fondation à usage unique** (carte 413) : un nouvel état dans `directors.json` pour le même effet que le renouvellement de la
  clé, qui ne coûte rien. Écarté.
- **Taper le mot de passe au terminal du hub** : celui qui crée le compte le connaîtrait. Gardé pour le seul premier login d'un hub exposé ou sans console ; sur un hub local avec console, la console le fonde (carte 413).
- **Garder « session » pour le cookie** : « session » désigne les sessions d'agents ; on dit **badge**.
- **TLS** : hors du périmètre de la carte 219. HTTP passe en clair : le mot de passe et le badge sont lisibles sur le réseau, un badge
  volé donne 24 heures de Directeur. Acceptable à domicile ou en filaire, pas sur un Wi-Fi partagé ; un tunnel SSH ou un VPN couvre les
  autres cas sans code (`docs/operating/le-siege-sur-le-reseau.md`, ticket 3).
- **Une écoute de la passerelle sur le réseau** : une seule écoute exposée, celle de la console.

## Ce qui ferait revenir sur cette décision

TLS ou une exposition publique ; des agents hors du hub (T4) ; un droit du domaine qui doit tenir face à un pair ou à une session
du hub.

## Conséquences

- Docs : l'ADR 0027 est acceptée, ses D1, D2 et D4 remplacées ici (D3 et D5 tiennent). Le glossaire garde **Hub** et **Atelier** (carte 232) et gagne
  **Badge** et **Invitation** ; **Director**, **Director's key**, **Director's login**, **Caller** et **Party** sont ajustés. Le code,
  la console et les docs disent « login », jamais « compte » (c'est le compte Claude de la brique Account).
- Code (ticket 1) : `kernel/director.py` (`Directors`), `debussy director invite|revoke|list|avatar`, la porte (`POST /director`,
  `POST /director/welcome`, `/director/persona`, `/director/avatar`), la page `/welcome`, le nom et l'image du badge dans l'en-tête.
- Les tickets 2 (l'appelant de la requête) et 3 (l'écoute) suivent ; sans le 2, le journal signe encore « Directeur » pour tous.
