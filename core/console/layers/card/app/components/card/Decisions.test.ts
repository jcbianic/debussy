import { test } from "node:test";
import assert from "node:assert/strict";
import { nextTick } from "vue";
import { mount } from "../../../../../test/mount.ts";
import { AWAITED, GROUPS } from "../../../test/fixtures.ts";
import { MENTIONS, type MentionSource } from "../../../../../app/utils/mentions.ts";
import Decisions from "./Decisions.vue";

const BASE = { decisions: [AWAITED], busy: false, failure: "", groups: GROUPS, viewing: "demo" };
const toggle = (find: (s: string) => Element | null) => find("[data-test=card-decision-toggle]") as HTMLButtonElement;
const type = async (el: Element, text: string) => {
  (el as HTMLTextAreaElement).value = text;
  el.dispatchEvent(new Event("input"));
  await nextTick();
  await nextTick();
};

test("at rest it is one line: the decision's name, the piece it is taken on, the options; the rest is folded", async () => {
  const { find } = await mount(Decisions, { ...BASE, open: false });
  const bar = find("[data-test=card-decision-bar]")!;
  assert.equal(toggle(find).getAttribute("aria-expanded"), "false");
  assert.equal(toggle(find).textContent!.trim(), "Validation");
  assert.equal(find("[data-test=card-decision-on]")!.textContent!.trim(), "sur La démo v1");
  assert.equal(bar.querySelectorAll("[data-test^=card-option-validation-]").length, 2);
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "false");
  assert.ok(find("[data-test=card-decision-body]")!.hasAttribute("inert"), "folded: nothing in it is reachable");
  assert.ok(bar.contains(find("[data-test=card-note-validation]")), "the note's field is on the line, folded or not");
});

test("a diff that was not read is said on the line, and « Validé » stays offered (UX 33)", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, open: false, unread: true });
  assert.equal(find("[data-test=card-decision-bar] [data-test=card-decision-unread]")!.textContent, "Le diff n'a pas été lu");
  const ok = find("[data-test=card-option-validation-ok]") as HTMLButtonElement;
  assert.equal(ok.disabled, false);
  ok.click();
  assert.equal(emitted.decide?.length, 1);
  assert.equal(!!(await mount(Decisions, { ...BASE, open: false })).find("[data-test=card-decision-unread]"), false);
});

test("unfolded, it says the piece: version, when and by whom it was deposited, since when it waits; the buttons have not moved", async () => {
  const { find, set } = await mount(Decisions, { ...BASE, open: false });
  const before = find("[data-test=card-decision-bar]")!.contains(find("[data-test=card-option-validation-ok]"));
  await set({ open: true });
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "true");
  assert.ok(!find("[data-test=card-decision-body]")!.hasAttribute("inert"));
  assert.ok(before && find("[data-test=card-decision-bar]")!.contains(find("[data-test=card-option-validation-ok]")));
  assert.match(find("[data-test=card-decision-deposit]")!.textContent!, /Déposée le .* par card-1/);
  assert.match(find("[data-test=card-decision-since]")!.textContent!, /attendue depuis 1 h 12/);
  assert.doesNotMatch(find("[data-test=card-decisions]")!.textContent!, /du Directeur/);
});

test("it is unfolded by default; a click on the title, or on the band's ground, folds it and unfolds it, but not a click on an option", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  const open = () => find("[data-test=card-decisions]")!.getAttribute("data-open");
  assert.equal(open(), "true");
  toggle(find).click();
  await nextTick();
  assert.equal(open(), "false");
  assert.deepEqual(emitted["update:open"]?.at(-1), [false]);
  (find("[data-test=card-decision-bar]") as HTMLElement).click();
  await nextTick();
  assert.equal(open(), "true");
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  await nextTick();
  assert.equal(open(), "true", "an option decides, it does not fold");
  (find("[data-test=card-decisions]") as HTMLElement).click();
  await nextTick();
  assert.equal(open(), "false", "a click in the margin is a click on the band");
  (find(".card-decision") as HTMLElement).click();
  await nextTick();
  assert.equal(open(), "true");
});

