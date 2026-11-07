# console2 : console v2 de Guildery

Reprise de la console Nuxt 4 + Nuxt UI de Debussy (`proto/console`, commit source `debussy@791c1b0`, arbre propre).
Le contrat de la passerelle est vendu dans `contract/` (en-tête « Copié de debussy@791c1b0 », ne pas éditer ici) ;
aucun import ne sort du dépôt. Brief : `BRIEF.md` ; correspondance Debussy / Guildery : `MAPPING.md`.

## Lancer en mock (sans cœur)

Prérequis : Node 24, pnpm 12.

```sh
cd console2
pnpm install
env -u CONSOLE_CORE_URL pnpm exec nuxt dev --port 3150 --host 127.0.0.1
# puis : curl -s http://127.0.0.1:3150/api/state   (ou http://127.0.0.1:3150/board/self)
```

Sans `CONSOLE_CORE_URL`, la console sert les données simulées de `server/gateway/mock-gateway.ts`
(pastille « Données simulées » dans l'en-tête). Port 3150 (éviter 3200-3299, 8902-8905, 8910).

Vérifications : `pnpm typecheck` ; `pnpm test` (206 tests de la console, hors tests liés au cœur de Debussy).

## Point de jonction : la passerelle Guildery

L'adaptateur http existant se branche par `CONSOLE_CORE_URL`, 127.0.0.1 obligatoire, sans en-tête Origin :

```sh
CONSOLE_CORE_URL=http://127.0.0.1:8910 pnpm exec nuxt dev --port 3150 --host 127.0.0.1
```

8910 est le port de la passerelle (piste A, `bin/gateway`). Rien n'est configuré de ce côté ici.

## Service permanent (J4)

Deux unités systemd utilisateur, `core/ops/systemd/` (même esprit que `guildery-console.service`, `Restart=always`,
`RestartSec=5`, PATH Node 24 par le drop-in `guildery-.service.d`) :

| Unité | Lanceur | Écoute | Rôle |
|---|---|---|---|
| `guildery-gateway.service` | `bin/gateway` | 127.0.0.1:8910 | la passerelle, lecture de l'état du checkout dont elle sort (`GUILDERY_STATE_HOME` = `GUILDERY_HOME`) |
| `guildery-console2.service` | `bin/console2` | `CONSOLE2_BIND`:`CONSOLE2_PORT`, 127.0.0.1:3150 | le serveur Nuxt de **production** (`node core/console2/.output/server/index.mjs`), `NUXT_CORE_URL=http://127.0.0.1:8910` ; `After=`/`Wants=` de la passerelle |

**Écoute : le réseau local et le VPN, accès filtré (§ 17 de MAPPING.md).** `guildery.conf` pose `CONSOLE2_BIND=0.0.0.0`
(`127.0.0.1` ramène la console à la machine). Chaque requête de la console (page, ressource, `/api/*`, flux) est soumise
d'abord à la passerelle (`GET /api/access`, sur 127.0.0.1:8910, jamais exposée), qui applique les règles de la v1 : un client
du LAN (`LAN_NET`) ou de la machine passe ; un client hors LAN (le VPN WireGuard de la Freebox) n'est admis que s'il est un
appareil autorisé, à toute heure, sauf coupure (`operating/REMOTE_HOLD`) ; un nom d'hôte hors de la liste de la v1
(`CONSOLE_HOSTS`, nom de la machine, `<nom>.local`, IP du LAN) est refusé ; passerelle muette = refus (sauf la machine). Puis
le login : une session de `CONSOLE_SESSION_H` heures (6 par défaut), la même que la v1.
**Comment un appareil VPN obtient l'accès** : (1) l'autoriser une fois, depuis la console v1 sur le LAN, Réglages › Accès distant
(ou `REMOTE_DEVICES` dans `guildery.conf`, ou `operating/remote-devices.json`) ; (2) ouvrir
`http://<nom ou IP de la machine>:3150` et se connecter. Le nom utilisé doit être dans la liste d'hôtes de la v1. La coupure
d'urgence : `REMOTE OFF` sur Discord ou « Couper » (v1) ; tant qu'elle dure, 403 « Accès distant coupé », jusqu'à `REMOTE ON`
ou « Rouvrir » (console v1 sur le LAN).

**HTTPS (interrupteur `CONSOLE2_TLS`, `off` à la livraison).** `on` : `bin/console2` lit `CONSOLE_TLS_CERT` et `CONSOLE_TLS_KEY` (ceux de `bin/tls`), pose
`NITRO_SSL_CERT` et `NITRO_SSL_KEY` (les deux, jamais l'une seule) et la console sert en `https://<hôte>:3150` ; un PEM absent ou illisible arrête l'unité
(jamais de service en clair). `auto` : https si les deux fichiers sont lisibles, sinon http avec un avertissement. Cookie `Secure` et Origin `https://` attendus
dès que le TLS est actif (`tlsOn()`, `server/gateway/tls.ts`) ; la passerelle reste en HTTP sur 127.0.0.1. Activer : `bin/tls renew` (le certificat porte alors
127.0.0.1 et `CONSOLE_HOSTS` ; même autorité, rien à refaire sur les appareils), `CONSOLE2_TLS=on` (guildery.conf ou drop-in `guildery-console2.service.d`),
`systemctl --user restart guildery-console2`, puis `curl --cacert runtime/tls/ca.crt https://localhost:3150/api/health`. Retour : `CONSOLE2_TLS=off`.

**Le build n'est pas fait par l'unité.** `bin/land` vérifie `is-active` 3 s après le restart et reverte le landing
si l'unité n'est pas active : un `ExecStartPre` de build la laisserait « activating » et ferait reverter chaque
landing. Donc, quand un landing touche `core/console2/` (hors `core/console2/gateway/` et les `.md`) :

1. avant la fusion, dans le worktree, `bin/console2 build` : copie des fichiers de `core/console2/` dans un dossier
   temporaire, `pnpm install --frozen-lockfile`, `pnpm build` vers `core/console2/.output.new` (une console dev qui tourne
   dans le worktree garde son `.nuxt` et ses `node_modules`). Environ 30 s sur cette machine, pendant lesquelles
   l'ancien build continue de servir. Un build qui échoue **refuse le landing (code 3, raison `build`), rien n'est
   fusionné** ;
2. après la fusion, juste avant le restart : `core/console2/.output` devient `.output.old`, `.output.new` devient
   `.output` (trois renommages) ;
3. restart de `guildery-gateway` (si `bin/gateway` ou `core/console2/gateway/` ont changé) puis de `guildery-console2`
   (build neuf, `bin/console2` modifié, ou passerelle redémarrée) ; inactive ensuite : landing reverté et
   **l'ancien build remis** (`.output.old`), exit 5, comme pour les autres unités.

Une unité qui ne tourne pas avant la fusion (non installée) n'est ni redémarrée ni jugée, `bin/land` le dit : un
landing de `core/console2/` reste sûr tant que les unités ne sont pas installées. Le build, lui, est fait et mis en
place quand même (il valide le code, et le premier démarrage a de quoi servir).

**Indisponibilité d'une mise à jour.** Le build ne coupe rien. La coupure est le restart : la passerelle puis la
console, quelques secondes (démarrage de `uv run` + Python, de Node, premier calcul de l'état, ~1,5 s sur le vrai
état), pendant lesquelles la page déjà ouverte garde ce qu'elle affiche. Le navigateur rouvre seul son flux
`/api/stream` (`useGateway`) et le serveur Nuxt rouvre le sien vers la passerelle toutes les secondes
(`http-gateway`) : rien à rafraîchir à la main. (Valeur à mesurer au premier landing réel avec les unités.)

### Installation (à faire par le Director, rien n'est installé ni démarré par les landings)

Les unités arrivent dans `~/.config/systemd/user/` par des liens vers le checkout vivant, comme les autres
(`docs/operating/runtime.md`). Le build doit exister avant le premier démarrage : il est fait par le landing qui
apporte J4 (`core/console2/.output` dans le checkout vivant). Sinon, depuis le checkout vivant :
`bin/console2 build && mv core/console2/.output.new core/console2/.output`.

```sh
H=/media/jcbianic/FastData/jcbianic/Projets/guildery
test -f $H/console2/.output/server/index.mjs && echo "build présent"

# 1. retirer l'ancien Nuxt dev (:3150) et la passerelle lancée à la main (:8910), s'ils tournent
ss -ltnp | grep -E ':(3150|8910) '          # repérer les PID, puis les arrêter (kill <pid>)

# 2. installer les deux unités, sans rien démarrer
ln -s $H/ops/systemd/guildery-gateway.service  ~/.config/systemd/user/
ln -s $H/ops/systemd/guildery-console2.service ~/.config/systemd/user/
systemctl --user daemon-reload

# 3. activer et démarrer (la console tire la passerelle par Wants=)
systemctl --user enable --now guildery-gateway guildery-console2

# 4. vérifier
systemctl --user is-active guildery-gateway guildery-console2
curl -s http://127.0.0.1:3150/api/health      # {"ok":true,"build":"<sha>","source":"live",...}
journalctl --user -u guildery-console2 -n 20
```

Dès qu'elles sont installées, `bin/land` les juge : un landing qui les laisse inactives est reverté.

### Retour arrière

```sh
systemctl --user disable --now guildery-console2 guildery-gateway
rm ~/.config/systemd/user/guildery-gateway.service ~/.config/systemd/user/guildery-console2.service
systemctl --user daemon-reload
# la console dev reprend : cd console2 && pnpm exec nuxt dev --port 3150 --host 127.0.0.1 (voir plus haut)
```

Un mauvais build servi à la main : `mv core/console2/.output core/console2/.output.bad && mv core/console2/.output.old core/console2/.output
&& systemctl --user restart guildery-console2`. Un mauvais landing se reverte comme les autres (`git revert`), le
landing suivant reconstruit.

macOS : pas d'équivalent launchd (`core/ops/launchd/` n'a que tick, console, responder, sync, voir `MAPPING.md` § 15) ; sur
un Mac, `bin/gateway` et `bin/console2` se lancent à la main, `bin/land` les voit « non démarrés » (`bin/lib/svc`) et
ne les juge pas.

## Libellés

Tous les libellés des écrans du périmètre (en-tête, barre latérale, board d'auto-amélioration, détail d'une carte)
sont dans `app/utils/labels.ts` (objet `L`, auto-importé). Les écrans hors périmètre n'y sont pas migrés : ils sont
à masquer via `Snapshot.unavailable`, pas à traduire.

## Ce qui n'a pas été repris de Debussy

- `scripts/demo-*.ts` (démos qui démarrent le cœur Debussy) ;
- `server/gateway/gateway.test.ts`, `server/gateway/artifact.test.ts`, `app/utils/cardView.test.ts` : ils importent le cœur
  de Debussy (`core/src/journal`, `core/src/gateway/live`, etc.), non vendu. Le test de contrat sera rejoué contre la passerelle Guildery ;
- le superviseur Debussy, la page Versions et « Mettre à jour » (ADR 0013) : volontairement pas repris, et retirés de la console. Redémarrer la console ou la
  passerelle se fait dans Instance › Machine › Services (commande `services-restart`), qui montre aussi le commit sur lequel tourne chaque pièce (console : son build ; passerelle : le commit lu au démarrage ; cœur et tick : la tête du checkout) face à la pointe de `origin/main` (`GET /api/services`). Le dépôt n'en contenait pas dans `proto/console`
  (seuls `CONSOLE_OUTPUT_DIR` / `CONSOLE_BUILD_DIR` dans `nuxt.config.ts` en gardent la trace, inoffensifs).

## Orchestrateur / présentateur (convention des onglets et pages)

Un écran qui lit le cœur et agit se découpe en quatre modules, du plus profond au plus mince :

| Module | Où | Rôle | Testé |
|---|---|---|---|
| Règles d'affichage | `app/utils/<x>View.ts` | `present<X>(faits) → vm` pur : ce qui existe, ce qui est permis, les libellés. Sans Vue, sans route, sans passerelle. | `node --test`, sans navigateur |
| Orchestrateur | `app/composables/use<X>Orchestrator.ts` | Le seul qui lit la passerelle (`useCardQuestions`… de `card-detail/slices`), la route, les capacités, les toasts et le clavier. Rend `{ vm, gestes }`. | par ses règles |
| Présentateur | `app/components/**/<X>View.vue` | Props `vm` en entrée, émissions en sortie. Ni composable de données, ni `useToast`. Garde seulement l'état d'affichage (dépliages, curseur d'un explorateur). | rendu |
| Montage | `app/components/**/<X>Pane.vue` | Appelle l'orchestrateur et passe `vm` au présentateur. | |

Faits : Questions, Tests, Pistes, Échanges, Diff, Orchestration, Écrans (démo et `ProofImages`), Post-mortem, la page d'une carte (`useCardPageOrchestrator` + `useCardPageChrome`) et la barre latérale. Mock ou cœur : `utils/cardMode.ts` dit en un endroit tout ce qui change (drapeaux nommés par leur raison, jamais un `demo` booléen dans un gabarit). Les gestes d'une carte sont des modules à deux adaptateurs (`demo`, `core`) choisis une fois : `card-detail/{questions,pistes,review,runs,screens}.ts` ; `proofs`, `conversation` et `postmortem` n'ont que l'adaptateur cœur (`can` est faux en démo). Ce que la démo fait est en fonctions pures (`utils/cardDemo.ts`, testé). Chaque onglet compose les modules qu'il lui faut dans `card-detail/slices.ts` ; `useCardDetail` ne garde que la lecture (détail, voisines, totaux, décomptes). Le lien du flux est `utils/streamLink.ts` (état par instance, testé avec une fausse source). Dans un `utils/`, nommer ses exports sans collision : Nuxt les auto-importe tous.
