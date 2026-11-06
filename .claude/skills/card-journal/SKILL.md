---
name: card-journal
description: How an orchestrated card's session writes and reads its journal with `<GUILDERY_HOME>/bin/guildery card <id> <verb>`: verbs, arguments, exit codes, framing schema, proof names. Use before any card command.
---

# The card journal, for the orchestrator

An orchestrated card talks to the Director through one journal, `memory/log/cards/<id>.jsonl`: one line per word,
appended, never rewritten. **You, the orchestrator `card-<id>`, are its only writer** (the Director's words are
`answer` lines the console writes; the engine writes `armed`). Sub-agents never touch it.

Every command is `<GUILDERY_HOME>/bin/guildery card <id> <verb> …`, **with the absolute home** your prompt gives
(never `bin/guildery` relative: run from a worktree it would resolve the home to that worktree and write there).
Below, `H` stands for that absolute home and `ID` for the card id; write the real paths.

## Verbs

`frame --file F.json` : put the framing to the Director's verdict. `F` is the JSON of one proposal (schema below),
which you wrote at `H/runtime/cards/ID/frame.json`. It becomes `memory/log/proposals/ID.json`; prints that path.
Refused (3) once the Go is given: the framing no longer moves.
```
H/bin/guildery card ID frame --file H/runtime/cards/ID/frame.json
```

`ask "text" --options a,b[,c,d] [--recommend LABEL] --why "…" [--validate]` : a question to the Director. `--options`
are 2 to 4 **labels** (≤ 120 characters each; the ids a to d are given for you); the first is recommended unless
`--recommend LABEL` names another (one of the labels). The text ≤ 300, `--why` ≤ 220. Prints the question id
(`q1`, `q2`…, never reused). With `--validate`, it is the request to validate the delivered change: needs a Go **and at
least one proof deposited** (`proof`), `--options` defaults to `valider,refuser`, `--why` is optional.
```
H/bin/guildery card ID ask "Garder l'ancien tri sur mobile ?" --options "Le garder,Le retirer" --recommend "Le garder" --why "Il sert 40 fois par semaine."
H/bin/guildery card ID ask --validate "La carte est prête, preuves déposées : tu valides ?" --why "Les tests passent, la capture avant/après est jointe."
```
(An option label cannot hold a comma: the list is split on commas.) After an `ask`, **finish the run**.

`ask --topic conception "text" --options a,b[,c,d] [--recommend LABEL] --why "…"` : the same question, but a **design**
question of the Conception phase (only those: any other question stays a plain `ask`). It shows in the card's Conception
tab, not in Échanges. A validation has no topic: `--topic` with `--validate` is refused (2).
```
H/bin/guildery card ID ask --topic conception "Quelle variante pour la page ?" --options "A : tableau,B : cartes,Aucune" --recommend "B : cartes" --why "B tient sur téléphone."
```

`say update|plan|cadrage "text"` (or `--file F`) : a word to the Director, ≤ 4000 characters, **French**, plain.
`update`: what you do or just did; `plan`: the build plan; `cadrage`: the gist of a framing (5 lines at most).
```
H/bin/guildery card ID say update "Je lis les journaux du tick pour chiffrer le problème."
```

`build` : create the card's worktree `H/.worktrees/improve-ID` on the branch `improve-ID` (from `main`, or the branch as it
is when it exists); prints its absolute path. Needs a Go. **All the code of the card goes there, never in `H`.**
```
H/bin/guildery card ID build
```

`phase "label"` : display only, what you are on: exactly one of `cadrage`, `conception`, `plan`, `implémentation`, `revue`,
`preuves`, `validation`, `atterrissage` (accents included; any other label: exit 2).
```
H/bin/guildery card ID phase "implémentation"
```

`agent ROLE start|end [--cost USD] [--note "…"]` : brackets ONE sub-agent call (a `start` before the `Agent` call, an `end` after it,
with its cost if known and a note ≤ 300). ROLE: `po`, `architect`, `planner`, `implementer`, `reviewer`, `prover`, `designer`, `other`.
```
H/bin/guildery card ID agent planner start
H/bin/guildery card ID agent planner end --cost 0.4 --note "plan"
```

`check tests|review ok|ko "text"` : the outcome of a run of the tests or of a review round (text ≤ 300: the count of tests, the blocking findings).
```
H/bin/guildery card ID check tests ok "88 tests"
```

`proof FILE [--note] [--caption "…"]` : deposit a proof in `H/bridge/review/`; prints the destination. Needs a Go.
`--note`: the file is a `.md` and becomes `improve-ID.md`, the note `bin/land` reads (**mandatory** when the framing has
`proof.types` or `kind: ux`). Without `--note` the destination is `improve-ID-<stem of FILE>.<ext>`, the stem lowercased
and cleaned. Suffixes: `.png .jpg .jpeg .gif .webp .webm .mp4 .md .txt`. `--caption` ≤ 300, French.
```
H/bin/guildery card ID proof H/runtime/cards/ID/proofs/note.md --note
H/bin/guildery card ID proof H/runtime/cards/ID/proofs/accueil-avant.png --caption "L'accueil avant : le tri est en haut."
```

`ready` : the change is ready, the tick lands it. Needs a Go, a `build` since it, and (if the framing asks for a proof or
is `kind: ux`) the note `improve-ID.md` already deposited (else « preuve manquante »). A `refuse` or `reframe` from the
Director cancels it: say `ready` again after fixing. **Before `ready`, always `ask --validate`** (rule of this version) and
wait for the `validate` answer.
```
H/bin/guildery card ID ready
```

`blocked "why"` : you are stuck and the maestro must know (≤ 500 characters, one line, French). Then finish the run.
```
H/bin/guildery card ID blocked "Les tests du noyau sont rouges et ne viennent pas de la carte (test_layers)."
```