test("Échap folds it and puts the focus back on the title", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  find("[data-test=card-option-validation-ok]")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  await nextTick();
  assert.equal(find("[data-test=card-decisions]")!.getAttribute("data-open"), "false");
  assert.equal(document.activeElement, toggle(find));
});

test("the piece's « Ouvrir » is offered when the reading shows another piece, and opens its tab", async () => {
  const { find, emitted, set } = await mount(Decisions, { ...BASE });
  assert.equal(find("[data-test=card-decision-open]"), null);
  await set({ viewing: "framing" });
  (find("[data-test=card-decision-open]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.open?.at(-1), ["demo"]);
});

test("a decision that names no deposit says on what it is taken, in words", async () => {
  const { find } = await mount(Decisions, { ...BASE, decisions: [{ ...AWAITED, deposits: [], since: "" }] });
  assert.equal(find("[data-test=card-decision-on]")!.textContent!.trim(), "sur demo");
  assert.equal(find("[data-test=card-decision-deposit]"), null);
});

test("an option without a note goes up at once, as it is", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, open: false });
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
});

const chord = (el: Element) => el.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", ctrlKey: true, bubbles: true, cancelable: true }));
const note = (find: (s: string) => Element | null, id = "validation") => find(`[data-test=card-note-${id}]`) as HTMLTextAreaElement;
const option = (find: (s: string) => Element | null, id: string, decision = "validation") => find(`[data-test=card-option-${decision}-${id}]`) as HTMLButtonElement;
const open = (find: (s: string) => Element | null) => find("[data-test=card-decisions]")!.getAttribute("data-open");

test("folded or unfolded, the note's field is on the line, outside the fold, one per decision", async () => {
  const other = { ...AWAITED, id: "release", label: "Mise en production", deposits: [], on: ["demo"], since: "" };
  for (const folded of [true, false]) {
    const { find, findAll } = await mount(Decisions, { ...BASE, decisions: [AWAITED, other], open: !folded });
    assert.equal(findAll("[data-test^=card-note-]").filter((e) => e.matches("textarea")).length, 2);
    assert.ok(find("[data-test=card-decision-bar]")!.contains(note(find)));
    assert.ok(!find("[data-test=card-decision-body]")!.contains(note(find)));
  }
});

test("the line runs: the title, the field, the options, then the fold", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  const before = (a: Element | null, b: Element | null) => !!(a!.compareDocumentPosition(b!) & Node.DOCUMENT_POSITION_FOLLOWING);
  assert.ok(before(find("[data-test=card-decision-toggle]"), find("[data-test=composer]")));
  assert.ok(before(find("[data-test=composer]"), find(".card-options")));
  assert.ok(before(find(".card-options"), find("[data-test=card-decision-body]")));
});

test("there is no Envoyer and no Annuler", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  assert.equal(find("[data-test=card-note-send-validation]"), null);
  assert.equal(find("[data-test=card-note-cancel-validation]"), null);
  assert.doesNotMatch(find("[data-test=card-decisions]")!.textContent!, /Envoyer|Annuler/);
});

test("a note written, one click on « Corriger » sends it and empties the field", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  await type(note(find), "Trop lent.");
  option(find, "fix").click();
  await nextTick();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
  assert.equal(note(find).value, "");
});

for (const folded of [true, false]) {
  test(`an empty field refuses « Corriger » (${folded ? "folded" : "unfolded"}): nothing goes up, « Note requise » is said, the caret is in the field, the band stays as it is`, async () => {
    const { find, emitted } = await mount(Decisions, { ...BASE, open: !folded });
    const was = open(find);
    assert.equal(find("[data-test=card-note-required-validation]"), null);
    option(find, "fix").click();
    await nextTick();
    await nextTick();
    assert.equal(emitted.decide?.length ?? 0, 0);
    assert.equal(document.activeElement, note(find));
    assert.equal(note(find).selectionStart, 0);
    const said = find("[data-test=card-note-required-validation]")!;
    assert.equal(said.textContent!.trim(), "Note requise.");
    assert.equal(note(find).getAttribute("aria-invalid"), "true");
    assert.ok(note(find).getAttribute("aria-describedby")!.split(" ").includes(said.parentElement!.id));
    assert.ok(said.parentElement!.getAttribute("aria-live") === "polite");
    assert.equal(open(find), was);
    await type(note(find), "T");
    assert.equal(find("[data-test=card-note-required-validation]"), null, "the first key takes it away");
    assert.notEqual(note(find).getAttribute("aria-invalid"), "true");
  });
}

