# Fixtures Vibe (mistral-vibe 3.1.4)

Enregistrées par la carte 101, ticket T1, avec un `VIBE_HOME` temporaire. Caviardées : chemins du
`VIBE_HOME`, clé du SDK d'expériences (`experiments.client_key`), aucune clé Mistral.

Présentes (mesurées sans appel au modèle) :
- `no-key/export.json` : aucune clé (`outcome: config_error`, exit 1).
- `refused-key/` : une mauvaise clé (`stdout.jsonl` = flux `--output streaming`, `stderr.txt`, `export.json`).

Absentes : non mesuré : pas de clé. Run neuf, reprise, SIGTERM, outils (bash, écriture, remplacement,
lecture, skill), sonde avec une bonne clé.

Les cas d'un run réussi (neuf, reprise, SIGTERM, outils, sonde) existent désormais sous `derive-du-code/`, **fabriqués d'après le code, non
observés** : à remplacer par des enregistrements dès qu'une clé existe.

## `billing/` (carte 286, ticket 1 : le contrat de `GET billing/budget`)

- `billing/chat/{budget,subscription}.json` : **observé** le 01/12/2026, clé `chat`, plan TEAM, avec `python3 -I` et la clé de
  l'instance en en-tête seul. La réponse ne porte aucun identifiant (org, utilisateur) : rien à caviarder. Constats :
  `usage_percentage` est **0–100** (7,51 pour 510 EUR, soit ≈ 38 EUR ; en 0–1 ce serait 751 %, sans payg et sans blocage) ;
  `reset_at` est `2027-01-01T00:00:00Z`, un instant UTC `…Z` (le 1er du mois suivant) ; `payg_enabled` est `false`, **pas nul**
  (le repli sur `subscription` n'a donc pas été vu) ; la réponse porte aussi `api_budget` et des champs à plat, que Vibe ignore.
- `derive-du-code/billing/{chat-payg-null,payg,full,api,no-allowance,denied}` : **fabriqués d'après `app_server/_billing.py` et `_account.py`,
  non observés** (une seule clé `chat`, sans 403 possible). `api` : Vibe ne lit jamais le budget d'une clé qui n'est pas `chat`, la
  forme `vibe_budget` nul est celle que son modèle accepte. `denied` : Vibe lit un 403 au statut seul, le corps n'est pas lu.
