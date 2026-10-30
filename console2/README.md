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

Vérifications : `pnpm typecheck` ; `pnpm test` (203 tests de la console, hors tests liés au cœur de Debussy).

## Point de jonction : la passerelle Guildery

L'adaptateur http existant se branche par `CONSOLE_CORE_URL`, 127.0.0.1 obligatoire, sans en-tête Origin :

```sh
CONSOLE_CORE_URL=http://127.0.0.1:8910 pnpm exec nuxt dev --port 3150 --host 127.0.0.1
```

8910 est le port de la passerelle (piste A, `bin/gateway`). Rien n'est configuré de ce côté ici.

## Libellés

Tous les libellés des écrans du périmètre (en-tête, barre latérale, board d'auto-amélioration, détail d'une carte)
sont dans `app/utils/labels.ts` (objet `L`, auto-importé). Les écrans hors périmètre n'y sont pas migrés : ils sont
à masquer via `Snapshot.unavailable`, pas à traduire.

## Ce qui n'a pas été repris de Debussy

- `scripts/demo-*.ts` (démos qui démarrent le cœur Debussy) ;
- `server/gateway/gateway.test.ts`, `server/gateway/artifact.test.ts`, `app/utils/cardView.test.ts` : ils importent le cœur
  de Debussy (`src/journal`, `src/gateway/live`, etc.), non vendu. Le test de contrat sera rejoué contre la passerelle Guildery ;
- le superviseur et la mise à jour (ADR 0013) : le dépôt n'en contenait pas dans `proto/console`
  (seuls `CONSOLE_OUTPUT_DIR` / `CONSOLE_BUILD_DIR` dans `nuxt.config.ts` en gardent la trace, inoffensifs).