test("« Validé » goes up with an empty note, or with the note and the file written", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  option(find, "ok").click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
  await nextTick();
  await drop(find("[data-test=composer]"));
  await type(note(find), "Voir la capture.");
  option(find, "ok").click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "Voir la capture.", files: [photo] }]);
});

test("the main button is « Validé » while the field is empty, « Corriger » once a note is written, « Validé » again when it is cleared", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  const solid = (id: string) => option(find, id).getAttribute("variant") === "solid";
  assert.ok(solid("ok") && !solid("fix"));
  await type(note(find), "Trop lent.");
  assert.ok(solid("fix") && !solid("ok"));
  await type(note(find), "");
  assert.ok(solid("ok") && !solid("fix"));
});

test("Ctrl+Enter sends the main option: « Validé » when empty, « Corriger » with a note", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  chord(note(find));
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
  await nextTick();
  await type(note(find), "Trop lent.");
  chord(note(find));
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Trop lent." }]);
});

test("on a go / revise / drop decision, Ctrl+Enter with a note sends « Réviser », never « Abandonner »", async () => {
  const framing = { ...AWAITED, id: "framing", label: "Verdict de cadrage", options: [{ id: "go", label: "Go", green: true, note: false }, { id: "revise", label: "Réviser", green: false, note: true }, { id: "drop", label: "Abandonner", green: false, note: true }] };
  const { find, emitted } = await mount(Decisions, { ...BASE, decisions: [framing] });
  await type(note(find, "framing"), "Pas ça.");
  chord(note(find, "framing"));
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "framing", option: "revise", note: "Pas ça." }]);
});

test("while busy, the field stays editable, the options load, and Ctrl+Enter sends nothing", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, busy: true });
  await type(note(find), "Trop lent.");
  assert.ok(!note(find).hasAttribute("readonly"));
  chord(note(find));
  option(find, "fix").click();
  assert.equal(emitted.decide?.length ?? 0, 0);
  assert.equal(note(find).value, "Trop lent.");
});

test("a click in the field, on the paperclip or on a chip neither folds nor unfolds the band", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  await drop(find("[data-test=composer]"));
  for (const target of [note(find), find("[data-test=composer] button"), find("[data-test=chip]")]) {
    const was = open(find);
    (target as HTMLElement).click();
    await nextTick();
    assert.equal(open(find), was);
  }
});

test("Échap in the field folds the band and leaves the focus in the field; one that closes the mentions' list does not fold", async () => {
  const source: MentionSource = async () => [{ id: "card-5", label: "Recrues · card-5", insert: "card-5" }];
  const { find } = await mount(Decisions, { ...BASE }, undefined, [[MENTIONS, source]]);
  note(find).focus();
  const esc = () => note(find).dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true, cancelable: true }));
  note(find).value = "@ca";
  note(find).setSelectionRange(3, 3);
  note(find).dispatchEvent(new Event("input", { bubbles: true }));
  await new Promise((r) => setTimeout(r));
  assert.ok(find("[data-test=mention]"), "the list is open");
  esc();
  await nextTick();
  assert.equal(find("[data-test=mention]"), null);
  assert.equal(open(find), "true", "the list was closed, the band stays");
  esc();
  await nextTick();
  assert.equal(open(find), "false");
  assert.equal(document.activeElement, note(find));
});

