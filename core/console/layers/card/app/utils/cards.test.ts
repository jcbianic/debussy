import { test } from "node:test";
import assert from "node:assert/strict";
import { cardBoardIcon, cardDemandMark, cardDemandText, cardCrumbs, sessionHomeCrumbs, cardArtifactIsDiff, cardFileName, cardArtifactIsImage, cardArtifactIsVideo, cardArtifactIsMarkdown, cardLinkState, cardLinkStates, cardLinkWhere, cardArtifactIsText, cardDefaultTab, cardAnswerAwaited, cardTab, cardArtifactUrl, cardFileUrl, cardArtifactPath, cardArtifactHasPage, cardArtifactCrumbs, cardTabPath, cardAuthorMessage, cardCanChoose, cardMainOption, cardOptionQuiet, cardConsequences, cardDecisionOn, cardHome, cardOutcomeText, cardPath, cardRedirectPath, cardRetypeText, cardVerdictPieces, cardTalkUnread, CARD_TALK_TAB, cardVersionShown, cardVersionState, cardVersionsFresh, cardContextKey, cardContextKeys, cardContextDeposit, cardArtifactIsSvg, cardAheadText, cardOpensStages, cardLandings, CARD_METRICS_TAB, cardLinkSource, cardVideoAt, cardDiffWarned, cardContextsToggled } from "./cards.ts";
import { parentPath } from "../../../../app/utils/nav.ts";
import { DAG, DEMO, QUESTIONS, QUESTIONS_WIDE, COURSE } from "../../test/fixtures.ts";
import type { CardGroup, CardShelf } from "./cards.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

test("a card's address is /cards/<n>, with a board or none; its home is where the board shows it", () => {
  assert.equal(cardPath({ id: 3 }), "/cards/3");
  assert.equal(cardPath({ id: 4 }), "/cards/4");
  assert.equal(cardHome({ board: "le flux" }), "/boards/le%20flux");
  assert.equal(cardHome({ board: "" }), "/observability/cards");
});

test("the old address leads to /cards/<n>, artifacts included, whatever the board", () => {
  assert.equal(cardRedirectPath({ id: "5" }), "/cards/5");
  assert.equal(cardRedirectPath({ id: "5", type: "framing", n: "2" }), "/cards/5/artifacts/framing/2");
  assert.equal(cardRedirectPath({ id: "5", type: "la démo", n: "1" }), "/cards/5/artifacts/la%20d%C3%A9mo/1");
});

test("an artifact is served by its line, and shown when it is an image", () => {
  assert.equal(cardArtifactUrl(3, 7), "/api/cards/3/artifacts/7");
  assert.equal(cardFileUrl(3, "a1b2-photo 1.png"), "/api/cards/3/files/a1b2-photo%201.png");   // a file of the card's brief, by its name
  assert.equal(cardArtifactIsImage({ name: "capture.PNG" }), true);
  assert.equal(cardArtifactIsImage({ name: "demo.gif" }), true);
  assert.equal(cardArtifactIsImage({ name: "cadrage.md" }), false);
});

test("an option that asks for a note is chosen once it is written", () => {
  assert.equal(cardCanChoose({ id: "go", label: "Go", green: true, note: false }, ""), true);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "  "), false);
  assert.equal(cardCanChoose({ id: "fix", label: "Corriger", green: false, note: true }, "Trop lent."), true);
});

test("the main option is the green one while the note is empty, the first that asks for a note once one is written", () => {
  const go = { id: "go", label: "Go", green: true, note: false };
  const revise = { id: "revise", label: "Réviser", green: false, note: true };
  const drop = { id: "drop", label: "Abandonner", green: false, note: true };
  assert.equal(cardMainOption([go, revise, drop], "")?.id, "go");
  assert.equal(cardMainOption([go, revise, drop], "  \n ")?.id, "go");
  assert.equal(cardMainOption([go, revise, drop], "Trop lent.")?.id, "revise");   // never « Abandonner », declared after
  assert.equal(cardMainOption([go], "Trop lent.")?.id, "go");   // no option that asks for a note
  assert.equal(cardMainOption([revise], ""), undefined);   // no green one, nothing written
});

