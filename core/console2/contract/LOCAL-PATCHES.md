# Écarts locaux au contrat vendu (Guildery)

`console2/contract/` est copié de `debussy@791c1b0` (« ne pas éditer ici »). Chaque écart local est listé ici, pour être proposé à Debussy
ou réappliqué lors d'un nouveau vendoring. Un fichier modifié le dit sur sa première ligne (« ÉCART LOCAL Guildery ») ; core/tests/test_console2_vendored.py
exige que cette liste et ces en-têtes concordent. Rien n'est écrit dans le dépôt de Debussy.

## 1. Verdict `later` (« Pas maintenant »), 2026-10-30, décision du Director

Fichier : `console2/contract/contract.ts` (première ligne, `VerdictKind`, `parseCommand` case `verdict`, `CommandKind`). Additif : aucune variante existante n'est modifiée.
Raison : la v1 de Guildery sait répondre « Pas maintenant » à une carte (`act("/api/proposal")` answer `later` : la carte reste à décider, « pas maintenant »,
elle ne sera pas reproposée avant d'expirer). Le contrat disait déjà évoluer par ajout de variantes de commande.
Limite : le contrat n'a aucun champ pour dire qu'une carte est « reportée » (`FramingView.status` : awaiting-verdict | validated | adjusting | rejected) :
la carte reste à `awaiting-verdict` ; le report se lit dans le fil de la carte (verdict), pas dans le snapshot.

```diff
-// Copié de debussy@791c1b0 (core/src/gateway/contract.ts), ne pas éditer ici.
+// Copié de debussy@791c1b0 (core/src/gateway/contract.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (verdict `later`, n° 1 ; fil de session, n° 2).
@@ export type VerdictKind
-export type VerdictKind = "validate" | "adjust" | "reject";
+// ÉCART LOCAL Guildery (à proposer à Debussy) : `later` (« Pas maintenant ») ajouté. La v1 de Guildery le sait ; voir LOCAL-PATCHES.md.
+export type VerdictKind = "validate" | "adjust" | "reject" | "later";
@@ parseCommand, case "verdict"
-      if (c.verdict !== "validate" && c.verdict !== "adjust" && c.verdict !== "reject") throw new ContractError("verdict manquant ou inconnu", "verdict");
+      // ÉCART LOCAL Guildery : `later` accepté (LOCAL-PATCHES.md).
+      if (c.verdict !== "validate" && c.verdict !== "adjust" && c.verdict !== "reject" && c.verdict !== "later") throw new ContractError("verdict manquant ou inconnu", "verdict");
@@ CommandKind
-export type CommandKind = Command["kind"];
+// ÉCART LOCAL Guildery : `later` est annoncé dans `capabilities` (le verdict « Pas maintenant » n'est pas un `kind` de commande, LOCAL-PATCHES.md).
+export type CommandKind = Command["kind"] | "later";
```

Côté Debussy, une cœur qui ne connaît pas `later` répond `unsupported` ; une console qui ne connaît pas la capacité `later` n'offre pas le bouton.

## 2. Le fil d'une session (`sessionThread`), 2026-10-31, idée du Director (proposition 2026-10-31-d15)

Fichier : `console2/contract/contract/sessions.ts` (première ligne, `SessionStepView`, `SessionThreadView`). Additif : aucun type existant n'est modifié.
Fichier : `console2/contract/contract.ts` (première ligne, l'import de `SessionThreadView`, `ConsoleGateway.sessionThread`). Membre optionnel, comme `session`.
Raison : la page d'une session de la console v2 ne montrait que début, fin et coût ; la v1 de Guildery lit déjà le transcript d'une session
(`/api/session?id=` de bin/console : `factory.transcript()` puis `factory.events(limit=200)`, omp et Claude Code). La passerelle sert
`GET /api/session/<id>/thread` = `{live, steps[{at?, kind, text}]}` pour une session exposée (sinon 404). Lecture seule : écrire à la session,
la mettre en pause ou l'arrêter reste hors du contrat (`session-pause`, `session-stop` ne sont pas servis).
Limite : ce n'est pas `conversations` (pas d'intervention ni de flux) ; `kind` reprend les mots de la v1 (`prompt`, `say`, `tool`, `result`, `error`).

```diff
@@ contract/sessions.ts, première ligne
-// Copié de debussy@791c1b0 (core/src/gateway/contract/sessions.ts), ne pas éditer ici.
+// Copié de debussy@791c1b0 (core/src/gateway/contract/sessions.ts), ne pas éditer ici. ÉCART LOCAL Guildery : voir LOCAL-PATCHES.md (n° 2, fil de session).
@@ contract/sessions.ts, après SessionDetailView
+// Écart local n° 2 (LOCAL-PATCHES.md, à proposer à Debussy) : le fil d'une session, en lecture seule (`GET /api/session/<id>/thread`).
+// Les dernières étapes de son transcript (200 au plus, les plus anciennes d'abord) ; `live` tant qu'elle tourne. Rien n'y écrit.
+export type SessionStepView = { at?: string; kind: "prompt" | "say" | "tool" | "result" | "error"; text: string };
+export type SessionThreadView = { live: boolean; steps: SessionStepView[] };
@@ contract.ts, import de contract/sessions.ts
-import type { SessionDetailView, SessionView } from "./contract/sessions.ts";
+import type { SessionDetailView, SessionThreadView, SessionView } from "./contract/sessions.ts";
@@ contract.ts, ConsoleGateway, après session?()
+  // Écart local n° 2 (LOCAL-PATCHES.md) : le fil d'une session (`GET /api/session/<id>/thread`) ; `undefined` quand elle est inconnue.
+  sessionThread?(id: string): Promise<SessionThreadView | undefined>;
```

Côté Debussy, un cœur qui ne sert pas la route répond 404 et une console qui n'a pas `sessionThread` ne montre pas le fil.

## 3. (retiré) `CardView.landing`, 2026-11-08

Le champ (bin/land en file ou en cours) a disparu avec bin/land : la carte livre elle-même (`card <id> delivered`, événement `land.ok`). Le numéro 3 reste réservé.

## 4. Le prototype d'une carte (`card-proto`, `CardDetailView.proto`), 2026-11-04, idée du Director (proposition 2026-11-04-d3)

Le groupe Cadrage de la fiche n'était que du texte : une carte UX recevait son Go sans qu'aucun écran soit visible. La passerelle sert
les images `bridge/review/improve-<id>-proto-<écran>.<ext>` de la carte (route `artifact`, sous la seule tâche de la carte), une par écran, la
légende étant le `.txt` du même nom ; la fiche les montre dans l'onglet « Prototype » du groupe Cadrage, qui n'existe que s'il y en a.
Additif : une fonctionnalité et un champ optionnel ; un cœur qui ne les sert pas les omet (ou nomme `card-proto` dans `unavailable`).

Fichier : `console2/contract/contract/features.ts` (première ligne, `FUTURE_FEATURES` : `card-proto`). Additif.
Fichier : `console2/contract/contract/detail.ts` (première ligne, `ProtoScreenView`, `ProtoView`, `CardDetailView.proto`). Additif.

```diff
@@ contract/features.ts, FUTURE_FEATURES, après card-postmortem
+  "card-proto",
@@ contract/detail.ts
+export type ProtoScreenView = { id: string; name: string; url: string; caption?: string; capturedAt: string };
+export type ProtoView = { screens: ProtoScreenView[] };
@@ CardDetailView, après visual
+  proto?: ProtoView;
```

## 5. Les livrables d'une carte (`card-deliverables`, `CardDetailView.deliverables`), 2026-11-04 (proposition 2026-11-04-d18)

Ce qu'une session improve-* dépose hors paires avant/après et prototype (captures, logs, .txt), sa note de preuve `improve-<id>.md` et le rapport
d'une étude (`instance/guildery/departments/<dept>/<nom>.md`) n'étaient qu'une ligne du Journal, sans moyen de les ouvrir. La passerelle les sert sous la route
`artifact` de la carte (le nom du fichier, `note` pour la note, `rapport` pour le rapport), en lecture seule : images et vidéos telles quelles,
.md, .txt, .log en texte brut (`text/plain`) ; ni PDF, ni SVG. La fiche les montre dans l'onglet « Livrables » du groupe Livraison, qui n'existe
que s'il y en a. Additif : une fonctionnalité et un champ optionnel ; un cœur qui ne les sert pas les omet (ou nomme `card-deliverables` dans `unavailable`).

Fichier : `console2/contract/contract/features.ts` (première ligne, `FUTURE_FEATURES` : `card-deliverables`). Additif.
Fichier : `console2/contract/contract/detail.ts` (première ligne, `DeliverableView`, `DeliverablesView`, `CardDetailView.deliverables`). Additif.

```diff
@@ contract/features.ts, FUTURE_FEATURES, après card-proto
+  "card-deliverables",
@@ contract/detail.ts
+export type DeliverableView = { id: string; name: string; kind: "image" | "video" | "text"; source: "session" | "note" | "report"; url: string; at: string };
+export type DeliverablesView = { files: DeliverableView[] };
@@ CardDetailView, après proto
+  deliverables?: DeliverablesView;
```

## 6. Le Go au choix et le mode d'exécution d'un board (`where`, `board-mode`), 2026-11-04, idée du Director (proposition 2026-11-04-d16)

Le moteur sait lancer une session improve-* dans le cloud de Claude Code (proposition 2026-10-22-d3), mais rien dans la console ne le
réglait ni ne le choisissait : 0 session cloud. Le board Auto-amélioration porte un mode (« Local seulement », « Cloud seulement », « Les
deux » avec un défaut), servi dans `Snapshot.contexts` (champ Guildery `where`, `contract-guildery/production.ts`) ; en « Les deux », la
barre de verdict offre un second Go vers l'autre lieu. Le levier `placement` du contrat (un lieu pour toute l'instance) ne dit ni le board,
ni « les deux », ni un défaut : il reste non servi. Additif : un champ optionnel du verdict et une variante de commande ; un cœur qui ne les
sert pas répond `invalid` (champ inconnu) ou `unsupported`, et une console sans `where` sur le contexte n'offre ni sélecteur ni second Go.

