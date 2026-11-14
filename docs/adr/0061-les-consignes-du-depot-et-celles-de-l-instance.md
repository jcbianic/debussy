# ADR 0061 — Les consignes : le dépôt garde son contrat, l'instance qui le développe garde sa façon de faire

**Statut** : accepté (2026-11-14, le Directeur : « ok avec tes reco »).

## Le contexte

`AGENTS.md`, à la racine du dépôt, mêle deux choses : le **contrat du code** (la carte du dépôt, les règles que tient un test, un lint
ou un contrat d'import, la commande qui vérifie tout) et une **façon de travailler** (d'où partir, comment nommer et empiler les
branches, la langue d'une pull request, quand tester et par où, qui pose un tag). Le développement de Debussy passe désormais par une
instance, conservatorium, dont Debussy est le Product (ADR 0015, amendement du 2026-11-14) : c'est elle qui crée les branches, commite,
ouvre les pull requests et, sur décision du Directeur, pose les nightlies. Le Directeur veut que cette façon de faire vive chez elle,
pour qu'elle en garde la main et reparte de zéro plutôt que d'hériter de ce que le dépôt a accumulé.

Une contrainte technique tranche la forme : Claude Code charge le `CLAUDE.md` (et ce qu'il importe, ici `AGENTS.md`) du dossier où une
session travaille. Toute session dans un clone de Debussy lit donc ce que le dépôt garde, que l'instance le veuille ou non. Ajouter les
consignes de l'instance à côté ne suffit pas : il faut amincir le fichier du dépôt.

## Les décisions

**D1. Le dépôt garde ce que toute contribution doit respecter, quelle que soit l'instance qui la fait.** La carte du dépôt, les règles
et ce qui tient chacune (`test_…`, un lint, un contrat ; « la revue » quand rien ne peut), la vérification avant de pousser
(`debussy test`), où est le design (glossaire, ADR), et une ligne : les pull requests visent `next`. La CI tient ce contrat de toute
façon ; le dire évite qu'on le découvre en échouant.

**D2. L'instance qui développe Debussy garde sa façon de faire**, dans son dépôt à elle : les fichiers de ses agents (le Board Master
du board de Debussy, ses orchestrateurs, ses stage masters), le `[[test]]` de ce board, et un guide qu'ils citent. Y vivent : partir de
`next`, nommer une branche et empiler une série de pull requests, la taille d'une pull request, la langue de son titre et de son corps,
tester sobrement (la file des commandes longues, le test ciblé d'abord), quand le Directeur pose une nightly et comment (le commit de
version, le tag), comment publier une version (C3 de l'ADR 0015).

**D3. L'écart entre les deux se relève, il ne se recopie pas.** Une routine du board de Debussy (ADR 0041) relit le contrat du dépôt
et les consignes de l'instance, et dit au Directeur ce qui se contredit ou ce que le dépôt exige sans que l'instance le dise. Le
Directeur tranche : changer la consigne de l'instance, ou proposer au dépôt de changer son contrat par une pull request.

**D4. Une autre instance ne contribue pas au dépôt par ses consignes, mais par une issue.** Elle dépose une demande sur le dépôt de
Debussy ; conservatorium l'arme en carte (ADR 0029) et la traite selon sa façon de faire. Une instance qui voudrait contribuer du code
n'a besoin que du contrat (D1).

## Options écartées

- **Tout garder dans le dépôt** : la façon de faire de conservatorium deviendrait celle de quiconque clone Debussy, et la changer
  demanderait une pull request sur le Product pour une affaire d'instance.
- **Tout déplacer dans l'instance** : un contributeur hors de conservatorium ne saurait plus ce que la CI va refuser, et le contrat
  s'écarterait des tests qui le tiennent.
- **Recopier le contrat dans les fichiers des agents** : deux vérités à garder en phase à la main ; la routine relève l'écart à la
  place (D3).
