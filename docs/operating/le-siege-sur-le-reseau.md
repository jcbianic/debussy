# Le siège sur le réseau local

Par défaut, la console de Debussy n'écoute que sur `127.0.0.1` : on ne l'ouvre que depuis la machine qui l'exécute, le **siège**. Cette note dit comment la
rendre joignable depuis les postes du réseau local, pour qu'un second Directeur y entre sous son propre login, et comment faire sans l'exposer, par un
tunnel SSH ou un VPN. Elle ne dit pas que le login protège de quoi que ce soit d'autre que d'une machine du réseau qui ne tient aucun secret (ADR 0018, D3).
Pour que ce pair fasse aussi tourner ses cartes sur sa propre machine, voir [le siège et ses ateliers](le-siege-et-ses-ateliers.md).

## Ce que le siège expose, et ce qu'il n'expose pas

- **Seule la console écoute sur le réseau.** La passerelle reste sur `127.0.0.1`, quoi qu'on écrive : la console la relaie.
- **HTTP en clair, pas de TLS.** Le mot de passe et le badge passent lisibles sur le réseau, et le badge n'a pas le drapeau `Secure` (impossible sans TLS) : un
  badge volé donne vingt-quatre heures de Directeur. C'est acceptable à domicile ou en filaire, **pas sur un Wi-Fi partagé** : passez alors par un tunnel.
- **Pas d'exposition publique.** Le siège refuse de démarrer sur une adresse qui n'est pas privée.
- **Les agents du siège signent pour qui ils veulent.** Ils lisent `director.key` et peuvent signer un badge pour n'importe quel login : le journal d'une carte
  dit qui *déclare* avoir agi, pas qui a agi. Cela reste vrai tant que les agents tournent sur la machine du siège.

## Poser l'adresse

L'adresse est celle d'une interface privée du siège (par exemple `192.168.1.20`). Dans l'ordre de ce qui l'emporte :

1. l'option `debussy start --listen 192.168.1.20` ;
2. la variable `DEBUSSY_LISTEN_ADDRESS=192.168.1.20` (l'environnement, ou le `.env.local` de l'instance, qui n'est pas versionné) ;
3. le fichier `debussy.toml` de l'instance :

   ```toml
   [listen]
   address = "192.168.1.20"
   ```

4. sinon `127.0.0.1`.

`debussy start` dit d'où vient l'adresse (`listen 192.168.1.20 (debussy.toml)`) et la porte qu'il imprime est celle de cette adresse.

Pour y entrer depuis un téléphone du même réseau, ouvrez cette porte sur le siège : « Ouvrir sur un téléphone » y montre un QR code de l'adresse, qui ne porte
aucun secret (le téléphone demande le login). Sur `127.0.0.1` la porte ne le propose pas : l'adresse ne mènerait le téléphone qu'à lui-même.

### Les refus de démarrer

`debussy start` sort en 1, avant de lancer quoi que ce soit, et dit pourquoi, dans cinq cas :

| Cas | Pourquoi |
|---|---|
| `0.0.0.0` ou `::` | cela écoute sur toutes les interfaces, les publiques aussi |
| un nom (`seat.local`) plutôt qu'une adresse IP | un nom peut désigner n'importe quelle adresse |
| une adresse qui n'est pas privée (`10/8`, `172.16/12`, `192.168/16`, `fc00::/7`…) | la console ne se pose jamais sur un réseau public |
| `--dev` hors de `127.0.0.1` | le serveur de développement n'a pas de porte |
| aucun login actif | hors de `127.0.0.1`, la clé n'ouvre plus la porte : sans login, personne n'entrerait |

Les adresses du VPN maillé de Tailscale (`100.64.0.0/10`) ne comptent pas pour privées : passez par le tunnel SSH ci-dessous.

## Inviter, réinitialiser, révoquer

Au terminal du siège (jamais depuis une session) :

```
debussy director invite alice --name "Alice"   # imprime http://192.168.1.20:3150/welcome#<secret>
debussy director invite alice --listen 192.168.1.20   # le lien suit `--listen` de `debussy start`, comme `[listen]`
debussy director invite alice                  # sur un login qui existe : une réinitialisation, ses badges tombent aussitôt
debussy director revoke alice                  # ses badges tombent aussitôt, et le login n'est jamais réattribué
debussy director list                          # les logins, sans aucun secret
```

Depuis la console, sur la machine du siège, la région « Logins » de la page Instance invite un Directeur (« Inviter un Directeur ») et refait le lien d'un
invité (« Nouveau lien ») ; un autre poste voit la liste sans pouvoir agir. La console ne réinitialise jamais un login actif : cela reste au terminal.

Le lien sert une fois, pendant vingt-quatre heures, et vaut un mot de passe tant qu'il n'a pas servi : passez-le par un canal tenu. Le Directeur choisit lui-même
son mot de passe, de douze caractères au moins, dans son navigateur.

## Ce que la console vérifie

- **`Host`** : celui de l'adresse et du port écoutés, rien d'autre. Un nom qu'on aurait pointé vers le siège est refusé (403).
- **`Origin`** : sur `/api/**`, une `Origin` présente et étrangère est refusée (403) ; la même origine et une `Origin` absente passent. Cela ferme aussi le POST d'un
  serveur de carte (ADR 0097) lancé sur un autre port de la même machine.
- **Les mauvais essais** : ceux d'un même login se font l'un après l'autre, chacun suivi d'une seconde de pause tenue dans le verrou (compromis assumé, ADR 0107 D7 : une machine qui envoie N essais faux sur `jc` met le vrai `jc` en file N secondes) ; les logins inconnus
  partagent un seul verrou ; au plus deux calculs de mot de passe tournent en même temps.

Chaque Directeur entre sous son login et le journal le signe : `director:<login>`.

## Sans exposer le siège : un tunnel SSH ou un VPN

Laissez `[listen]` tel quel (`127.0.0.1`) et faites arriver le poste jusqu'à la console par un canal chiffré.

**Tunnel SSH**, depuis le poste du pair (il lui faut un compte SSH sur le siège) :

```
ssh -N -L 3150:127.0.0.1:3150 <utilisateur>@<siège>
```

puis `http://127.0.0.1:3150/login` dans son navigateur. Le trafic est chiffré par SSH, et la console reste sur la boucle locale du siège : l'`Origin` n'est pas en jeu, mais `Host`
l'est encore : sur la boucle locale, la console ne répond qu'à `127.0.0.1:<port>`, `localhost:<port>` et `[::1]:<port>`, où `<port>` est celui de la console. Un tunnel
ouvert vers un autre port local (`-L 4000:127.0.0.1:3150`) reçoit donc un 403 : gardez le même port des deux côtés. Un login par Directeur reste nécessaire pour être nommé au journal.

**VPN** (WireGuard, Tailscale…) : le siège et les postes sont sur un réseau chiffré. Avec une adresse privée de ce réseau, posez-la en `[listen]` ; si le VPN
donne des adresses que Debussy ne tient pas pour privées (Tailscale), passez par le tunnel SSH à travers lui.
