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

- **Au siège**, une version qui contient `debussy runner` : `v0.2.0-nightly.18` ou plus récente (`debussy instance show` affiche la version, par
  exemple `debussy 0.2.0-nightly.19`). Aucune nightly plus ancienne ne le contient. Ce trou-là est réglé depuis `v0.2.0-nightly.18`.
- **Chez le pair**, la même version, épinglée à l'installation :

  ```
  curl -fsSL https://raw.githubusercontent.com/jcbianic/debussy/main/install.sh | DEBUSSY_VERSION=v0.2.0-nightly.18 sh
  ```

  Tant que le dépôt est privé, il faut un `gh auth login` qui le lit. Le pair a aussi `claude` (Claude Code) connecté sous **son** compte, et `gh auth`
  qui lit et pousse sur les dépôts des boards dont il recevra des cartes.
- **Entre les deux**, un chemin réseau jusqu'à la porte des ateliers (étape suivante). Pour que le pair entre aussi dans la console sous son login, celle-ci
  doit lui être joignable : voir [le siège sur le réseau local](le-siege-sur-le-reseau.md).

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

imprime une ligne par atelier, puis la ligne `hub` du siège, puis `door fingerprint <sha256>` (la même empreinte).

### 3. Inviter le pair

```
debussy director invite alice --name "Alice"
```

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
