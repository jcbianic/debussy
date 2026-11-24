# Banc de mesure de la gateway (carte 146)

Outils **manuels, hors CI** : aucun fichier ici n'est un test, la suite ne les collecte pas. Ils mesurent les lectures de la gateway
et de la CLI sur une **copie** du ledger, jamais sur le ledger vivant. Aucune dépendance en plus de celles du cœur.

| Fichier | Rôle |
|---|---|
| `amplify.py` | multiplie une copie du ledger ×K, de façon déterministe (D2 = D1 ×5) |
| `routes.py` + `routes.txt` | chaque route GET : médiane et plancher sur N répétitions, seuil en paramètre (200 ms par défaut) |
| `pages.py` + `pages.txt` | une page de la console = la **somme** des lectures qu'elle lance ; la liste des lectures est dans `pages.txt` |
| `lock.py` | une lecture lente retient-elle les courtes ? (verrou unique du ledger) |
| `cli.py` + `cli.txt` | durée de commandes CLI, au-delà du plancher de démarrage de Python |
| `gateway.py` | commun : sert la gateway de la copie sans boucle de fond, chronomètre un GET |

Les ids de `routes.txt`, `pages.txt` et `cli.txt` sont ceux de l'instance mesurée : adaptez-les à votre copie.

## Reconstruire D1 et D2

1. **D1, un instantané.** Avec l'API de sauvegarde de SQLite, qui ne fait que lire le fichier vivant :

   ```python
   import sqlite3

   src = sqlite3.connect("file:<runtime>/debussy.sqlite?mode=ro", uri=True)
   src.backup(sqlite3.connect("<dossier>/d1/debussy.sqlite"))
   ```

   Notez son sha256 et son schéma (`PRAGMA user_version` ou la table des migrations) : il doit être celui du code mesuré, car
   aucune migration n'est faite sur une copie.
2. **D2.** Copiez D1 puis amplifiez la copie : `cp -r <dossier>/d1 <dossier>/d2 && python amplify.py <dossier>/d2/debussy.sqlite 5`.
   Il imprime les violations de clés étrangères (0 attendu) et le nombre de lignes par table.
3. **Mesurer.** Depuis `core/` avec le code à mesurer, `DEBUSSY_RUNTIME` sur le dossier de la copie (et `DEBUSSY_INSTANCE`,
   `DEBUSSY_CLAUDE_DIR`, `DEBUSSY_VIBE_DIR` si besoin) :

   ```sh
   DEBUSSY_RUNTIME=<dossier>/d2 uv run python tools/perf/routes.py --reps 5 --out d2-routes.json
   DEBUSSY_RUNTIME=<dossier>/d2 uv run python tools/perf/pages.py --reps 5
   DEBUSSY_RUNTIME=<dossier>/d2 uv run python tools/perf/lock.py --slow /agents/<id>
   DEBUSSY_RUNTIME=<dossier>/d2 uv run python tools/perf/cli.py
   ```

## Précautions

- Jamais le ledger vivant : seulement une copie faite par l'API de sauvegarde.
- Jamais `debussy start`, jamais la passe du moteur (`sweep`) sur une copie : `gateway.py` sert l'application sans boucle de fond.
- La CLI de mesure tourne sans `DEBUSSY_SESSION_ID` (ni `DEBUSSY_RUN_ID`), seulement sur une copie : `cli.py` les retire.
- Le poste fait aussi tourner l'instance : une route varie du simple au double d'un passage à l'autre. Comparez l'avant et l'après
  **dans le même passage**, sur 5 répétitions, médiane et plancher.