test("an option is quiet when it is neither the green one nor the first that asks for a note", () => {
  const go = { id: "go", label: "Go", green: true, note: false };
  const revise = { id: "revise", label: "Réviser", green: false, note: true };
  const drop = { id: "drop", label: "Abandonner", green: false, note: true };
  const ok = { id: "ok", label: "Validé", green: true, note: false };
  const fix = { id: "fix", label: "Corriger", green: false, note: true };
  const quiet = (options: typeof go[]) => options.filter((o) => cardOptionQuiet(options, o.id)).map((o) => o.id);
  assert.deepEqual(quiet([go, revise, drop]), ["drop"]);
  assert.deepEqual(quiet([ok, fix]), []);
  assert.deepEqual(quiet([go, drop, revise]), ["revise"]);   // the second one that asks for a note
  assert.equal(cardOptionQuiet([go, revise, drop], "nothing"), false);   // unknown: not quiet
});

const shelf = (type: string, ids: number[], more: Partial<CardShelf> = {}): CardShelf => ({
  type, label: type, form: "file", description: "", count: ids.length, awaited: false, open: 0, questions: 0, answered: 0,
  versions: ids.length ? [{ n: 1, conform: 0, adjust: 0, proofs: [], decision: null, deposits: ids.map((id) => ({ id, type, label: type, name: "f", at: "", actor: "", actor_name: "", actor_kind: "", questions: [], url: "", plan: false, key: "", config: "", side: "", ref: "", description: "", expect: "", commit: "", commit_at: "", path: "", comments: [], nodes: [], tally: {}, pruned: false, recipe: "", recipe_label: "", job: 0 })), commit: "", commit_at: "" }] : [],
  ...more,
});

const groups = (...types: CardShelf[]): CardGroup[] => [{ label: "", types }];

test("a card's page opens on what waits for the Director, else on what was deposited last, else on its journal", () => {
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("demo", [7]))), "demo");   // deposited last
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), shelf("demo", [7]))), "framing");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("questions", [5], { form: "questionnaire", open: 2 }))), "questions");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("prototype", [4], { form: "prototype" }), shelf("demo", [7], { awaited: true }))), "demo");   // a verdict on the demo, not the framing or the prototype
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("prototype", [4], { form: "prototype" }), shelf("demo", [7]))), "demo");   // a prototype is not asked for once something came after it
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), shelf("prototype", [4], { form: "prototype" }))), "prototype");
  assert.equal(cardDefaultTab(groups(shelf("framing", [], { awaited: true }))), "journal");   // nothing deposited yet
  assert.equal(cardDefaultTab([]), "journal");
  assert.equal(cardTab("framing", groups(shelf("framing", []), shelf("demo", [7]))), "framing");
  assert.equal(cardTab("ailleurs", groups(shelf("demo", [7]))), "demo");
  assert.equal(cardTab("echange", groups(shelf("demo", [7]))), "echange");   // so is the talk with its handler
  assert.equal(cardTab("diff", groups(shelf("demo", [7]))), "diff");   // the card's own tab, whatever its board declares
  assert.equal(cardTab("journal", groups(shelf("demo", [7]))), "journal");
  assert.equal(cardTab("timeline", groups(shelf("demo", [7]))), "timeline");   // the journal told as time, a tab every card has
});

test("a prototype with no answer opens the page on the prototype, and an answer awaited puts it before a verdict awaited", () => {
  const proto = (decision: boolean) => shelf("proto", [4], { form: "prototype", versions: [{ n: 1, conform: 0, adjust: 0, proofs: [], commit: "", commit_at: "", decision: decision ? ({} as never) : null, deposits: shelf("proto", [4]).versions[0]!.deposits }] });
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), proto(false))), "proto");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3]), proto(true))), "proto");   // deposited last, as before
  assert.equal(cardDefaultTab(groups(shelf("demo", [7]), shelf("framing", [3], { awaited: true }), proto(false))), "proto");
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), proto(true), shelf("demo", [9]))), "framing");   // a prototype already answered has no priority
  assert.equal(cardDefaultTab(groups(shelf("framing", [3], { awaited: true }), shelf("questions", [5], { form: "questionnaire", open: 1 }))), "questions");   // the answer first
});

