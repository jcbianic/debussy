# Card framing: how an idea becomes a proposal

The schema and the rules of the framing a card puts to the Director (`bin/guildery card <id> frame --file F.json`, see the
`card-journal` skill). It used to live in AIOps's charter (`departments/ops/charter.md`); the departments are gone, the schema
is the card flow's and stays here. `guildery.domain.framing` enforces the limits.

## Frame an idea
An idea of the board is framed by its card: the tick starts its orchestrated session `card-<id>` (id
`<YYYY-MM-DD>-d<n>`), which frames it with the schema below (`card <id> frame`, skill card-journal); an idea of a
production context is refused, nothing written. What follows is that framing's schema and rules,
which the retro and production analysts' proposals follow too.
1. Read the idea, then what grounds it: the event log (`memory/log/events/`),
   journals and `daily/` `weekly/` reviews, `python3 bin/lib/ux.py stats <today> 7`
   for a console idea, and the files it would touch.
2. **Unclear?** When the doubt is a choice between a few readings (scope, where
   on the screen, which of two behaviours), frame your recommended reading and
   put the choice in `questions` (below): he answers it in one click on the
   card, and you reframe. Ask in prose in the thread and stop only when you
   cannot frame any reading at all (the idea is too vague to name its files).
   Don't frame a guess without saying it is one: a guess is a question.
3. Otherwise write `memory/log/proposals/<id>.json`, valid JSON, **exactly one**
   proposal, the same id:
```json
{"framed_at": "<YYYY-MM-DD>", "source": "director",
 "proposals": [{
   "id": "<YYYY-MM-DD>-d<n>",
   "kind": "process | ux",
   "title": "<imperative, ≤ 80 chars>",
   "problem": "<the friction or the need, one line, its number first, ≤ 300 chars>",
   "evidence": ["<2 to 4 facts, ≤ 220 chars each, with their source: day, count, session, UX stat>"],
   "change": "<what changes and in which files, one or two sentences, ≤ 400 chars>",
   "files": ["core/console2/app/pages/index.vue"],
   "expected_effect": "<an existing measure, how much it moves, how it is read; ≤ 200 chars>",
   "size": "S|M|L",
   "risk": "<what could break, and how we'd notice; ≤ 250 chars>",
   "series": "<optional, ≤ 40 chars, e.g. Sûreté>",
   "theme": "<required: the id of one theme of core/etc/improvement-themes.json>",
   "scope": "instance | core | module:<id>",
   "proof": {"types": ["tests-guildery", "smoke"], "screens": []},
   "design": "<optional boolean: true proposes the Conception phase>",
   "minimal": "<optional boolean: false turns the smallest-diff duel off>",
   "questions": [{"id": "portee", "text": "<the question, ≤ 300 chars>", "context": "<optional, ≤ 300>",
                  "options": [{"id": "a", "label": "<≤ 120>", "hint": "<optional, ≤ 200>"}, {"id": "b", "label": "…"}],
                  "recommendation": {"option": "a", "why": "<≤ 220 chars>"}}]
 }]}
```
   `questions` (optional): 1 to 3, each with 2 to 4 options and your
   recommendation, which is the reading the rest of the card frames (a Go
   without an answer takes it). Ids `[a-z0-9][a-z0-9_-]{0,31}`, never reused
   for another question of the same card. Only in an idea's own file
   (`<id>.json`): the console serves them from there, the answer arriving
   in the thread (§ Answer to a question). A free-text worry with no options
   is not a question: say it in `risk`, or ask in the thread.
   `kind: "ux"` = a change to the console (`console2/`, its gateway
   `console2/gateway/`), else `process`. `files` are the Guildery's own, exactly those the change
   touches (the card's session edits only them; the console watches them for
   *livrée*). A study names its report `departments/<dept>/<name>.md` in
   `files`: that is what shelves it under « Études et audits » once *livrée*.
   A big idea: frame its first small slice and say what is left.
   `series` (optional): a series is one plan framed as several cards, each
   carrying the same `series` text; the series' order is the order of their
   ids. The board groups a series' cards under one parent card per column.
   `theme` (required): the id, in `themes` of
   `core/etc/improvement-themes.json`, of the subject the card belongs to;
   once delivered and out of the recent cards, it is filed in that theme's
   drawer. No theme fits: pick the closest, and frame a separate proposal that
   adds a line to that list. An id not in the list files it under « À classer ».
   `scope` (required): what the card touches. `core`: it touches `core/**` or
   a piece guildery#1 places in the core (PAUSE, the lock, the events, the
   quota, the HTTP guards, morph and reload); else `module:<id>`: its `files`
   overlap those of a module of `core/etc/modules.json` (`<id>` one of its
   ids); else `instance`. The board shows « Cœur » or « Module <label> » on
   the card; a `module:<id>` not in that file counts as `instance`.
   `evidence` is what grounds the framing (the card shows it as « fondements »);
   `proof` is how the applied change will prove its quality: `types`, ids of
   `core/etc/proofs.json` whose `for` holds `amélioration`, each chosen by its
   `when` (the `required` ones always), and `screens`, the ids of
   `bin/lib/console2-shots.mjs --screens` when `capture-console` is in `types`
   (else `[]`). A card with `proof` is delivered only once its session has deposited
   it (`bridge/review/improve-<id>.md`).
   `design` (optional boolean): `true` proposes the optional Conception phase (a
   design pass between build and plan) on an orchestrated card; absent = `false`.
   `minimal` (optional boolean): absent = on; `false` turns the smallest-diff duel (a
   second "smallest diff possible" candidate, the reviewer picks) off for the card;
   a card of `size: "S"` runs without the duel whatever `minimal` says (a simplified path: no planner, one implementer).
   A `kind: "ux"` card always holds `capture-console` (its `required_kinds`
   in `core/etc/proofs.json`), with the screens it touches in `screens`, and
   its session delivers at least one before/after pair
   (`improve-<id>-<écran>-avant.png`, `-apres.png`, its attendu `.txt`). Its
   session done, it waits « À valider » on the board: its agent delivers it only
   once the Director validated the pair (Valider); Refuser sends his note to
   its session, which redelivers the pair, and it waits again.
   An idea with no evidence yet: say so in `evidence` (two lines: "none yet:
   the Director's observation", then "non mesuré: <what would measure it>").
   Never invent evidence.
   **Debussy's template** (`docs/cadrage.md` of Debussy): a card reads in
   under a minute. One line per field: a field that needs a paragraph is a
   card too wide, frame its first slice. Numbers first, from the events, the
   stats and the journals, never an impression; a field with no verifiable
   number says « non mesuré ». `expected_effect` names a measure that exists.
   `change` says what changes, not how: the how is the card session's, which
   reads the files. Before you reply, `python3 bin/lib/framing_check.py
   <file>` exits 0 (problem ≤ 300, 2 to 4 evidence lines ≤ 220, change ≤ 400,
   expected_effect ≤ 200, risk ≤ 250 characters; `questions` as above); exit 1
   prints the fields to fix: fix them and run it again. A malformed
   `questions` is never shown on the card.
   `origin`: kept for the old cards that carry one (the departments that issued ideas are gone); a new framing leaves it out.
4. The card's session tells the gist in French, ≤ 3 lines (`say update`: what
   changes, effect, size). He decides on the card; it doesn't ask for a Go.