Fichier : `console2/contract/contract.ts` (première ligne, `Command` : `verdict.where`, `board-mode` ; `parseCommand` cases `verdict` et `board-mode`). Additif.

```diff
@@ Command
-  | { kind: "verdict"; task: string; verdict: VerdictKind; note?: string }
+  | { kind: "verdict"; task: string; verdict: VerdictKind; note?: string; where?: "local" | "cloud" }
+  | { kind: "board-mode"; context: string; mode: "local" | "cloud" | "both"; default?: "local" | "cloud" }
@@ parseCommand, case "verdict"
-      only(["kind", "task", "verdict", "note"]);
+      only(["kind", "task", "verdict", "note", "where"]);
+      if (c.where !== undefined && ((c.where !== "local" && c.where !== "cloud") || c.verdict !== "validate")) throw new ContractError("where : local ou cloud, avec un Go", "where");
@@ parseCommand, case "board-mode" (nouveau)
+    case "board-mode": { … context non vide, mode local | cloud | both, default local | cloud facultatif … }
```

## 7. Le périmètre qu'un builder attend qu'on valide (`CardView.scopeWait`), 2026-11-05
Une carte d'un contexte de production dont le builder a fini sa session sur `AWAITING-VERDICT: .scopes/scope-<branche>.md` (règle du builder de l'instance, étape 3) attend le verdict du Directeur sur ce périmètre avant tout code : la carte est « À valider » (`validation`) et porte `scopeWait`, la session, l'heure de sa fin et son texte (intention, critères, questions, 6000 caractères au plus). Valider, Renvoyer (avec une note) et Rejeter sont les verdicts `validate`, `adjust` et `reject` de cette étape : ils écrivent un message au gouverneur qui reprend la session du builder avec `approved`, `changes: <note>` ou `rejected`.

