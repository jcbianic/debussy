# Product

<!-- impeccable:product-schema 1 -->

<!-- Drafted on card 414 from the repository (README.md, docs/GLOSSARY.md, AGENTS.md, ADR 0082, 0086, 0104) and the Director's answers on
     that card. Validated at its framing verdict (2026-12-08); the open decisions at the end are not settled. -->

## Platform

web

## Users

- **The Director** (French: *Directeur*): the person who directs Debussy. They own the intent and take the decisions; agents ask, never
  decide. Several Directors of one instance are **peers**, equal in rights (glossary). The console is their screen: they come to it
  between two pieces of their own work, to answer what waits for them and see what the agents did.
- The first audience named for the public launch is developers who already run code agents every day, on macOS or Linux (site copy,
  card 252).

## Product Purpose

Debussy lets a Director direct a team of code agents and answer only the questions that need them (README). The agents work on their
own, in small steps reviewed one by one; the Director sets where a decision is required. Success: the Director's attention goes only
where a decision or an act of theirs is needed.

## Positioning

- An agent can ask for a decision, never take it. Decision points are written in the board's file, in the instance's repository.
- Questions arrive ready to answer: options, and the one the agent recommends; several are answered as a batch.
- Agents learn only when the Director asks: a change to an agent's own file comes as a pull request the Director merges, or not.
- Everything runs on the Director's machine; the console opens in their browser.

## Operating Context

- `debussy start` runs an **instance** (a repository of its own: its definition, boards, agents, library) for a **Product** (the
  repository it moves forward). The console is served locally and opens behind the Director's door (login or the Director's key).
- Agents are sessions of a code agent (Claude Code, Mistral Vibe) under the Director's own account: they spend the Director's quota, which the console paces.
- What Debussy writes of the instance's definition waits in a **draft** until the Director **publishes** it (pull request, squash merge,
  then **align** of the instance's root). The header shows that draft on every page.
- Work is organised in boards and cards; a card carries its journal, its artifacts (questionnaires, notes, reports, prototypes, pull
  requests) and its decisions.

## Capabilities and Constraints

- The console decides nothing: it shows what the gateway gives and passes on what the Directors do (glossary, *Console*).
- The console speaks French and English, French the reference (ADR 0082); every text goes through the catalogues.
- The console shows no emitted id: a board or an agent is read by its name (ADR 0076).
- The console shows the reader's time, and rests when nothing changes: a lasting state is drawn still, an animation plays a bounded
  number of times (AGENTS.md, Rules).
- The look lives in `core/console/app/assets/css/` alone; palettes and styles are chosen by the Director, and an instance may pull more
  from a library (ADR 0093).
- Words come from `docs/GLOSSARY.md` (Director, not user; draft, not staging; publish, not deploy; engine, not bot).

## Brand Commitments

- Name: Debussy. The license does not grant the name (README). The core names Debussy and nothing else.
- Logo and lockups: `site/brand/logo/`.
- Voice: short, concrete sentences in the glossary's words; the agents and the console address the Director plainly, without hype.

## Evidence on Hand

- Public page sources: `site/`; launch copy drafts in the instance's `marketing/lancement-open-source/` (not published).
- No real capture of the console yet (README, card 288): none may be fabricated or passed off as one.
- Debussy ships as nightly builds; it is in development (README).

## Product Principles

1. **The Director's attention is the scarce resource.** A surface speaks loudly only when the Director has something to decide or do;
   what the engine does on its own is shown, quietly.
2. **Agents ask, the Director decides.** Every choice comes back to a person, with a recommendation; nothing is decided by default.
3. **Small steps, reviewable one by one.** Work is shown in pieces the Director can read and accept or refuse.
4. **Local and owned.** It runs on the Director's machine; nothing leaves it without the Director's act (ADR 0086, D1).

## Accessibility & Inclusion

- Two languages, French and English, through the catalogues (ADR 0082).
- Reduced motion is honoured; the console rests when nothing changes.
- No product-specific standard (a WCAG level) has been set yet: see open decisions.

## Open decisions

- The WCAG level the console commits to.
- Whether the Directors beyond the founder (peers, open-source adopters) change any of the above.