test("folding and unfolding keeps the note and its files", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  await drop(find("[data-test=composer]"));
  await type(note(find), "Trop lent.");
  toggle(find).click();
  await nextTick();
  toggle(find).click();
  await nextTick();
  assert.equal(note(find).value, "Trop lent.");
  assert.ok(find("[data-test=chip]")!.textContent!.includes("photo.png"));
});

test("the options that ask for a note say so, for a reader of the screen", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  assert.equal(option(find, "fix").getAttribute("aria-description"), "Note requise.");
  assert.equal(option(find, "ok").getAttribute("aria-description"), null);
});

test("the consequences are a button, folded by default; opened, they say what each option does", async () => {
  const { find, emitted, unmount } = await mount(Decisions, { ...BASE });
  const button = () => find("[data-test=card-consequences-toggle]") as HTMLButtonElement;
  assert.equal(button().getAttribute("aria-expanded"), "false");
  assert.equal(find("[data-test=card-consequences]"), null);
  assert.ok(find("[data-test=card-decision-piece]")!.contains(button()), "on the piece's line");
  button().click();
  await nextTick();
  assert.deepEqual(emitted["update:consequences"]?.at(-1), [true]);
  assert.equal(button().getAttribute("aria-expanded"), "true");
  const text = find("[data-test=card-consequences]")!.textContent!;
  assert.match(text, /Validé.*Ouvre la suite\. Note facultative\./);
  assert.match(text, /Corriger.*Renvoie au handler avec la note.*redemandé après un nouveau dépôt\. Note requise\./);
  unmount();
  const again = await mount(Decisions, { ...BASE, consequences: true });
  assert.ok(again.find("[data-test=card-consequences]"));
});

test("the consequence of the green option names the stage the course says it opens; the other one says what it always says", async () => {
  const { find } = await mount(Decisions, { ...BASE, consequences: true, opens: { validation: "Atterrissage" } });
  const text = find("[data-test=card-consequences]")!.textContent!;
  assert.match(text, /Validé.*Ouvre l'étape « Atterrissage »\. Note facultative\./);
  assert.match(text, /Corriger.*Renvoie au handler/);
});

test("the consequence of the green option of the decision that opens the stage the card is in says where the way goes on, or nothing of the way", async () => {
  const text = (lands: string) => mount(Decisions, { ...BASE, consequences: true, lands: { validation: lands } }).then(({ find }) => find("[data-test=card-consequences]")!.textContent!);
  assert.match(await text("Atterrissage"), /Validé.*Valide ; la suite part à « Atterrissage »\. Note facultative\./);
  const bare = await text("");
  assert.match(bare, /Validé.*Note facultative\./);
  assert.doesNotMatch(bare, /Ouvre/);
});

test("the option that closes says it closes, and on a card a routine armed that the issue stays open", async () => {
  const decisions = [{ ...AWAITED, options: [...AWAITED.options, { id: "drop", label: "Abandonner", green: false, note: true, closes: true }] }];
  const text = (armed: boolean) => mount(Decisions, { ...BASE, decisions, consequences: true, armed }).then(({ find }) => find("[data-test=card-consequences]")!.textContent!);
  assert.match(await text(false), /Abandonner\s*Ferme la carte et sa PR\. Note requise\./);
  assert.match(await text(true), /Abandonner\s*Ferme la carte et sa PR\. L'issue reste ouverte : la routine ne la reprend pas, vous pouvez la réarmer\. Note requise\./);
});

const types = [{ id: "shots", label: "Les captures" }, { id: "proto", label: "Le prototype" }];
const steps = [{ state: "validation", label: "À valider", demandable: ["shots", "proto"] }];

test("what is asked for a coming step stays offered on its folded line, in the band unfolded", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  assert.match(find("[data-test=ask]")!.textContent!, /Pour une étape à venir/);
  assert.ok(find("[data-test=card-decision-body]")!.contains(find("[data-test=ask]")));
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
});

test("what is asked for the next step goes up with the decision, and the block is empty again", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=ask-shots] input") as HTMLInputElement).click();
  await nextTick();
  (find("[data-test=ask-proto]")!.querySelectorAll("button")[0] as HTMLButtonElement).click();
  await nextTick();
  const step = find("[data-test=ask-step]") as HTMLSelectElement;
  step.value = "validation";
  step.dispatchEvent(new Event("change"));
  await nextTick();
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "", ask: { to: "validation", required: ["shots"], optional: ["proto"] } }]);
  await Promise.resolve();
  assert.equal(find("[data-test=ask-summary]")!.textContent, "rien");
});