test("an answer is awaited while a questionnaire has open questions: the shelves that wait and their open questions", () => {
  assert.deepEqual(cardAnswerAwaited(groups(shelf("framing", [3]))), []);
  const q = shelf("questions", [5], { form: "questionnaire", open: 2 });
  assert.deepEqual(cardAnswerAwaited(groups(shelf("framing", [3]), q)), [q]);
  assert.deepEqual(cardAnswerAwaited(groups(shelf("questions", [5], { form: "questionnaire", open: 0 }))), []);
});

test("an optional type the page does not carry has no tab: asking for it lands on the default tab, and it is never the default", () => {
  const hidden = groups(shelf("demo", [7]));   // « screens » is optional and has no deposit: the page does not send it
  assert.equal(cardTab("screens", hidden), "demo");
  assert.equal(cardDefaultTab(hidden), "demo");
  assert.equal(cardTab("screens", groups(shelf("demo", [7]), shelf("screens", [9]))), "screens");   // once deposited, it is there
});

test("an artifact is drawn as text by its name", () => {
  assert.deepEqual(["cadrage.md", "q.toml", "x.patch", "demo.png", "rapport.pdf"].map((name) => cardArtifactIsText({ name })), [true, true, true, false, false]);
  assert.deepEqual(["cadrage.md", "NOTES.MARKDOWN", "q.toml", "x.patch"].map((name) => cardArtifactIsMarkdown({ name })), [true, true, false, false]);
  assert.deepEqual(["x.patch", "CHANGES.DIFF", "cadrage.md", "q.toml"].map((name) => cardArtifactIsDiff({ name })), [true, true, false, false]);
});

test("a Mermaid source is text and no image; an SVG is an image and no text", () => {
  assert.equal(cardArtifactIsText({ name: "archi.mmd" }), true);
  assert.equal(cardArtifactIsImage({ name: "archi.mmd" }), false);
  assert.equal(cardArtifactIsImage({ name: "archi.svg" }), true);
  assert.equal(cardArtifactIsText({ name: "archi.svg" }), false);
});

test("a type the board refuses says why, and where a card stands is said in words", () => {
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "" }), "Vite");
  assert.equal(cardRetypeText({ type: "vite", label: "Vite", refused: "pas par doing" }), "Vite — pas par doing");
  assert.deepEqual(["success", "failure", ""].map((o) => cardOutcomeText(o, FR_TONGUE)), ["finie, réussie", "finie, échouée", "en cours"]);
});

test("a pull request's state is said and tinted; a state GitHub did not give is not", () => {
  assert.deepEqual(["open", "merged", "closed"].map((s) => cardLinkState(s, FR_TONGUE)), [{ label: "Ouverte", tone: "ok" }, { label: "Fusionnée", tone: "active" }, { label: "Fermée", tone: "bad" }]);
  assert.equal(cardLinkState("", FR_TONGUE), null);
  assert.equal(cardLinkState("toString", FR_TONGUE), null);
});

test("a link's source is said by its icon and its label, an unknown source as a link", () => {
  const said = (kind: string) => cardLinkSource(kind, FR_TONGUE);
  assert.deepEqual(["pull", "notion", "claude", "link"].map(said), [
    { icon: "i-lucide-git-pull-request", label: "PR GitHub" },
    { icon: "i-debussy-notion", label: "Notion" },
    { icon: "i-debussy-claude", label: "Claude" },
    { icon: "i-lucide-link", label: "Lien" },
  ]);
  assert.deepEqual(said("figma"), said("link"));
  assert.deepEqual(said("toString"), said("link"));
  assert.equal(cardLinkSource("pull", tongueOf("en")).label, "GitHub PR");
});