```diff
@@ contract/card.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 7, `scopeWait`).
@@ CardView, après landing
+  scopeWait?: { session: string; since: string; text: string };
```

## 8. Le mode des cartes d'un board (une commande de réglage), 2026-11-05, RETIRÉ le 2026-11-06

Retiré : toute carte neuve est orchestrée (Director, 2026-11-06), la console ne choisit plus de mode. La variante de commande qui réglait le mode des cartes d'un board,
son case de `parseCommand` et le champ Guildery du contexte (`ProductionContextView`) n'existent plus ; la commande reçue répond « commande inconnue » (`unsupported` côté cœur).
Le numéro reste réservé : les autres écarts gardent le leur.

## 9. Les échanges d'une carte orchestrée (`card-exchanges`, `CardDetailView.exchanges`), 2026-11-05 (lot 5 des cartes orchestrées)

Une carte orchestrée parle au Director par son journal (`memory/log/cards/<id>.jsonl` : avancement, plan, cadrage déposé et ses questions,
questions à options, demandes de validation, preuves, réponses, phases), qu'aucun onglet ne montrait. La passerelle le lit en lecture seule
(`CardJournal`) et le sert en `exchanges`, une entrée par ligne, dans l'ordre du fichier ; la fiche l'affiche dans l'onglet « Échanges », qui
n'existe que pour une carte dont le journal est en mode orchestrated. Additif : une fonctionnalité et un champ optionnel ; un cœur qui ne les
sert pas les omet (ou nomme `card-exchanges` dans `unavailable`).