`split --file F.json` : cut a card too large for one into **child cards**; the card becomes a **méta** card. `F` is
`{"cards":[{"idea":"…"},{"idea":"…"}]}` : 2 to 5 children, one `idea` each (self-sufficient, French, all different; the
children already cut count in the 5). Each child is an ordinary card that waits for its own Go. Prints one child id per
line. **Only before the Go** (and never on a child): after it, refused (3). A méta card refuses `frame`, `build`, `proof`
and `ready` (3). It does nothing until the tick tells it « filles livrées ou fermées : ask --validate »: then
`ask --validate "…"` once (no Go and no proof needed; refused (3) while a child is open), and its Director's validation closes
the card (no `ready`, no landing). Invalid (2): fewer than 2 or more than 5 cards, a missing or repeated `idea`; nothing is armed.
```
H/bin/guildery card ID split --file H/runtime/cards/ID/split.json
```

`thread` : the journal, one line per word, oldest first: `<time> <from> <kind> <gist>`. Read only: allowed even
under `NO_IMPROVE`. Start every run with it. Each line is cut at 200 characters: the full text of a long note is in
`H/memory/log/cards/ID.jsonl` (read it, never edit it).
```
H/bin/guildery card ID thread
```

## Exit codes

- **0** done. (`frame`, `ask`, `build`, `proof` print something: read it, you need it.)
- **1** no such card. Nothing can be written: finish the run saying so in one line.
- **2** invalid: the arguments, or the faults of a document, one per line on **stderr** as `<field>: <what>`. Fix exactly
  those and retry, **three times at most**; then `blocked` with the faults.
- **3** refused, with its reason on stderr. Do not retry the same thing. By reason:
  - `operating/NO_IMPROVE` : the Director paused self-improvement. Write nothing else, change nothing, finish the run with
    that reason in one line (only `thread` still works).
  - `pas de Go dans le journal` : the Director has not given his Go. Wait: finish the run.
  - `carte fermée` : the card is closed. Touch nothing, finish the run.
  - `déjà tranchée : le Go est donné…` (`frame`) : no more framing; build, or `ask` about it.
  - `pas de build depuis le Go` (`ready`) : run `build`, do the work, then `ready`.
  - `preuve manquante` (`ready`) : deposit the note with `proof --note`, then `ready`.
  - `pas de preuve déposée depuis le Go` (`ask --validate`) : deposit a proof first.
  - `carte méta : découpée en cartes filles…` (`frame`, `build`, `proof`, `ready`) : the card was split; wait for the tick's « filles livrées ou fermées », then `ask --validate`.
  - `déjà tranchée : le Go est donné, la carte ne se découpe plus` (`split`) : build the card as it is.
  - `carte(s) fille(s) encore ouverte(s)` (`ask --validate` on a méta card) : wait; finish the run.
  - `carte en mode classic` : this card has no orchestrator; you should not be running. Finish the run.
- **4** unavailable (the disk or git failed). Retry **once**; if it fails again, `card blocked` (if even that fails, finish
  the run saying why).

## The framing, `frame --file`

One JSON document with **exactly one proposal**, whose `id` is the card id. The exact schema, the fields, their limits and
the rules of each field are in **`H/departments/ops/charter.md` § *Frame an idea*** (read it): `kind` (`process|ux`),
`title` (≤ 80), `problem` (≤ 300), `evidence` (2 to 4 lines ≤ 220), `change` (≤ 400), `files`, `expected_effect` (≤ 200),
`size`, `risk` (≤ 250), `theme` (an id of `operating/improvement-themes.json`), `scope` (`instance|core|module:<id>`),
`proof` (`{"types": […], "screens": […]}`, types from `operating/proofs.json`), optional `series`, `questions`.
`framed_at` and `source` are filled in for you. The CLI refuses (2) an `files` path under `bin/console` or `bridge/console/`
(console v1, on ice), an unknown theme, a text over its limit, a malformed question. A `kind: ux` card always carries
`capture-console` in `proof.types` and its screens in `proof.screens`. `questions`: 0 to 3; each has `id`
(`[a-z0-9][a-z0-9_-]{0,31}`, never reused on the card), `text` (≤ 300), 2 to 4 `options` (`id` a to d, `label` ≤ 120),
a `recommendation` (`option`, `why` ≤ 220). The rest of the framing applies the recommendation.

A reframe is the same `frame` again, **same id**, on the same file (the Go has not come yet). An `answer` to a question
removes that question: frame again without it.

## Proof names

What the deposit makes of the files in `H/runtime/cards/ID/proofs/` (the prover prepares them, you deposit them):
- the note: `improve-ID.md`, deposited with `proof FILE --note` (any source name).
- one screen's capture: `improve-ID-<screen>.png` (source `<screen>.png`).
- a before/after pair, **always for `kind: ux`**: `improve-ID-<screen>-avant.png` and `improve-ID-<screen>-apres.png`
  (sources `<screen>-avant.png` and `<screen>-apres.png`), and its attendu `improve-ID-<screen>.txt` (source
  `<screen>.txt`, French, ≤ 300 characters: what must change, what must not move). The deposit adds the `improve-ID-`
  prefix itself: a source already named `improve-ID-…` would be doubled.
- a video of a path: `improve-ID-parcours.webm`.
- a prototype screen of the Conception phase: `improve-ID-proto-<variant>-<size>.png` and its `.txt` (sources
  `proto-<variant>-<size>.png` and `.txt`, the `.txt` being the caption). They feed the Prototype and Conception tabs, but
  files `improve-ID-proto-…` do not count as proofs: they never satisfy `ask --validate` (« pas de preuve déposée »).
The note names every media and says what was run and which test covers the change.