test("the states of the links are told by their line of the journal, and a link's address is shown short", () => {
  assert.deepEqual(cardLinkStates([{ id: 3, kind: "pull", state: "open", title: "A" }, { id: 8, kind: "link", state: "", title: "" }]), { 3: { id: 3, kind: "pull", state: "open", title: "A" }, 8: { id: 8, kind: "link", state: "", title: "" } });
  assert.equal(cardLinkWhere("https://github.com/acme/produit/pull/12/"), "github.com/acme/produit/pull/12");
});

test("a changed file is drawn by its name and the folder it is in", () => {
  assert.deepEqual(cardFileName("/w/core/a.py"), { name: "a.py", dir: "/w/core" });
  assert.deepEqual(cardFileName("a.py"), { name: "a.py", dir: "" });
});

// ---- the timeline

test("a card's trail is its board by its name, itself by its title, and the tab open", () => {
  const card = { id: 3, title: "Le flux", board: "le flux" };
  const groups = [{ label: "Revue", types: [{ type: "demo", label: "La démo" }] }] as unknown as CardGroup[];
  assert.deepEqual(cardCrumbs(card, "Le Flux", "diff", groups, FR_TONGUE), [
    { label: "Le Flux", to: "/boards/le%20flux" },
    { label: "Le flux", to: "/cards/3" },
    { label: "Diff" },
  ]);
  assert.equal(cardCrumbs(card, "", "demo", groups, FR_TONGUE)[0]?.label, "le flux");
  assert.equal(cardCrumbs(card, "x", "demo", groups, FR_TONGUE)[2]?.label, "La démo");
  assert.deepEqual(["journal", "timeline", "echange", "inconnu"].map((t) => cardCrumbs(card, "x", t, [], FR_TONGUE)[2]?.label), ["Journal", "Chronologie", "Échange", "inconnu"]);
});

test("a session of a card is drawn under its card, under its board; a board's steward under its board; a free one by its page's crumbs", () => {
  const home = { card: 39, card_title: "Fil d'Ariane", board: "self", board_name: "Self Amélioration" };
  assert.deepEqual(sessionHomeCrumbs(home, "card-39"), [
    { label: "Self Amélioration", to: "/boards/self" },
    { label: "Fil d'Ariane", to: "/cards/39" },
    { label: "card-39" },
  ]);
  assert.deepEqual(sessionHomeCrumbs({ card: 0, card_title: "", board: "self", board_name: "" }, "maitre"), [{ label: "self", to: "/boards/self" }, { label: "maitre" }]);
  assert.equal(sessionHomeCrumbs({ card: 0, card_title: "", board: "", board_name: "" }, "libre"), undefined);
  assert.equal(sessionHomeCrumbs(null, "libre"), undefined);
});

const demand = (type: string, more = {}) => ({ state: "validation", state_label: "À valider", type, type_label: type, required: true, deposited: false, missing: true, always: false, description: "", ...more });

test("a type of artifact asked for says how, and whether it is deposited, on its tab; a type nobody asked for says nothing", () => {
  const demands = [demand("shots"), demand("proto", { required: false, missing: false }), demand("plan", { deposited: true, missing: false })];
  assert.equal(cardDemandMark(demands, "shots", FR_TONGUE), "demandé · obligatoire · manquant");
  assert.equal(cardDemandMark(demands, "proto", FR_TONGUE), "demandé · facultatif · manquant");
  assert.equal(cardDemandMark(demands, "plan", FR_TONGUE), "demandé · obligatoire · déposé");
  assert.equal(cardDemandMark(demands, "demo", FR_TONGUE), "");
});

test("when a type is asked for several steps, the one still missing is the one said", () => {
  const demands = [demand("shots", { deposited: true, missing: false }), demand("shots", { state: "landing" })];
  assert.equal(cardDemandMark(demands, "shots", FR_TONGUE), "demandé · obligatoire · manquant");
});