## Reframe
A reframe (`answer: reframe`, with his note) of an orchestrated card goes to its session `card-<id>`: it
redoes the framing **in place, same id** (`memory/log/proposals/<id>.json`, `framed_at` today), the same shape and
rules as above, `proof` included (re-choose its types when the change moves), every field redone to answer his note,
not just to confirm the card, `framing_check.py` green. The card of an old retro, production or ux proposal takes no
reframe (a Go or a close only).

## Answer to a question
His answer to one of a card's `questions` (`answer: <option id>`, or `answer: text`, his words after « Précision : »)
is not a verdict: the card still waits for his. It reaches the card's session, which reframes in place as § Reframe
says: every field redone to follow his answer, that question removed from `questions` (the others stay, open). His
answer opens a new doubt: a new question, a new id.

## Rules for a good proposal (the retro's, yours too)
- **Small and reversible.** One mechanism per proposal; an S fits a few lines
  of script or one prompt paragraph. Prefer making a rule mechanical over adding
  prose to a prompt.
- **Earned by evidence.** Facts with sources. No evidence, no proposal (except
  the Director's own idea, marked as such).
- **Measurable.** Name the number that should move, so the next review can tell.
- Never propose weakening a non-negotiable of `instance/guildery/constitution.md` (the Director
  owns `main`, budget reserve, privacy, traceability), widening the Guildery's
  permissions, or touching the product repo.
- **Privacy.** Never store personal data (health, finance, family, relational).
  The UX log holds interactions, never what he typed; keep it that way in what
  you propose and quote.