test("a pick taken back asks nothing: the decision goes up without a demand", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps });
  (find("[data-test=ask-toggle]") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=ask-shots] input") as HTMLInputElement).click();
  await nextTick();
  (find("[data-test=ask-shots] button") as HTMLButtonElement).click();
  await nextTick();
  (find("[data-test=card-option-validation-ok]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "ok", note: "" }]);
});

const photo = new File(["x"], "photo.png", { type: "image/png" });
const drop = async (el: Element | null) => {
  const e = new Event("drop", { bubbles: true, cancelable: true });
  Object.defineProperty(e, "dataTransfer", { value: { files: [photo] } });
  el?.dispatchEvent(e);
  await new Promise((r) => setTimeout(r, 0));
};

test("a file dropped on a note goes up with the decision, and the note's files are empty again", async () => {
  const { find, emitted } = await mount(Decisions, { ...BASE });
  await drop(find("[data-test=composer]"));
  assert.equal(find("[data-test=chip]")!.textContent!.includes("photo.png"), true);
  await type(note(find), "Voir la capture.");
  option(find, "fix").click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "validation", option: "fix", note: "Voir la capture.", files: [photo] }]);
  await nextTick();
  assert.equal(find("[data-test=chip]"), null);
});

test("several decisions awaited: each keeps its own line, with its own options and note", async () => {
  const other = { ...AWAITED, id: "release", label: "Mise en production", deposits: [], on: ["demo"], since: "" };
  const { find, findAll, emitted } = await mount(Decisions, { ...BASE, decisions: [AWAITED, other] });
  assert.equal(findAll("[data-test=card-decision-bar]").length, 2);
  await type(note(find, "release"), "Pas maintenant.");
  assert.equal(note(find).value, "");
  option(find, "fix", "release").click();
  assert.deepEqual(emitted.decide?.at(-1), [{ decision: "release", option: "fix", note: "Pas maintenant." }]);
});

test("a failure is said under the decisions", async () => {
  const { find } = await mount(Decisions, { ...BASE, failure: "refusé" });
  assert.match(find("[data-test=card-decisions]")!.textContent!, /refusé/);
});

const FRAMING = { ...AWAITED, id: "framing", label: "Verdict de cadrage", options: [{ id: "go", label: "Go", green: true, note: false }, { id: "revise", label: "Réviser", green: false, note: true }, { id: "drop", label: "Abandonner", green: false, note: true }] };
const look = (find: (s: string) => Element | null, id: string) => ({ color: option(find, id, "framing").getAttribute("color"), variant: option(find, id, "framing").getAttribute("variant"), quiet: !!find(".card-options--quiet")?.contains(option(find, id, "framing")) });

test("hierarchy: « Go » is solid, « Réviser » outlined, « Abandonner » quiet in a group of its own", async () => {
  const { find } = await mount(Decisions, { ...BASE, decisions: [FRAMING] });
  assert.deepEqual(look(find, "go"), { color: "primary", variant: "solid", quiet: false });
  assert.deepEqual(look(find, "revise"), { color: "neutral", variant: "outline", quiet: false });
  assert.deepEqual(look(find, "drop"), { color: "error", variant: "ghost", quiet: true });
});

test("once a note is written « Réviser » is solid, « Go » outlined, « Abandonner » still quiet", async () => {
  const { find } = await mount(Decisions, { ...BASE, decisions: [FRAMING] });
  await type(note(find, "framing"), "Pas ça.");
  assert.deepEqual(look(find, "revise"), { color: "primary", variant: "solid", quiet: false });
  assert.deepEqual(look(find, "go"), { color: "neutral", variant: "outline", quiet: false });
  assert.deepEqual(look(find, "drop"), { color: "error", variant: "ghost", quiet: true });
});