test("a demand is told with its step, and that the board asks for the type too (a deposit after the demand is still needed)", () => {
  assert.equal(cardDemandText(demand("shots", { type_label: "Les captures" }), FR_TONGUE), "Les captures · obligatoire · manquant · pour À valider");
  assert.equal(cardDemandText(demand("shots", { type_label: "Le cadrage", deposited: true, missing: false, always: true }), FR_TONGUE), "Le cadrage · obligatoire · déposé · pour À valider · dépôt après la demande exigé aussi par le board");
});

test("a board's icon is drawn as Lucide's", () => {
  assert.equal(cardBoardIcon("rocket"), "i-lucide-rocket");
});

test("a message of the handler not read opens the talk, unless an answer or a verdict awaits, which come first; a `?vue=` is always obeyed", () => {
  const verdict = groups(shelf("framing", [3], { awaited: true }), shelf("demo", [7]));
  assert.equal(cardDefaultTab(groups(shelf("demo", [7])), true), CARD_TALK_TAB);
  assert.equal(cardDefaultTab(groups(shelf("demo", [7])), false), "demo");
  assert.equal(cardDefaultTab(verdict, true), "framing");
  assert.equal(cardDefaultTab(groups(shelf("q", [5], { form: "questionnaire", open: 1 })), true), "q");   // an answer asked comes first
  assert.equal(cardDefaultTab([], true), CARD_TALK_TAB);
  assert.equal(cardTab(undefined, groups(shelf("demo", [7])), CARD_TALK_TAB), CARD_TALK_TAB);   // the fallback the page froze when it opened
  assert.equal(cardTab("demo", groups(shelf("demo", [7])), CARD_TALK_TAB), "demo");
});

test("the pieces of a verdict are the types it is taken on, once each, as the board names them", () => {
  const g = groups(shelf("framing", [3]), shelf("prototype", [4]), shelf("demo", [7]));
  const on = (...types: string[]) => ({ deposits: types.map((type) => ({ type })) }) as never;
  assert.deepEqual(cardVerdictPieces([on("framing", "prototype"), on("framing")], g).map((p) => p.type), ["framing", "prototype"]);
  assert.deepEqual(cardVerdictPieces([on("ailleurs")], g), []);
  assert.deepEqual(cardVerdictPieces([], g), []);
  assert.equal(cardTalkUnread(3, 2), true);
  assert.equal(cardTalkUnread(2, 2), false);
  assert.equal(cardTalkUnread(undefined, 0), false);
});

test("cardArtifactPath builds the address under /cards/<n>", () => {
  assert.equal(cardArtifactPath({ id: 3 }, "framing", 2), "/cards/3/artifacts/framing/2");
  assert.equal(cardArtifactPath({ id: 3 }, "la démo", 1), "/cards/3/artifacts/la%20d%C3%A9mo/1");
});

test("cardArtifactCrumbs ends on the card with the tab, so that up keeps ?vue=", () => {
  const card = { id: 3, title: "Le flux", board: "le flux" };
  const crumbs = cardArtifactCrumbs(card, "Le Flux", "framing", "Le cadrage", 2, FR_TONGUE);
  assert.deepEqual(crumbs, [
    { label: "Le Flux", to: "/boards/le%20flux" },
    { label: "Le flux", to: "/cards/3" },
    { label: "Le cadrage", to: "/cards/3?vue=framing" },
    { label: "version 2" },
  ]);
  assert.equal(parentPath(crumbs), "/cards/3?vue=framing");
  const free = cardArtifactCrumbs({ ...card, board: "" }, "", "framing", "Le cadrage", 1, FR_TONGUE);
  assert.deepEqual(free.map((c) => c.label), ["Observabilité", "Cartes", "Le flux", "Le cadrage", "version 1"]);
  assert.equal(parentPath(free), "/cards/3?vue=framing");
});

