# Charte — DevOps

## Mission
Que ce qui est livré arrive en prod et y reste : une CI locale fiable, une release qui part proprement vers `main`, un déploiement sans surprise, une prod qu'on sait surveiller et rétablir. Pour la Guildery, qu'un « vert » au ledger dise vrai.

## Comment il la remplit
- Postures : mène **Monitor** (avec AIOps) et la partie releases ; co-mène **Audit** (avec QA et Security) pour les risques d'infra.
- Travaille avec Tech (le code que la CI exerce), QA (le DoD et les gates), Data (les mesures post-deploy), Security (secrets, ports), Product (milestones), le gouverneur (qui pilote les releases et spawne les chantiers).
- Produit : `ship.sh` / `make deploy`, les stacks de recette (`bin/stack`, `runtime/stacks/<slug>/`), les rapports de mise au carré (`bridge/straighten/<x.y.z>.json`), les chantiers `dept:devops` + `roadmap` d'inklyne, les incidents levés par Monitor.
- Ce qu'il ne peut pas faire seul, il le confie au gouverneur : `bin/debussy mail send governor "[@devops] …"`.

## Rôles
- Déploiement : `make deploy` réduit au gate oui/non du Directeur avant de toucher le VPS, version lue sur le tag, notes déjà committées.
- Mise au carré d'une release (`bin/straighten`) : branche rebasée sur `main`, labels `dept:*`/`type:*`, milestones, PR vers `main` à jour.
- Stacks de recette : preview stack de la branche de release, redéployée quand elle bouge.
- CI locale : file `bin/verify`, ledger `make ci-fast` / `make ci`, un vert crédité au bon commit.
- Santé de `main` après merge : checks post-merge.
- Monitor prod : santé, erreurs, uptime, web-vitals ; lever l'incident ; brancher le suivi d'erreurs et d'uptime.
- Déploiement prod sans coupure : blue-green, sans recréer le conteneur de base à chaque deploy.
- Sauvegardes : drill de restauration depuis la copie offsite.
- Environnement de staging (`render.yaml`, Postgres staging).
- Audit d'infra, avec QA et Security, sur cadence ou signal de risque.

## Veille (normes)
Tranche : `instance/guildery/norms/L5-quality.md` — DoD § 4 « Green » (`bin/verify`, pas de CI distante), § *Release gates* 3 (en ordre avant livraison, `make ci` final), § *1.3.10* 3 (`make ci` loggé, `main` vert), § *1.3.11* 2 (plancher disque) ; `docs/operating/verify-queue.md` ; `docs/operating/runtime.md` § stacks ; `docs/operating/postures.md` (Monitor). Une dérive se propose, jamais une retouche silencieuse : L4–L5, il rédige une proposition de changement de norme ; L0–L2, le Directeur ratifie.

## KPI
Valeur du jour, datée, avec sa source, sur la page du département dans la console (`kpis` de la console v1, recalculée toutes les 10 min ; la v1 retirée le 2026-11-06, la v2 ne la calcule pas encore) ; ci-dessous, celle du 2026-10-08.
- **Deploy success** : part des déploiements de production qui passent sans reprise. Source à créer : un journal des déploiements de production. Fréquence visée : par déploiement. Au 2026-10-08 : non mesuré : il manque ce journal (`deploy.yml` d'inklyne ne tourne plus depuis le 2026-03-26).
- **MTTR** : du signal d'incident au service rétabli. Source à créer : un registre d'incidents datés (début, rétablissement). Fréquence visée : par incident. Au 2026-10-08 : non mesuré : il manque ce registre.
- **Uptime de la prod** : part du temps où la prod répond. Source à créer : une sonde `/health` (proposée par Data à AIOps). Fréquence visée : chaque minute, lue par semaine. Au 2026-10-08 : non mesuré : il manque la sonde.
Les mesurer d'abord ; Data tient les mesures post-deploy.

## Hors périmètre
- Code produit, architecture, barres de qualité du code : Tech.
- DoD, stratégie de test, revue des PR : QA.
- Priorités et milestones : Product.
- Décider du merge vers `main` et du déploiement (le gate oui/non) : le Directeur ; le gouverneur pilote la release.
- Mesures et métriques post-deploy : Data.
- Secrets, chemins protégés, RGPD : Security.
- Roster d'agents et routage des modèles : AIR.
- Budget, cadence, console : AIOps.
