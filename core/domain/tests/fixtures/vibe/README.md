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