test("every form has a page of its own but a link, which only points elsewhere", () => {
  assert.deepEqual(["file", "captures", "link", "prototype", "questionnaire"].map((form) => cardArtifactHasPage({ form })), [true, true, false, true, true]);
});

test("author message cites type, version and name", () => {
  assert.equal(cardAuthorMessage({ id: 77 }, "framing", 2, "cadrage.md", FR_TONGUE), "À propos de ton artefact « cadrage.md » (framing, version 2, carte 77) : ");
});

test("a video's playing time reads m:ss, h:mm:ss from an hour, and nothing before the first second", () => {
  assert.deepEqual([cardVideoAt(83), cardVideoAt(83.9), cardVideoAt(5), cardVideoAt(3600), cardVideoAt(3725)], ["1:23", "1:23", "0:05", "1:00:00", "1:02:05"]);
  assert.deepEqual([cardVideoAt(0), cardVideoAt(0.4), cardVideoAt(Number.NaN), cardVideoAt(-3)], ["", "", "", ""]);
});

// ---- the rail

test("an artifact is a video by its name, never an image or a text", () => {
  assert.equal(cardArtifactIsVideo({ name: "parcours.MP4" }), true);
  assert.equal(cardArtifactIsVideo({ name: "parcours.webm" }), true);
  assert.equal(cardArtifactIsVideo({ name: "demo.gif" }), false);
  assert.equal(cardArtifactIsVideo({ name: "cadrage.md" }), false);
});

test("the version shown is the one asked for when the type has it, else the newest, with no error", () => {
  const versions = [{ n: 1 }, { n: 2 }, { n: 3 }];
  assert.equal(cardVersionShown(undefined, versions), 3);
  assert.equal(cardVersionShown("1", versions), 1);
  assert.equal(cardVersionShown(["2", "1"], versions), 3, "an array is not a version");
  for (const bad of ["9", "0", "x", "", "1.5", null]) assert.equal(cardVersionShown(bad, versions), 3, String(bad));
  assert.equal(cardVersionShown(2, versions), 2, "a number, as the page gives it");
  assert.equal(cardVersionShown(9, versions), 3);
  assert.equal(cardVersionShown("1", []), 0, "nothing deposited");
});

test("the version shown is pinned to the newest known when the page opened, so that a version that arrives moves nothing", () => {
  const versions = [{ n: 1 }, { n: 2 }, { n: 3 }];
  assert.equal(cardVersionShown(undefined, versions, 2), 2);
  assert.equal(cardVersionShown("x", versions, 2), 2, "an unreadable ask falls back to the pinned one");
  assert.equal(cardVersionShown("1", versions, 2), 1, "what is asked wins");
  assert.equal(cardVersionShown("3", versions, 2), 3);
  assert.equal(cardVersionShown(undefined, versions, 9), 3, "a known version the type does not have is the newest");
  assert.equal(cardVersionShown(undefined, versions, 0), 3);
});

test("the fresh versions are those numbered above the newest known", () => {
  const versions = [{ n: 1 }, { n: 2 }, { n: 3 }];
  assert.deepEqual(cardVersionsFresh(versions, 1), [2, 3]);
  assert.deepEqual(cardVersionsFresh(versions, 3), []);
  assert.deepEqual(cardVersionsFresh(versions, 0), [], "nothing is known yet, nothing is new");
});

test("a version is ok when its decision is green, bad when it is not, awaited when it is the current one and a decision awaits", () => {
  const decided = (green: boolean) => ({ n: 1, decision: { green } }) as never;
  const open = { n: 2, decision: null } as never;
  assert.equal(cardVersionState({ awaited: false, versions: [] }, decided(true)), "ok");
  assert.equal(cardVersionState({ awaited: true, versions: [] }, decided(false)), "bad");
  assert.equal(cardVersionState({ awaited: true, versions: [{ n: 1 }, { n: 2 }] }, open), "awaited");
  assert.equal(cardVersionState({ awaited: true, versions: [{ n: 1 }, { n: 2 }] }, { n: 1, decision: null } as never), undefined, "an older version awaits nothing");
  assert.equal(cardVersionState({ awaited: false, versions: [{ n: 2 }] }, open), undefined);
});

