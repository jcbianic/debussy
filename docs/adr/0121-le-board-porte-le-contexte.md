# ADR 0121 — Le board porte le contexte : un guide et les consignes de chaque membre

**Statut** : proposé (2026-12-12), carte 467 de l'instance medicis. Architecte : Farrenc. Construit en trois étapes de code (T1, T2, T3) ;
T0 est faite sur l'instance, sans code. Cet ADR est écrit avec T1.1 ; les décisions qui touchent T2 et T3 sont posées ici et se livrent plus tard.

## Le problème

Un agent recruté par deux boards emporte le contexte de l'un dans l'autre : ses instructions parlent du dépôt d'un produit, ses documents gardés
sont ceux d'un produit, la mémoire de la racine est commune, et l'apprentissage (ADR 0042 D8) réécrit ses instructions pour tous. Ajouter un produit
au Directeur oblige alors à toucher les agents des autres.

## Les décisions

**D1. Le board déclare un guide.** `[board] guide = "guides/<board>.md"` : un chemin relatif à l'instance, sans `..`, d'un fichier `.md`.
Il porte ce qui est du board et d'aucun agent (son dépôt, sa branche par défaut, sa règle de test). Le contrat du code reste dans le dépôt.

**D2. Le board déclare les consignes de chaque membre.** `[team.<agent>] instructions = """…"""`, une table par agent de l'équipe
(`Definition.team()` : les titulaires de postes et les recrues). Un agent hors de l'équipe est refusé, et toute autre clé aussi (`owns` compris tant que
D3 n'est pas livrée). Un board `model = "poste"` n'a ni guide ni équipe.

**D3. (T2) Le gardien d'un document est le couple (board, agent).** `owns` quitte le fichier de l'agent et passe dans `[team.<agent>]` ; `repo:` désigne
le dépôt par défaut du board. L'ancienne forme est refusée, une note dit où la corriger.

**D4. (T1.3) La conversation d'un board a son dossier.** Le clone du board quand il y en a un, sinon `<runtime>/boards/<id>/`. Jamais la racine de l'instance pour la conversation avec une recrue (le steward du board, lui, naît à la racine : il écrit les fichiers de l'instance).
`Boards.workdir` ne change pas : les boards `poste` et le board `self` travaillent à dessein sur les fichiers de l'instance.

**D5. (T3) Une leçon apprise s'écrit à l'étage où elle vaut :** le rôle (tous les boards) ou l'équipe du board. Le brief d'apprentissage dit le board de
chaque affectation. D5 dit « équipe », pas « board », car la garde `ABOVE_SESSION` interdit ce mot dans le paquet Agent.

**D6. (T3) `board check` signale la contamination.** Un agent recruté par deux boards dont les instructions nomment le dépôt de l'un d'eux fait
signaler une alerte (exit 0), calculée sur les boards enregistrés : `check --file` ne connaît pas l'id du board.

## Décisions de construction (D-a à D-i)

- **D-a.** Le guide va dans le prompt système (`Kit.instructions`, recalculé à chaque lancement), pas dans le brief, figé à la naissance de l'affectation.
  Un guide modifié atteint la prochaine session neuve, pas une session reprise.
- **D-b.** Le port d'Agent est un texte : `guidance(root, agent) -> str`. Agent ne lit ni guide ni board, il joint ce texte à ses instructions.
  Le port est un paramètre de `agent.wire` et n'ajoute aucun nom exporté : le pin d'Agent ne bouge pas. Celui de Board prend un verbe, `Boards.guidance`.
- **D-c.** D4 se réduit au dossier de la conversation de board (voir D4).
- **D-d.** Aucun plafond de taille du guide dans le code : c'est une règle de l'instance, que tient la revue.
- **D-e.** Un guide absent est refusé par `board check` (exit 2). Au lancement, un guide illisible est omis et le run part quand même ;
  `Boards.guidance` rend alors les consignes du membre seules. Le fichier se lit hors verrou.
- **D-f.** D6 se calcule sur les boards enregistrés (voir D6).
- **D-g.** D5 dit « équipe » (voir D5) : `members(root)` donne la clé de l'équipe, `places` son nom.
- **D-h.** En T2, Documents reçoit le propriétaire `board:<id>` comme une clé opaque, à côté de l'agent : on ne compose aucune clé à relire (carte 58).
- **D-i.** Les tests du core ne nomment aucune instance : les boards s'appellent `alpha` et `beta`, les dépôts `acme/a` et `acme/b`.

## Les pins

- **Board** : +1 verbe, `Boards.guidance` (T1.1). `build.board_guidance` l'appelle à chaque lancement (T1.2).
- **Agent** : aucun nouveau nom en T1 (D-b). T2 change la signature de Documents (D-h) ; le pin se lève alors par un ADR.

## Ce que cette décision ne fait pas

Pas de `CLAUDE_CONFIG_DIR` par board (le login, les transcripts et le quota restent communs), pas de cloisonnement du ledger, de la file, des hooks, des
skills ni des MCP : ils sont partagés à dessein. Pas de `Learning(board=)` avant un second besoin. Une session née avant T1 garde son ancien contexte
jusqu'à sa relève (`--resume` ne réapplique pas le prompt).
