import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { BoardSteward } from "../../utils/boardTeam.ts";
import type { BoardView } from "../../utils/boards.ts";
import StewardPill from "./StewardPill.vue";

const board = { id: "flux", name: "Le flux" } as BoardView;
const steward = { id: "s1", name: "steward-flux", label: "Ravel · steward · Le flux", status: "running", pending: 2 } as BoardSteward;
const ravel = { id: "lead", name: "Ravel", has_face: true, function: "handler" };

test("with no persona the pill is a crown and the word « Steward »; a click asks to open the conversation", async () => {
  const { find, emitted } = await mount(StewardPill, { board, steward, tally: { open: 0, yours: 0 } });
  const pill = find("[data-test=board-steward-pill]") as HTMLButtonElement;
  assert.equal(pill.querySelector(".steward-pill__label")!.textContent, "Steward");
  assert.equal(pill.querySelector("[data-icon=i-lucide-crown]") !== null, true);
  assert.equal(pill.getAttribute("aria-label"), "Parler au Board Steward du board Le flux (Ravel · steward · Le flux)");
  assert.equal(pill.getAttribute("aria-keyshortcuts"), "s");
  pill.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("a persona's crowned face and name replace the word; its post's name, Board Steward, is in the tooltip alone", async () => {
  const { find, emitted } = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 0, yours: 0 } });
  const pill = find("[data-test=board-steward-pill]") as HTMLButtonElement;
  assert.equal(pill.querySelector("[data-test=board-steward-name]")!.textContent, "Ravel");
  assert.equal(pill.querySelector(".steward-pill__face img.persona__face")!.getAttribute("src"), "/api/agents/lead/face");
  assert.equal(pill.querySelector(".steward-pill__face [data-icon=i-lucide-crown]") !== null, true);   // the crown sits on the face
  assert.doesNotMatch(pill.textContent!, /Steward|handler/);
  assert.match(pill.getAttribute("title")!, /Board Steward/);
  pill.click();
  assert.deepEqual(emitted.open, [[]]);
});

test("the persona's role is under its name, and absent when it has none", async () => {
  const withRole = await mount(StewardPill, { board, steward, tally: { open: 0, yours: 0 }, persona: { ...ravel, title: "Product Owner", description: "Tient le cap." } });
  assert.equal(withRole.find("[data-test=role]")!.textContent, "Product Owner");
  const bare = await mount(StewardPill, { board, steward, tally: { open: 0, yours: 0 }, persona: ravel });
  assert.equal(bare.find("[data-test=role]"), null);
});

test("a persona with no face shows its initial", async () => {
  const { find } = await mount(StewardPill, { board, steward, persona: { ...ravel, has_face: false }, tally: { open: 0, yours: 0 } });
  assert.equal(find("[data-test=board-steward-pill] .persona__initial")!.textContent!.trim(), "R");
});

test("its state is one of two words, the same everywhere, in the tooltip too; none when the board cannot say", async () => {
  const working = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 0, yours: 0 }, presence: "working" });
  const pill = working.find("[data-test=board-steward-pill]")!;
  assert.equal(pill.getAttribute("data-presence"), "working");
  assert.equal(working.find("[data-test=board-steward-presence]")!.textContent, "au travail");
  assert.match(pill.getAttribute("title")!, /· au travail$/);
  const quiet = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 0, yours: 0 }, presence: "quiet" });
  assert.equal(quiet.find("[data-test=board-steward-presence]")!.textContent, "silencieux");
  const unsaid = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 0, yours: 0 } });   // an unreadable board: the pill stays, with no state
  assert.equal(unsaid.find("[data-test=board-steward-presence]"), null);
  assert.equal(unsaid.find("[data-test=board-steward-pill]")!.getAttribute("data-presence"), null);
});

test("a board with no steward yet says the first message starts it, whatever its state", async () => {
  const { find } = await mount(StewardPill, { board, steward: null, persona: ravel, tally: { open: 0, yours: 0 }, presence: "quiet" });
  const pill = find("[data-test=board-steward-pill]")!;
  assert.match(pill.textContent!, /Ravel\s*à démarrer/);
  assert.equal(find("[data-test=board-steward-presence]"), null);
  assert.equal(pill.getAttribute("title"), "Démarrer le Board Steward du board Le flux · silencieux");
});

test("the pill says how many conversations are open and how many are for the Director, as icon and figure, each absent at 0", async () => {
  const none = await mount(StewardPill, { board, steward, tally: { open: 0, yours: 0 } });
  assert.equal(none.find("[data-test=board-steward-open]"), null);
  assert.equal(none.find("[data-test=board-steward-yours]"), null);
  assert.equal(none.find("[data-test=board-steward-badge]"), null);
  const some = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 3, yours: 2 } });
  const open = some.find("[data-test=board-steward-open]")!, yours = some.find("[data-test=board-steward-yours]")!;
  assert.equal(open.querySelector("[aria-hidden=true]")!.textContent, "3");
  assert.equal(open.querySelector("[data-icon=i-lucide-message-square]") !== null, true);
  assert.equal(yours.querySelector("[aria-hidden=true]")!.textContent, "2");
  assert.equal(yours.querySelector("[data-icon=i-lucide-message-circle-reply]") !== null, true);
  const one = await mount(StewardPill, { board, steward, tally: { open: 1, yours: 0 } });
  assert.equal(one.find("[data-test=board-steward-open]")!.getAttribute("title"), "1 conversation ouverte");
  assert.equal(one.find("[data-test=board-steward-yours]"), null);
});

test("the counts are in the button's tooltip and label, never lost to the figures alone", async () => {
  const { find } = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 3, yours: 2 }, presence: "working" });
  const pill = find("[data-test=board-steward-pill]")!;
  const said = "Parler au Board Steward du board Le flux (Ravel · steward · Le flux) · au travail · 3 conversations ouvertes · 2 conversations à vous";
  assert.equal(pill.getAttribute("title"), said);
  assert.equal(pill.getAttribute("aria-label"), said);
});

test("the « à vous » figure is also a badge on the face, which compact and narrow screens keep; « ouvertes » has none", async () => {
  const { find } = await mount(StewardPill, { board, steward, persona: ravel, tally: { open: 3, yours: 2 } });
  const badge = find("[data-test=board-steward-badge]")!;
  assert.equal(badge.textContent, "2");
  assert.equal(badge.getAttribute("aria-hidden"), "true");
});