test("only an SVG follows the palette: the rasters, a Mermaid source and a lookalike do not", () => {
  assert.deepEqual(["archi.svg", "ARCHI.SVG", "a.png", "a.jpg", "a.webp", "archi.mmd", "svg", "a.svg.png"].map((name) => cardArtifactIsSvg({ name })), [true, true, false, false, false, false, false, false]);
});

const wide = QUESTIONS_WIDE.versions[0]!.deposits[0]!;

const keys = ["12:a", "12:b", "12:c"];

test("a wider context is kept open by the deposit and the question it belongs to", () => {
  assert.equal(cardContextKey({ id: 12 }, { id: "mobile" }), "12:mobile");
  assert.deepEqual(cardContextKeys(wide), ["12:mobile"]);   // only the question that has a background
  assert.deepEqual(cardContextKeys(QUESTIONS.versions[0]!.deposits[0]!), []);
});

test("the key unfolds every wider context when one is folded, and folds them all otherwise", () => {
  assert.deepEqual([...cardContextsToggled(new Set(), keys)].sort(), keys);   // all folded
  assert.deepEqual([...cardContextsToggled(new Set(["12:b"]), keys)].sort(), keys);   // mixed: unfold all
  assert.deepEqual([...cardContextsToggled(new Set(keys), keys)], []);   // all unfolded
  assert.deepEqual([...cardContextsToggled(new Set(["9:x", ...keys]), keys)], ["9:x"]);   // another deposit's stay as they were
  assert.deepEqual([...cardContextsToggled(new Set(["9:x"]), [])], ["9:x"]);   // no key: nothing moves
});

test("the current deposit is the last one of the last version, of a questionnaire only", () => {
  assert.equal(cardContextDeposit(QUESTIONS_WIDE)?.id, 12);
  const more = { ...QUESTIONS_WIDE, versions: [...QUESTIONS_WIDE.versions, { ...QUESTIONS_WIDE.versions[0]!, n: 2, deposits: [{ ...wide, id: 15 }, { ...wide, id: 16 }] }] };
  assert.equal(cardContextDeposit(more)?.id, 16);
  assert.equal(cardContextDeposit({ ...QUESTIONS_WIDE, form: "file" }), undefined);
  assert.equal(cardContextDeposit(undefined), undefined);
});

test("a dag's box open is the deposit its wider contexts are unfolded on: the questions of that box, none when no box is open", () => {
  assert.equal(cardContextDeposit(DAG), undefined);
  assert.equal(cardContextDeposit(DAG, "nowhere"), undefined);
  const open = cardContextDeposit(DAG, "donnees");
  assert.deepEqual([open?.id, open?.questions.map((q) => q.id)], [40, ["donnees1", "donnees2", "donnees3"]]);
});

test("the verdicts the Director may take ahead are offered by what he would not wait for", () => {
  assert.equal(cardAheadText(true, FR_TONGUE), "Trancher sans attendre les réponses");
  assert.equal(cardAheadText(false, FR_TONGUE), "Trancher sans attendre le nouveau dépôt");
});

test("cardTabPath opens the card on a type's tab, the type encoded", () => {
  assert.equal(cardTabPath({ id: 12 }, "plan"), "/cards/12?vue=plan");
  assert.equal(cardTabPath({ id: 12 }, "a b/c"), "/cards/12?vue=a%20b%2Fc");
});

const OK = { id: "ok", label: "Validé", green: true, note: false }, FIX = { id: "fix", label: "Corriger", green: false, note: true }, BACK = { id: "back", label: "Reprendre", green: false, note: false };