Fichier : `console2/contract/contract/features.ts` (première ligne, `FUTURE_FEATURES` : `card-exchanges`). Additif.
Fichier : `console2/contract/contract/detail.ts` (première ligne, `Exchange*View`, `ExchangesView`, `CardDetailView.exchanges`). Additif.

```diff
@@ contract/features.ts, FUTURE_FEATURES, après card-deliverables
+  "card-exchanges",
@@ contract/detail.ts
+export type ExchangeOptionView = { id: string; label: string };
+export type ExchangeAnswerView = { verdict?: "go" | "later" | "reframe" | "close" | "validate" | "refuse"; question?: string; optionId?: string; text?: string; at: string };
+export type ExchangeAskView = { id: string; text: string; context?: string; options: ExchangeOptionView[]; recommendation?: { optionId: string; why: string }; validate: boolean; status: "open" | "answered"; answer?: ExchangeAnswerView };
+export type ExchangeProofView = { name: string; url: string; kind: "image" | "video" | "text"; note: boolean; caption?: string };
+export type ExchangeView = { id: string; at: string; from: "orchestrator" | "director" | "engine"; kind: "armed" | "say" | "frame" | "ask" | "answer" | "phase" | "proof" | "build" | "ready" | "blocked"; say?: "update" | "plan" | "cadrage"; text?: string; title?: string; asks?: ExchangeAskView[]; ask?: ExchangeAskView; answer?: ExchangeAnswerView; label?: string; proof?: ExchangeProofView };
+export type ExchangesView = { phase?: string; awaiting: boolean; validating: boolean; ready: boolean; blocked?: string; openQuestions: string[]; entries: ExchangeView[] };
@@ CardDetailView, après deliverables
+  exchanges?: ExchangesView;
```

