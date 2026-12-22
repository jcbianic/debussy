# ADR 0047 — La carte propre : une session de carte n'écrit que sur sa carte

**Statut** : proposé (2026-11-11), en attente de la relecture du Directeur. Vient de la carte 64 « Permissions d'un agent limitées à son
affectation ». Précise l'ADR 0018 (l'identité est déclarée, jamais prouvée) pour les verbes d'écriture de la brique Card, et s'appuie
sur l'ADR 0042 (l'orchestrateur de carte est une affectation dont l'owner est `card:<n>`).

## Le problème

L'orchestrateur de la carte N doit lire tout le board et n'écrire que sur la carte N. Le fichier de l'agent ne parle que d'outils et de
motifs de commande (`Bash(debussy card state *)`), jamais de la carte que vise `--id` : le motif vaut pour toute carte, et une erreur
(la mauvaise carte) passe.

## Les décisions

**D1. La règle est dans la brique Card, dérivée de l'owner.** Une session dont `Cards.home` est une carte `m` n'écrit que sur `m`
(`model.own_card`) ; sinon `refused`, `NOT_YOURS`, exit 3, un `why` qui dit la carte propre et la carte visée. `home` remonte déjà les
owners (sous-sessions, affectation, `card:<n>`), donc l'orchestrateur et ses délégués (`--owner card:m`) sont bornés sans rien
déclarer. Card seule peut dire « cette session est d'une carte » : Session et Agent ne la nomment pas (ADR 0016). Seuls les appelants
`session` sont bornés ; le Directeur, le moteur (balayage, routines) et une session que le registre ne connaît pas (aucune carte)
passent. Seule la session de l'appelant peut être inconnue : une chaîne cassée plus haut (un owner disparu, une affectation inconnue)
fait échouer le verbe (`NOT_FOUND`) au lieu d'ouvrir la garde en silence. Le délégué d'un agent (une affectation dont l'owner est une
affectation) est borné comme son orchestrateur : `home` suit toute la chaîne d'affectations.

**D2. Une garde contre l'erreur, jamais une frontière.** L'appelant est déclaré (`DEBUSSY_SESSION_ID`), jamais prouvé (ADR 0018) : une
session qui veut sortir de sa carte le peut. Le refus et le glossaire le disent ; la garde évite l'erreur de carte.

**D3. Aucun effet sur la version de l'agent.** La règle ne s'écrit ni dans `agents/<id>.toml` ni dans le poste : `model.VERSIONED` et le
`fingerprint` ne bougent pas, et la règle vaut aussitôt pour les orchestrateurs déjà nés (aucune migration). Si le Directeur voulait un
jour dire la portée dans le fichier, ce serait un champ **hors** `VERSIONED`, comme le modèle et l'effort : un amendement de l'ADR 0042 D2.

**D4. Les verbes gardés, et ce qui reste libre.** Gardés, en tête du verbe public et avant le verrou (`home` lit le registre des
sessions) : `set_state`, `set_type`, `archive`, `unarchive`, `deposit_set` (donc `deposit`), `decide`, `write`, `answer`, `comment`,
`tell`, `relaunch`, `progress`. `demand` n'est pas gardé : il est déjà au Directeur seul (`DIRECTOR_ONLY`). Libres : les lectures ; `create`, `arm` et les routines (créer une carte n'est pas écrire sur une
autre ; à resserrer plus tard si le Directeur le veut) ; les écritures que fait la brique elle-même chez d'autres cartes quand l'une
change d'état (la file d'attente, l'étage). `card tell` vers une autre carte est refusé : la coordination passe par le Directeur ou par
le master. *Exception (ADR 0109, D1)* : `tell`, sans `--line`, passe entre une carte mère et ses sous-cartes, dans les deux sens, jamais
entre sœurs ; aucun autre verbe n'en profite. Un refus n'écrit rien au journal de la carte visée : l'`exit 3` de l'appelant suffit.

**D5. Hors de la règle.** `session create --owner`, `board`, `instance` (leurs motifs d'outils, dans le fichier de l'agent, hors
du core) ; les masters (board, instance, stage master), dont `home` n'est pas une carte.

**D6. `home` ne plante plus sur un owner qu'il ne lit pas.** Sa remontée s'arrêtait sur une liste de genres connus ; une session posée
directement sous `instance:<id>` faisait `not_found` et aurait bloqué un master. Elle ne remonte plus que d'une session à
l'autre (un owner de session n'a pas de `:`) et s'arrête sur tout le reste, sans nommer aucune brique.

## Amendement (carte 641) : deux cartes liées se parlent

`tell`, sans `--line`, passe aussi entre deux cartes **directement** liées par `card block` (ADR 0124, D5), dans les deux sens, même une fois
le blocage levé, et entre sœurs quand elles sont liées. Ni un voisin de voisin, ni un lien retiré, ni un autre verbe.

## Amendement (carte 642) : la mère pose le lien de ses sous-cartes

`card parent` écrit la fiche et le journal de la fille. Il passe au handler de la fille, et aussi à celui de la mère actuelle et de la mère
visée (ADR 0125, D2). Aucun autre verbe ne passe de la mère à la fille, `tell` excepté.