test("the consequences say, per option, what its data says: the way it opens, the note it takes", () => {
  const [ok, fix, back] = cardConsequences([OK, FIX, BACK], FR_TONGUE);
  assert.deepEqual([ok!.id, ok!.label], ["ok", "Validé"]);
  assert.equal(ok!.text, "Ouvre la suite. Note facultative.");
  assert.equal(fix!.text, "Renvoie au handler avec la note ; le verdict sera redemandé après un nouveau dépôt. Note requise.");
  assert.equal(back!.text, "Renvoie au handler avec la note ; le verdict sera redemandé après un nouveau dépôt. Note facultative.");
  assert.equal(cardConsequences([{ ...OK, note: true }], FR_TONGUE)[0]!.text, "Ouvre la suite. Note requise.");
  assert.deepEqual(cardConsequences([], FR_TONGUE), []);
});

test("a decision is taken on a piece: its type's label and version, the deposit's time and author; none without a deposit", () => {
  const demo = DEMO.versions[0]!;
  const on = cardDecisionOn({ deposits: demo.deposits }, [{ label: "Revue", types: [DEMO] }]);
  assert.deepEqual(on, { type: "demo", label: "La démo", n: 1, at: demo.deposits.at(-1)!.at, by: demo.deposits.at(-1)!.actor_name });
  assert.equal(cardDecisionOn({ deposits: [] }, [{ label: "Revue", types: [DEMO] }]), null);
  assert.equal(cardDecisionOn({ deposits: demo.deposits }, []), null);   // a type its card no longer shows
});

test("`?vue=metrics` opens the measure, as the other views of the page; a view the card does not have falls back", () => {
  assert.equal(CARD_METRICS_TAB, "metrics");
  assert.equal(cardTab("metrics", []), "metrics");
  assert.equal(cardTab("nope", [], "journal"), "journal");
});

test("a green option names the stage it opens, read in the course; an option that goes back, or a decision the course does not know, says only what its data says", () => {
  const opens = cardOpensStages(COURSE);
  assert.deepEqual(opens, { framing: "Construction" }, "the stage the card is in is not one it opens");
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "Construction")[0]!.text, "Ouvre l'étape « Construction ». Note facultative.");
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "Construction")[1]!.text, cardConsequences([OK, FIX], FR_TONGUE)[1]!.text);
  assert.equal(cardConsequences([OK], FR_TONGUE)[0]!.text, "Ouvre la suite. Note facultative.");
});

test("a decision that opens the stage the card is already in says where the way goes on from it, as the course names it, or nothing of its own", () => {
  const landing = (label: string) => COURSE.map((g) => (g.stage === "validation" ? { ...g, steps: [g.steps[0]!, { ...g.steps[1]!, label }] } : g));
  const lands = cardLandings(landing("Atterrissage"));
  assert.deepEqual(lands, { validation: "Atterrissage" });
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "", lands.validation)[0]!.text, "Valide ; la suite part à « Atterrissage ». Note facultative.");
  assert.equal(cardConsequences([OK, FIX], FR_TONGUE, "", lands.validation)[1]!.text, cardConsequences([OK, FIX], FR_TONGUE)[1]!.text);
  const unknown = cardLandings(COURSE.map((g) => (g.stage === "validation" ? { ...g, steps: [g.steps[0]!] } : g)));
  assert.deepEqual(unknown, { validation: "" });
  assert.equal(cardConsequences([OK], FR_TONGUE, "", unknown.validation)[0]!.text, "Note facultative.", "nothing invented");
});

const SOURCE = { repository: "app", clone: "/c/app", head: "card-7", base: "origin/HEAD", source: "default" as const, copied: false, missing: "" as const, missing_from: "" as const, looked: [], files: 0, added: 0, removed: 0, fetched_at: "", pull: 0, pull_state: "", pull_url: "", stale: false };

test("the diff's warning counts the repositories without a base or a clone, never one without a head", () => {
  assert.equal(cardDiffWarned([]), 0);
  assert.equal(cardDiffWarned([SOURCE, { ...SOURCE, missing: "head" }]), 0);
  assert.equal(cardDiffWarned([{ ...SOURCE, missing: "base" }, { ...SOURCE, missing: "clone" }, { ...SOURCE, missing: "head" }, SOURCE]), 2);
});