test("a decision with no quiet option draws no quiet group", async () => {
  const { find } = await mount(Decisions, { ...BASE });
  assert.equal(find(".card-options--quiet"), null);
});

test("pressing an option leaves the focus in the field, so the line does not move under the pointer", async () => {
  const { find } = await mount(Decisions, { ...BASE, decisions: [FRAMING] });
  for (const id of ["go", "drop"]) {
    const down = new MouseEvent("mousedown", { bubbles: true, cancelable: true });
    option(find, id, "framing").dispatchEvent(down);
    assert.ok(down.defaultPrevented, `${id}: a press does not take the focus from the field`);
  }
});

test("a decision refused STALE comes back to the field, even once the band was drawn again: the note written, its files and what was asked are taken from the refusal", async () => {
  const choice = { decision: "validation", option: "fix", note: "Trop lent.", files: [new File(["x"], "p.png", { type: "image/png" })], ask: { to: "", required: ["shots"], optional: [] } };
  const stale = { line: { id: 41 }, from: 39, to: 42, choice };
  const { find, emitted } = await mount(Decisions, { ...BASE, types, steps, stale });
  assert.equal(note(find).value, "Trop lent.");
  assert.notEqual(find("[data-test=ask-summary]")!.textContent, "rien");
  option(find, "fix").click();
  await nextTick();
  const sent = emitted.decide!.at(-1)![0] as typeof choice;
  assert.deepEqual([sent.decision, sent.option, sent.note, sent.files.map((f) => f.name), sent.ask.required, sent.ask.optional], ["validation", "fix", "Trop lent.", ["p.png"], ["shots"], []]);
});

test("560:C2 comments that go with the verdict are announced once, their link asks for them, and the note becomes the summary", async () => {
  const { find, emitted, set } = await mount(Decisions, BASE);
  assert.equal(find("[data-test=card-carried]"), null, "nothing waits in the review: nothing is said");
  assert.equal((find("[data-test=card-note-validation]") as HTMLTextAreaElement).placeholder, "Une note, pour le handler");
  await set({ carried: { pieces: 1, diff: 0, going: 1 } });
  assert.equal(find("[data-test=card-carried]")!.textContent!.trim(), "1 commentaire partira avec votre verdict.");
  assert.equal((find("[data-test=card-note-validation]") as HTMLTextAreaElement).placeholder, "Synthèse (facultatif)");
  (find("[data-test=card-carried-pieces]") as HTMLElement).click();
  assert.deepEqual(emitted.carried, [["pieces"]]);
  await set({ carried: { pieces: 3, diff: 0, going: 3 } });
  assert.match(find("[data-test=card-carried]")!.textContent!, /3 commentaires partiront avec votre verdict/);
});

test("560:C3 an option that asks for a note goes with an empty note once comments go with it; without, it still asks", async () => {
  const { find, emitted, set } = await mount(Decisions, BASE);
  (find("[data-test=card-option-validation-fix]") as HTMLElement).click();
  await nextTick();
  assert.equal(emitted.decide, undefined);
  assert.ok(find("[data-test=card-note-required-validation]"));
  await set({ carried: { pieces: 1, diff: 0, going: 1 } });
  (find("[data-test=card-option-validation-fix]") as HTMLElement).click();
  assert.deepEqual(emitted.decide, [[{ decision: "validation", option: "fix", note: "" }]]);
});

test("a decision that waits for another Director stays possible, every option a secondary button", async () => {
  const looks = async (more: object) => [...(await mount(Decisions, { ...BASE, ...more })).find("[data-test=card-decision-bar]")!.querySelectorAll("[data-test^=card-option-validation-]")].map((b) => b.getAttribute("variant") ?? b.className);
  const [own, theirs] = [await looks({}), await looks({ other: true })];
  assert.equal(theirs.length, own.length);
  assert.notDeepEqual(theirs, own);
  assert.ok(!theirs.some((x) => /solid/.test(x)), theirs.join());
});