Amendement, 2026-11-05 (SUP-6, la note d'un superviseur) : le journal gagne l'expéditeur `taskmaster` et le genre `note` (un avis d'un superviseur de
carte, task-master ou Board Master : `text`, `topic` flag|diagnosis|act|escalated, `by` qui la signe). La passerelle la sert comme une entrée de plus,
avec `topic` et `by` ; elle ne change ni `awaiting`, ni `openQuestions`, ni `ready`. Additif : deux valeurs d'union et deux champs optionnels ; un cœur
qui n'écrit pas de note ne les sert jamais, une console qui ne les connaît pas montre la ligne comme un échange ordinaire.

```diff
@@ contract/detail.ts, ExchangeView
-  from: "orchestrator" | "director" | "engine";
-  kind: "armed" | "say" | "frame" | "ask" | "answer" | "phase" | "proof" | "build" | "ready" | "blocked";
+  from: "orchestrator" | "director" | "engine" | "taskmaster";
+  kind: "armed" | "say" | "frame" | "ask" | "answer" | "phase" | "proof" | "build" | "ready" | "blocked" | "note";
@@ contract/detail.ts, ExchangeView, après proof
+  topic?: "flag" | "diagnosis" | "act" | "escalated";
+  by?: string;
```

## 10. Une carte orchestrée sur le board (`CardView.orchestrated`), et `message` servi pour elle seule, 2026-11-05 (lot 5 des cartes orchestrées)

Le board et la fiche ne savaient pas qu'une carte est orchestrée : ni son mode, ni la phase de son journal, ni pourquoi elle attend. `CardView.orchestrated` (absent
pour une carte classique) porte `phase` (la dernière `phase` du journal), `why` et `who` (ce que le moteur dit de son état, `ProposalFlow._orch_why`), `awaiting` (le
Director est attendu : question ouverte, cadrage à trancher) et `validating` (une demande de validation est ouverte), `agents` : sous-agents actifs du run card-<id> en cours (absent sinon), lus au recalcul du snapshot. L'étape d'une carte orchestrée est celle du moteur
(`Card.step`) ; son journal `ready` la range à « En livraison ». Additif : un champ optionnel. La commande `message` (déjà dans le contrat vendu) est annoncée
dans `Snapshot.capabilities` ; la passerelle la refuse en 409 sur une carte classique, et la console ne l'offre que pour une carte qui sert `exchanges`.

Fichier : `console2/contract/contract/card.ts` (première ligne, `CardView.orchestrated`). Additif : aucun champ existant n'est modifié.

```diff
@@ contract/card.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 10, `orchestrated`).
@@ CardView, après scopeWait
+  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number };
```

## 11. Le mode d'une carte choisi par idée (un champ de `problem`), 2026-11-05, RETIRÉ le 2026-11-06

Retiré avec le n° 8 : toute carte neuve est orchestrée (Director, 2026-11-06). La commande `problem` n'a plus ce champ ; envoyé, il est refusé comme tout champ
inconnu (`invalid`). Le numéro reste réservé.

## 12. La phase Conception dans les échanges (`ExchangeAskView.topic`, `ExchangeProofView.topic`), 2026-11-05 (proposition 2026-11-05-d3)

Une carte orchestrée peut ouvrir une phase « Conception » optionnelle : des questions de conception (`card ask --topic conception`) et des écrans de proto déposés
(`bridge/review/improve-<id>-proto-<écran>.<ext>`). Pour que la console les sépare d'Échanges, la passerelle marque `topic: "conception"` sur la `ExchangeAskView` d'une
`ask` qui porte ce sujet, et sur la `ExchangeProofView` d'une `proof` dont le fichier est un écran de proto (`card_log.is_design_file`, une seule règle, celle du cœur).
Additif : un champ optionnel sur deux types ; absent, la ligne est un échange ordinaire. Un cœur qui ne le sert pas l'omet, la console retombe sur Échanges.

Fichier : `console2/contract/contract/detail.ts` (`ExchangeAskView`, `ExchangeProofView`). Aucun champ existant n'est modifié.

```diff
@@ contract/detail.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 12, `topic`).
@@ contract/detail.ts, ExchangeAskView, après answer
+  topic?: "conception";
@@ contract/detail.ts, ExchangeProofView, après caption
+  topic?: "conception"
```

## 13. Les réponses d'une carte orchestrée en un lot (`answers`), 2026-11-05

