# ADR 0113 — Les propositions d'un artefact : le repère `[Pn]`

**Statut** : proposé (2026-12-01), carte 289 de l'instance medicis, « valider ou invalider une proposition dans un artefact md ». Construit
au ticket T3a de la carte. Le suivi d'une proposition d'une version à l'autre (T3b) est fait par `card/proposals.py`, au-dessus de ce repère.

## Le problème

Un cadrage, une note de conception ou un plan est souvent une liste de choses à trancher une à une. Le Directeur peut déjà marquer une
ligne, validée ou invalidée (T1, T2 de la carte, glossaire *Mark*), mais rien ne dit quelles lignes sont des propositions : le texte ne
compte pas ce qui reste à trancher, et le message à l'agent cite une ligne sans nom stable. Un repère que l'agent écrit lui-même donne les
deux, sans que le cœur sache ce qu'est un cadrage.

## Les décisions

**D1. Une proposition est une puce qui commence par `[Pn]`.** Dans un fichier markdown, une puce (`-` ou `*`) dont le premier mot est
`[P<n>]` (`- [P3] pas de courriel`) est une **proposition**, et `P3` son **repère**. Ne sont pas des repères : une case à cocher (`- [ ]`),
un `[P3]` au milieu d'une phrase ou d'une puce, une ligne hors d'une puce, une ligne d'un bloc de code clôturé (``` ou ~~~). Un artefact
sans repère se comporte comme avant.

**D2. Le repère est lu au dépôt, avec le fichier.** Comme les boîtes d'un DAG (ADR 0025), les propositions sont lues quand le fichier est
déposé et gardées dans le `content` de la ligne de l'artefact (JSON) : pas de migration, et une lecture de carte reste une lecture du ledger,
sans lecture de fichier. Un artefact déposé avant cet ADR n'a pas de repère, sans rattrapage.

**D3. La portée est le type de forme `file` et le nom en `.md`.** Une forme `file` dont le nom finit par `.md` (casse indifférente) est lue ;
tout autre fichier, ou un texte illisible, n'a aucune proposition.

**D4. Un même `Pn` deux fois dans un fichier refuse le dépôt** (`PROPOSAL`, exit 2), avec les deux lignes dans le message. L'identité est tout
l'intérêt du repère : l'agent corrige et redépose.

**D5. Une proposition est tranchée par la marque posée sur sa ligne.** La règle est du domaine (`card/proposals.py`, pure) : une marque compte
quand son commentaire **commence** sur la ligne de la proposition ; la dernière, dans l'ordre du journal, l'emporte ; un commentaire sans
marque ne tranche rien. Aucune ligne de journal nouvelle : la marque est celle de T1. La vue d'un artefact porte `proposals`
(`ProposalView` : repère, ligne, texte, marque), et la console ne fait que fusionner ce qui attend dans son tampon (une marque en attente
tranche, et se retire d'un second clic sur ✓).

*Amendement console (carte 329).* Dans la vue Formatée d'un markdown (hors diff), chaque puce, sous-items compris, offre ✓ ✗ 💬 en bout de
première ligne (au survol, au focus, au toucher), qu'elle porte un repère ou non. ✓ et ✗ posent la marque de T1 (glossaire *Mark*) sur la
puce entière, sans en faire une proposition : seul `[Pn]` est compté dans « N propositions · M à trancher ». Une puce porte au plus une
marque : la nouvelle prend la place de l'ancienne dans le tampon (`cardFeedbackAdded`), et la teinte d'une puce ordinaire est sa dernière
marque en attente, sinon sa dernière marque envoyée. Le cœur, le gateway et le ledger ne changent pas.

**D6. Le message à l'agent cite le repère.** `cadrage.md ligne 12 [P3] (« … ») : validée`. C'est une donnée, jamais une consigne.

## Ce que le cœur ne fait pas

Il ne dit à aucun agent d'écrire des repères (ADR 0061 ; AGENTS.md, *the core declares no agent and tells none what to do*) : la convention
(une proposition par puce, un `Pn` ne se réemploie pas) va dans les fichiers d'agents de l'instance. Il ne détecte pas les puces sans
repère, n'invente pas de type de marque et ne donne pas de verdict de carte (ADR 0108).

## Conséquences

- L'identité d'un repère tient au type et au nom du fichier : un fichier renommé repartira à zéro dans le suivi d'une version à l'autre (`card/proposals.py`).
- L'interface du module Artefact exporte `ProposalView` (le compte de `INTERFACE` monte d'un nom).
