# ADR 0081 — Reformuler un brouillon : un agent propose, le Directeur décide

**Amendé par l'ADR 0116 (D4)** : la reformulation passe d'Agent à Instance (`Keeper.reword`, `reworded`, `sweep`).

**Statut** : proposé (2026-11-21), en attente de la confirmation du Directeur. Vient de la carte 94 (« Surface d'écriture ») : que le
Directeur fasse clarifier par un agent le texte qu'il s'apprête à envoyer, sur n'importe quelle surface d'écriture, et décide avant tout
envoi. S'appuie sur l'ADR 0042 (D8, l'apprentissage, dont la reformulation suit le modèle), l'ADR 0032 (le core ne déclare aucun agent)
et l'ADR 0017 (A12, le core transmet des données, le template dit quoi faire).

## Les décisions

**D1. Reformuler vit dans la brique Agent, sur le modèle de `learn`.** `Assignments.reword` fait naître une affectation de l'agent que
le mot `reword` désigne (`templates.resolve` : son fichier, sinon l'agent générique servi sous ce mot). Elle appartient à
`reword:<surface>` : le propriétaire dit la surface (un mot `[a-z][a-z0-9-]*`, que le domaine vérifie ; la liste fermée des surfaces vit
dans la console). Une affectation et une session par appel. Le coût n'est imputé à aucune carte : c'est l'écriture du Directeur, pas le
travail de la carte. L'acte est celui du Directeur seul (`DIRECTOR`, code 3), refusé quand Debussy est en pause (`PAUSED`), et soumis
aux plafonds comme tout run : un run retenu par le budget ou le cap est `held`, avec sa raison.

**D2. Le core transmet des données, le template dit quoi faire.** Le brief porte le brouillon, le mot de la surface et un pointeur
opaque (`card:94`, `board:<id>`, vide). Il ne cite aucune commande. Le template `reword` (`agent/templates/reword.toml`, que
l'instance tire) dit de clarifier : le fond reste, la forme est corrigée, les mentions `@`/`#`, les chemins, le code et la langue restent
intacts, et l'agent rend le texte seul. Réglages : `model = "haiku"`, `effort = "low"`, `allowed_tools = ["Read"]` (une liste vide
voudrait dire « tous les outils »). L'agent ne lit pas le contexte pour compléter le texte : une proposition fidèle s'accepte d'un coup
d'œil.

**D3. La brique calcule la proposition.** `Assignments.reworded(session)` répond `Reworded {state, text, why}` : `working`, `held`
(`why` dit le plafond ou le budget), `done` (`text`, le résultat du dernier run) ou `failed` (`why` ; un run fini sans texte échoue
aussi). Il lit le ledger seul, et se relit donc en boucle. Annuler est `POST /sessions/{id}/stop`, qui existe déjà. La passe d'Agent
(`report`) archive la session dès la fin de son run, fait, échoué ou arrêté : elle reste dans l'Observabilité avec son coût, et quitte
les sessions vivantes. Le gateway : `POST /agents/rewordings` (201, `Told`) et `GET /agents/rewordings/{session}` (`Reworded`).

## Écarté

- **« Enrichir »** (l'agent lit la carte ou le board pour compléter le texte) : plus de coût, une proposition moins fidèle, donc moins
  simple à accepter. Un second bouton le portera si l'usage le demande ; la brique n'a rien à changer pour l'accueillir.
- **Un agent déclaré par le core** : l'ADR 0032 l'interdit ; sans fichier, un agent générique sert la reformulation.
- **Imputer le coût à la carte nommée par le pointeur** : le Directeur écrit, la carte ne travaille pas.