Une carte orchestrée peut poser plusieurs questions ouvertes à la fois ; `answer` n'en prend qu'une, et chaque réponse relançait le moteur. La
commande `answers` porte les réponses du Director en un lot (une option, un texte, ou les deux, par question ; 10 au plus, une seule par
question) : la console les garde en brouillon et les envoie d'un clic (« Envoyer les N réponses »). Additif : une variante de commande ; un cœur
qui ne la sert pas répond `unsupported`, et la console n'offre le bouton que si `capabilities` contient `answers`.

Fichier : `console2/contract/contract.ts` (première ligne, `AnswerInput`, `MAX_ANSWERS`, `Command` : `answers` ; `parseCommand` case `answers`). Additif.

```diff
@@ après DiffCommentInput
+export type AnswerInput = { question: string; optionId?: string; text?: string };
@@ MAX_COMMENTS
+export const MAX_ANSWERS = 10;
@@ Command, après answer
+  | { kind: "answers"; task: string; answers: AnswerInput[] }
@@ parseCommand, case "answers" (nouveau)
+    case "answers": { … liste de 1 à MAX_ANSWERS éléments, une question par élément (identifiant, une seule fois), option et/ou texte … }

## 14. Une carte retenue par la taille du pool (`CardView.blocked.pool`), 2026-11-05

Fichier : `console2/contract/contract/card.ts` (en-tête, `CardView.blocked`). Additif : un champ facultatif de plus.
Raison : une carte d'auto-amélioration sans session (Go donné, cadrage d'une carte orchestrée) alors que le pool d'auto-amélioration est plein n'est pas « calée » : elle attend
une place. `blocked.reason` le dit (« en attente d'une place : pool d'auto-amélioration plein (3/3) ») ; `blocked.pool` (`running` / `max`, le compte du motif) fait offrir,
sur la fiche, le geste qui règle le nombre de places (`pool-set`, `contract-guildery/switches.ts`). Dérivé des faits (pid vivants de runtime/pool/improve/, chantiers en cours),
jamais du journal d'erreurs.

```diff
@@ CardView, blocked
-  blocked?: { kind: "delivery" | "framing"; reason: string; at: string };
+  blocked?: { kind: "delivery" | "framing"; reason: string; at: string; pool?: { running: number; max: number } };
```

## 15. La page d'où part une idée Self (`problem.screen`), 2026-11-05

La modale « Nouvelle tâche » envoie la page que le Directeur regarde, pour que l'orchestrateur sache ce que « cette page » désigne. La commande `problem` gagne `screen?` : un chemin sans espace, 200 caractères au plus ; n'est servi que pour le board self (pas de `context` de production) : sinon `invalid`, champ `screen`. Côté gateway : `parse_problem` l'accepte, `ProposalFlow.idea(..., screen=)` l'écrit sur la ligne `armed` d'une carte orchestrée.

Fichier : `console2/contract/contract.ts`

```diff
@@ contract/contract.ts, Command
-  | { kind: "problem"; description: string; context?: string }
+  | { kind: "problem"; description: string; context?: string; screen?: string }
```

## 16. Une carte orchestrée qui attend le Director (`CardView.waitingDirector`), 2026-11-05 (SUP-5)

Une carte orchestrée dont le journal attend le Director (un cadrage à trancher, une question, une demande de validation) porte `waitingDirector` : `since`
(quand l'item le plus ancien s'est ouvert, l'`at` de sa ligne du journal), `item` (`verdict` pour le cadrage, sinon l'id de la question), `gesture` (`go`,
`answer` ou `validate` : ce que le Director a à faire), `cta` (la phrase qui le dit : la note `flag` d'un superviseur postérieure à `since`, sinon un texte
tiré de la question et de sa recommandation) et `overdue` (vrai quand la carte attend depuis `SUP_WAIT_MIN` alors que le Director était présent à la console
après la question). La passerelle le tire du scan du superviseur (`guildery.service.supervision.Supervision.scan`, classes `awaiting-director` et
`director-overdue`) : la console et le superviseur disent la même chose. L'âge de l'attente n'est pas servi (il changerait la rev chaque minute) : la console
le calcule de `since`. Le bouton qui en naît ne fait que mener au geste (l'onglet Échanges, la barre de verdict) : rien n'est relancé ni répondu à sa place.
Additif : un champ optionnel ; absent, la carte n'attend rien du Director (ou le cœur ne le sert pas).

Fichier : `console2/contract/contract/card.ts` (première ligne, `CardView.waitingDirector`). Aucun champ existant n'est modifié.

```diff
@@ contract/card.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 16, `waitingDirector`).
@@ CardView, après orchestrated
+  waitingDirector?: { since: string; item: string; gesture: "answer" | "go" | "validate"; cta: string; overdue?: true };
```

## 17. Le Mode présence d'un board (`board-focus`, `ProductionContextView.focus` / `held`, `CardView.orchestrated.held`), 2026-11-06

Fichier : `console2/contract/contract.ts` (première ligne, `Command` : `board-focus` ; `parseCommand` case `board-focus`). Additif : une variante de commande ; un cœur qui ne la sert pas répond `unsupported`.
Raison : quand le Director est présent, il ne veut pas qu'un Go donné lance une nouvelle exécution : les Go attendent (le cadrage et les validations passent, les chantiers déjà Go finissent). Le réglage est `card_focus` de `operating/workers.json` ; le board Auto-amélioration le porte dans son en-tête (champs Guildery `focus` et `held` du contexte, `contract-guildery/production.ts`).

```diff
@@ Command, après board-mode
+  | { kind: "board-focus"; context: string; focus: boolean }
@@ parseCommand, case "board-focus" (nouveau)
+    case "board-focus": { … context non vide, focus booléen … }
```

Fichier : `console2/contract/contract/card.ts` (`CardView.orchestrated`). Additif : un champ optionnel. `held: true` quand le Go de la carte attend l'extinction du Mode présence : la carte attend exprès, ce n'est ni un arrêt ni une calée.
`orchestrated.why` en dit la raison (« Go en réserve : Mode présence »), la carte n'a pas de `blocked` (pas de « Relancer »), la console l'affiche « en attente » en style neutre.

```diff
@@ CardView, orchestrated
-  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number };
+  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number; held?: true };
```

## 18. La chronologie d'une carte orchestrée (`CardDetailView.timeline`), 2026-11-06 (proposition 2026-11-05-d23)

Le journal d'une carte orchestrée n'avait aucune durée. La passerelle lit le journal (`exchanges.thread_of`), les runs `card-<id>`, les événements `land.*` d'`improve-<id>` et les
sous-agents (nœuds d'agent de `dag.dag_view`), les passe au lecteur pur `guildery.domain.card_time.timeline`, et sert le résultat en `CardDetailView.timeline` : la carte et chacune de
ses phases (cadrage, conception, plan, implémentation, revue, preuves, validation, livraison, « autre » pour un journal ancien) coupées en trois temps (`workSec`, `waitSec` =
l'attente du Director, `systemSec`), leur coût, les essais de livraison, les attentes, les sous-agents et les signaux de friction. Additif : un champ optionnel et ses types ; absent
pour une carte classique ou sans journal armé, un cœur qui ne le sert pas l'omet et la console retombe sur le journal d'avant.

Fichier : `console2/contract/contract/detail.ts` (première ligne, `Timeline*View`, `CardDetailView.timeline`). Aucun champ existant n'est modifié.

```diff
@@ contract/detail.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 18, `timeline`).
@@ contract/detail.ts, avant CardStepView
+export type TimelineSignalKind = "refused" | "held" | "resume" | "long_wait" | "free_text";
+export type TimelineSignalView = { kind; at; label; seconds? };  TimelineWaitView, TimelineAgentView, TimelineAttemptView, TimelineCheckView, TimelineRunView
+export type TimelinePhaseView = { label; start; end; open; durationSec; workSec; waitSec; systemSec; costUsd?; raw; actors; agents; lands; checks; waits; signals };
+export type TimelineView = { start; end; live; totalSec; workSec; waitSec; systemSec; costUsd?; heldSec; friction: { kind; count }[]; frictionCount; phases; signals; runs };
@@ CardDetailView, après exchanges
+  timeline?: TimelineView;
```

## 19. Le temps et le coût cumulés d'une carte (`CardView.total`), 2026-11-06 (proposition 2026-11-06-d12)

La tuile d'une carte ne disait ni depuis quand elle vit ni ce qu'elle a coûté : il fallait ouvrir la fiche. La passerelle les tire de ce qu'elle lit déjà. `since` : le dépôt de l'idée (le `since`
de la carte du board, pas l'entrée dans l'étape courante) ; `until` : la livraison (`done_at`), pour une carte livrée seulement ; `costUsd` : la somme des coûts connus des runs de la carte
(`improve-<id>`, `card-<id>` et les sessions du fil `proposal-<id>`), une reprise de session comptée une fois (`guildery.domain.card_time`) ; absent quand aucun run n'a de coût connu (jamais 0).
Rien de l'horloge n'y entre : le snapshot reste stable, la console calcule la durée de `since` à `until` ou à maintenant. Additif : un champ optionnel ; absent, la tuile n'affiche rien de plus.

Fichier : `console2/contract/contract/card.ts` (première ligne, `CardView.total`). Aucun champ existant n'est modifié.

```diff
@@ contract/card.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 19, `total`).
@@ CardView, après waitingDirector
+  total?: { since: string; until?: string; costUsd?: number };
```

## 20. La parenté d'une carte orchestrée (`CardView.orchestrated.parent` / `children`), 2026-11-06

Une carte découpée en sous-cartes n'avait, au board, aucun lien avec elles : on ne voyait pas de quelle carte venait une sous-carte. La passerelle les lit du journal qu'elle lit déjà
(`guildery.domain.card_log.Journal`) : `parent` : la carte mère, lue de la ligne `armed` de la sous-carte ; `children` : les sous-cartes d'une mère, des lignes `child` de son journal, dans
l'ordre du découpage. Chacun est absent quand il est vide (une carte non découpée n'a ni l'un ni l'autre) ; l'empreinte `rev` les suit d'elle-même. Additif : deux champs optionnels
dans le type `orchestrated`, qu'un cœur qui ne les sert pas omet.

Fichier : `console2/contract/contract/card.ts` (première ligne, `CardView.orchestrated`). Aucun champ existant n'est modifié.

```diff
@@ contract/card.ts, première ligne
+ ÉCART LOCAL Guildery : … (n° 20, `orchestrated.parent`/`children`).
@@ CardView, orchestrated
-  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number; held?: true };
+  orchestrated?: { phase?: string; why: string; who: string; awaiting?: true; validating?: true; agents?: number; held?: true; parent?: string; children?: string[] };
```

## 21. Le vocabulaire de livraison (`CardJournalKind`, `DiffView.source`, phase `livraison`), 2026-11-08

Le mot « atterrissage » / `landing` / `landed` quitte la console : la carte est livrée (`card <id> delivered`, événement `card.delivered`). Trois endroits du contrat vendu portaient l'ancien mot et
sont Guildery : `CardJournalKind` (le genre d'une ligne du journal de la fiche) `"landing"` devient `"delivery"` ; `DiffView.source` `"landed"` devient `"delivered"` ; le commentaire de
`TimelinePhaseView.label` et de `Edge` nomme la phase `livraison` (le moteur écrit `livraison` ; l'ancien label `atterrissage` des journaux existants se lit comme elle). Le reste de
l'amont (commentaires génériques de `card.ts`, noms d'événements amont `landing.succeeded`) est laissé tel quel. Le résultat « landed » du créneau d'un superviseur (`outcome`) est une valeur
stockée : inchangé.

Fichiers : `console2/contract/contract/detail.ts` (trois lignes).

```diff
@@ contract/detail.ts
-export type CardJournalKind = "framing" | "verdict" | "build" | "review" | "landing" | "session" | ...
+export type CardJournalKind = "framing" | "verdict" | "build" | "review" | "delivery" | "session" | ...
-  source: "branch" | "landed";
+  source: "branch" | "delivered";
```
