import { tongueOf } from "../../../../test/i18n.ts";
import { test } from "node:test";
import assert from "node:assert/strict";
import type { BoardFile } from "./boards.ts";
import { boardHealth, boardProblemFamily, boardLine, boardAlerts, boardDockAt, boardSettings, boardTally, boardPostHolders, boardPostTally, boardReasons } from "./boardSettings.ts";

const file = (status: BoardFile["status"], problem = ""): BoardFile => ({ path: "/i/boards/b.toml", status, problem, text: "" });
const board = (more = {}) => ({ problem: "", ...more });
const health = (f: BoardFile | null, more = {}, dirty = false, refused = "", stale = false) => boardHealth({ file: f, board: board(more), dirty, refused, stale });

test("a file that reads and a definition alike are healthy, with nothing to say", () => {
  assert.deepEqual(health(file("same")), { tone: "ok", status: "same", problem: "", refused: "", draft: false, stale: false });
});

test("a file read but not adopted yet, or missing, asks for attention; an invalid one is bad, and says why", () => {
  assert.equal(health(file("changed")).tone, "warn");
  assert.equal(health(file("missing")).tone, "warn");
  const bad = health(file("invalid", "states[1].from : inconnu"));
  assert.equal(bad.tone, "bad");
  assert.equal(bad.status, "invalid");
  assert.equal(bad.problem, "states[1].from : inconnu");
});

test("an active definition that no longer reads is bad, whatever the file says", () => {
  const h = health(file("same"), { problem: "decisions : se déclare dans un type de carte" });
  assert.equal(h.tone, "bad");
  assert.equal(h.problem, "decisions : se déclare dans un type de carte");
});

test("a draft waiting for a save warns, the view still showing the active definition", () => {
  const h = health(file("same"), {}, true);
  assert.equal(h.tone, "warn");
  assert.equal(h.draft, true);
});

test("an active definition whose check was refused warns and says why; an unreadable one has no check to refuse", () => {
  const h = health(file("same"), {}, false, "agent : « zz » n'est plus déclaré");
  assert.equal(h.tone, "warn");
  assert.equal(h.refused, "agent : « zz » n'est plus déclaré");
  const bad = health(file("same"), { problem: "x" }, false, "x");
  assert.equal(bad.tone, "bad");
  assert.equal(bad.refused, "");
  assert.equal(health(file("same")).refused, "");
});

test("a file not read yet is not an alarm", () => {
  assert.equal(health(null).tone, "ok");
});

const detail = (more = {}, board = {}) => ({
  board: { post: false, problem: "", states: [{ id: "todo" }], columns: [], types: [], repositories: [], recipes: [], routines: [], presets: [], issues: [], lots: [], watch: null, tests: [], targets: [], split_parent: "", is_self: false, ...board },
  clones: [],
  ...more,
}) as unknown as Parameters<typeof boardSettings>[0];
const fam = (list: ReturnType<typeof boardSettings>, id: string) => list.find((f) => f.id === id)!;

test("the family of a place is read in one function, whatever the form of the place", () => {
  const of = boardProblemFamily;
  assert.equal(of("board"), "board");
  assert.equal(of("board.name"), "board");
  assert.equal(of("states[2]"), "states");
  assert.equal(of("states[2].sort.by"), "states");
  assert.equal(of("types[0].artifacts[1]"), "artifacts");
  assert.equal(of("artifacts"), "artifacts");
  assert.equal(of("types[0].legacy"), "types");
  assert.equal(of("routines[0].when"), "routines");
  assert.equal(of("presets[1].states.build"), "presets");
  assert.equal(of("targets.stay.landing"), "targets");
  assert.equal(of("test[0]"), "test");
  assert.equal(of("watch.pool"), "watch");
  assert.equal(of("split.parent"), "split");
  assert.equal(of("nothing.here"), null);
});

test("the line of a setting is the one of its place, 0 when the file does not declare it", () => {
  assert.equal(boardLine({ "watch.pool": 12 }, "watch.pool"), 12);
  assert.equal(boardLine({ "watch.pool": 12 }, "watch.tries"), 0);
  assert.equal(boardLine(null, "watch.pool"), 0);
});

test("the families come in the order of the file, then the two read across", () => {
  assert.deepEqual(boardSettings(detail(), {}, [], []).map((f) => f.id), ["board", "repositories", "recipes", "states", "columns", "types", "artifacts", "activity", "watch", "split", "targets", "routines", "presets", "test", "posts", "groups", "lots"]);
});

test("a table with a place is set, with its entries counted from the places; the others are by default", () => {
  const list = boardSettings(detail(), { board: 1, "board.name": 2, "states[0]": 4, "states[1]": 8, "test[0]": 20, "test[1]": 25, "watch": 30, "watch.pool": 31 }, [], []);
  assert.deepEqual([fam(list, "states").status, fam(list, "states").count, fam(list, "states").entries, fam(list, "states").line], ["set", 2, [4, 8], 4]);
  assert.deepEqual([fam(list, "test").status, fam(list, "test").count, fam(list, "test").entries], ["set", 2, [20, 25]]);
  assert.deepEqual([fam(list, "watch").status, fam(list, "watch").count, fam(list, "watch").line], ["set", 1, 30]);
  assert.deepEqual([fam(list, "targets").status, fam(list, "targets").count, fam(list, "targets").line], ["default", 0, 0]);
});

test("an absent clone or a held routine is a warning on its family", () => {
  const list = boardSettings(detail({ clones: [{ repository: "r", path: "/x", present: false, designated: true }] }), { "types[0]": 3, "repositories[0]": 9 }, [], [{ held: "paused" }] as never);
  assert.equal(fam(list, "types").status, "set");
  assert.equal(fam(list, "repositories").status, "warn");
  assert.deepEqual(fam(list, "repositories").alerts.map((a) => a.kind), ["clone"]);
  assert.equal(fam(list, "routines").status, "warn");
  assert.equal(fam(list, "states").status, "default");
});

test("UX 93: a tile to check writes why, with the repositories it is about, and one that is not says nothing", () => {
  const absent = (repository: string) => ({ repository, path: "/x", present: false, designated: false });
  const list = boardSettings(detail({ clones: [absent("product"), absent("site")] }, { repositories: [{ default: true }] }), {}, [], [{ held: "paused" }] as never);
  const { label } = tongueOf("fr");
  const why = (id: string, tongue = label) => boardReasons(fam(list, id)).map((x) => tongue(x.key, { ...x.params, n: x.n }));
  assert.deepEqual(why("repositories"), ["product, site : pas cloné ici"]);
  assert.deepEqual(why("routines"), ["une routine retenue"]);
  assert.deepEqual(why("states"), []);
  assert.deepEqual(why("repositories", tongueOf("en").label), ["product, site: not cloned here"]);
});

test("UX 93: with no `[[repositories]]` the tile says « Product », what the board works on, but nothing when there is none", () => {
  const value = (repositories: unknown[], places: Record<string, number> | null = {}, more = {}) => fam(boardSettings(detail({}, { repositories, ...more }), places, [], []), "repositories").figure.value;
  assert.equal(value([{ default: true }]), "Product");
  assert.equal(value([]), "—");
  assert.equal(value([{}, {}], { "repositories[0]": 4, "repositories[1]": 7 }), 2);
  assert.equal(value([{}], null, { problem: "decisions : x" }), "—");
});

test("UX 93: a section that is set and has no figure is read by a name, never a dash", () => {
  const list = boardSettings(detail({}, { name: "Boutique", activity: { first: "awaits", late: 0 } }), { board: 1, "activity.first": 3, split: 5, watch: 7 }, [], []);
  assert.equal(fam(list, "board").figure.value, "Boutique");
  assert.deepEqual(["activity", "split", "watch"].map((id) => fam(list, id).figure.value), ["", "", ""]);
  assert.ok(list.filter((f) => f.status === "set").every((f) => f.figure.value !== "—"));
});

test("a routine that only waits or runs is not held back", () => {
  const list = boardSettings(detail(), { "routines[0]": 3 }, [], [{ held: "waiting" }, { held: "running" }] as never);
  assert.equal(fam(list, "routines").status, "set");
});

test("the posts are set when someone holds one, the groups when there is one", () => {
  const some = boardSettings(detail({}, { issues: [{}] }), {}, [{ posts: [{ function: "handler", post: "Idée" }] }] as never, []);
  assert.deepEqual([fam(some, "posts").status, fam(some, "posts").count, fam(some, "groups").status, fam(some, "groups").count], ["set", 1, "set", 1]);
  const none = boardSettings(detail(), {}, [{ posts: [] }] as never, []);
  assert.deepEqual([fam(none, "posts").status, fam(none, "groups").status], ["default", "default"]);
});

test("647:C1 the figure of the lots counts the open ones; the section stays set when all are put away", () => {
  const lots = (...states: string[]) => fam(boardSettings(detail({}, { lots: states.map((state, i) => ({ name: `1.${i}.0`, state })) }), {}, [], []), "lots");
  assert.deepEqual([lots("open", "landed", "abandoned").figure.value, lots("open", "landed", "abandoned").status], [1, "set"]);
  assert.deepEqual([lots("landed", "abandoned").figure.value, lots("landed", "abandoned").status], [0, "set"]);
});

test("568:C6 the lots are set when the board declares one, by default without: the ledger's, so an unreadable definition keeps them", () => {
  const some = boardSettings(detail({}, { lots: [{ name: "1.9.0", state: "open" }, { name: "1.8.0", state: "landed" }] }), {}, [], []);
  assert.deepEqual([fam(some, "lots").status, fam(some, "lots").count], ["set", 2]);
  assert.equal(fam(boardSettings(detail(), {}, [], []), "lots").status, "default");
  assert.deepEqual([fam(boardSettings(detail({}, { problem: "x", lots: [{}] }), null, [], []), "lots").status], ["set"]);
});

test("a definition that does not read marks bad the one family its problem names, leaves the others unchecked, and the two read across alone", () => {
  const list = boardSettings(detail({}, { problem: "decisions : se déclare dans un type de carte" }), null, [], []);
  assert.equal(fam(list, "types").status, "bad");
  assert.ok(list.filter((f) => f.id !== "posts" && f.id !== "groups" && f.id !== "lots" && f.id !== "types" && f.id !== "board").every((f) => f.status === "unchecked"));
  assert.equal(fam(list, "groups").status, "default");
});

test("a problem that names a place is its family's (`types[1].states[2]`, `watch.pool`); one that names none leaves every family unchecked", () => {
  assert.equal(fam(boardSettings(detail({}, { problem: "types[1].states[2] : « qa » inconnu" }), null, [], []), "types").status, "bad");
  assert.equal(fam(boardSettings(detail({}, { problem: "watch.pool : 0" }), null, [], []), "watch").status, "bad");
  const none = boardSettings(detail({}, { problem: "le fichier est vide" }), null, [], []);
  assert.ok(none.filter((f) => f.id !== "posts" && f.id !== "groups" && f.id !== "lots" && f.id !== "board").every((f) => f.status === "unchecked"));
});

test("a post's board shows its identity alone: no other family, whatever its file says", () => {
  const list = boardSettings(detail({}, { post: true, issues: [{}] }), {}, [{ posts: [{ function: "handler", post: "Idée" }] }] as never, []);
  assert.deepEqual(list.map((f) => [f.id, f.status]), [["board", "set"]]);
});

test("an unreadable definition keeps what the ledger knows: its groups are counted and set", () => {
  const list = boardSettings(detail({}, { problem: "x", issues: [{}, {}] }), null, [], []);
  assert.deepEqual([fam(list, "groups").status, fam(list, "groups").count], ["set", 2]);
});

test("a definition that reads but whose check was refused keeps its values and wears no pastille of set or default", () => {
  const list = boardSettings(detail({}, { states: [{}, {}], routines: [{}], issues: [{}] }), null, [], []);
  assert.deepEqual([fam(list, "states").status, fam(list, "states").count], ["unchecked", 2]);
  assert.deepEqual([fam(list, "watch").status, fam(list, "targets").status], ["unchecked", "unchecked"]);
  assert.equal(fam(list, "groups").status, "set");
});

test("without places, a list is counted from the view", () => {
  const list = boardSettings(detail({}, { states: [{}, {}], routines: [{}] }), null, [], []);
  assert.deepEqual([fam(list, "states").count, fam(list, "routines").count], [2, 1]);
});

test("without places, the families the view carries as a table or a value are counted from it too: tests, targets, the split, the activity", () => {
  const list = boardSettings(detail({}, { tests: [{}, {}], targets: [{}], split_parent: "epic", watch: { pool: 5, stalled: 30, steward: { agent_name: "m" } } }), null, [], []);
  assert.deepEqual(["test", "targets", "split", "activity", "watch"].map((id) => fam(list, id).count), [2, 1, 1, 1, 1]);
  assert.deepEqual(["test", "targets", "split"].map((id) => fam(boardSettings(detail(), null, [], []), id).count), [0, 0, 0]);
});

// What a tile says at a glance: a figure with its unit, and short facts; never the bare count of tables (« Identité 1 »).
const says = (f: { facts: { key: string; n?: number }[] }) => f.facts.map((x) => [x.key.replace("board.settings.facts.", ""), x.n]);
const figure = (f: { figure: { value: string | number; unit?: { key: string; n?: number } } }) => [f.figure.value, f.figure.unit?.key.replace("board.settings.figure.", ""), f.figure.unit?.n];

test("a tile's figure is what the family measures, not the number of its tables: the states counted, the delay before a card is late, the minutes before an alert", () => {
  const states = [{ start: true }, { end: "success", steward: { agent: "a" }, when: "artifact x" }, { end: "failure", steward: { agent: "b" }, when: "decision y" }, {}];
  const list = boardSettings(detail({}, { states, activity: { first: "awaits", late: 60 }, watch: { pool: 5, stalled: 30, steward: { agent_name: "milhaud" } }, targets: [{}, {}, {}], tests: [{}, {}] }), { board: 1, "states[0]": 4, "activity.late": 9, watch: 12, "targets": 14, "test[0]": 20 }, [], []);
  assert.deepEqual(figure(fam(list, "states")), [4, "states", 4]);
  assert.deepEqual(figure(fam(list, "activity")), [60, "late", undefined]);
  assert.deepEqual(figure(fam(list, "watch")), ["30m", "alert", undefined]);
  assert.deepEqual(figure(fam(list, "targets")), [3, "targets", 3]);
  assert.deepEqual(figure(fam(list, "test")), [2, "test", 2]);
  assert.deepEqual(says(fam(list, "states")), [["start", 1], ["ends", 2], ["conditions", 2], ["stewards", 2]]);
});

test("a family the file does not declare has a dash for a figure, and no fact", () => {
  const list = boardSettings(detail(), { board: 1 }, [], []);
  assert.deepEqual(figure(fam(list, "targets")), ["—", undefined, undefined]);
  assert.deepEqual(figure(fam(list, "activity")), ["—", undefined, undefined]);
  assert.deepEqual(fam(list, "split").facts, []);
});

test("a family that is not checked has a dash for a figure too", () => {
  const list = boardSettings(detail({}, { problem: "decisions : x", states: [{}, {}] }), null, [], []);
  assert.deepEqual(figure(fam(list, "states")), ["—", undefined, undefined]);
});

test("the types' facts count their decisions and their journal kinds, and no longer their artifacts", () => {
  const types = [{ artifacts: [{}, {}], decisions: [{}], journal: [] }, { artifacts: [{}], decisions: [], journal: [{}] }];
  const list = boardSettings(detail({}, { types }), { "types[0]": 3, "types[1]": 9 }, [], []);
  assert.deepEqual(figure(fam(list, "types")), [2, "types", 2]);
  assert.deepEqual(says(fam(list, "types")), [["decisions", 1], ["journal", 1]]);
});

const two = [{ artifacts: [{ id: "spec", gates: [] }, { id: "pr", gates: [] }], decisions: [], journal: [] }, { artifacts: [{ id: "pr", gates: [] }], decisions: [], journal: [] }];
const PLACED = { "types[0]": 3, "types[0].artifacts[0]": 5, "types[0].artifacts[1]": 9, "types[1]": 14, "types[1].artifacts[0]": 16 };

test("533:C9 an artifact's place belongs to the family Artefacts, its entries are the tables of every type, and the figure counts the distinct ids", () => {
  const list = boardSettings(detail({}, { types: two }), PLACED, [], []);
  assert.deepEqual([fam(list, "artifacts").status, fam(list, "artifacts").count, fam(list, "artifacts").entries, fam(list, "artifacts").line], ["set", 3, [5, 9, 16], 5]);
  assert.deepEqual(fam(list, "types").entries, [3, 14]);
  assert.deepEqual(figure(fam(list, "artifacts")), [2, "board.settings.facts.artifacts", 2]);
});

test("without the places, the artifacts' count comes from the view; without any, the family is by default", () => {
  assert.equal(fam(boardSettings(detail({}, { types: two }), null, [], []), "artifacts").count, 3);
  assert.equal(fam(boardSettings(detail({}, { types: two }), { "types[0]": 3 }, [], []), "artifacts").status, "default");
});

test("a problem on an artifact makes the family Artefacts bad and leaves Types unchecked", () => {
  const list = boardSettings(detail({}, { problem: "types[1].artifacts[0].form : inconnue", types: two }), null, [], []);
  assert.deepEqual([fam(list, "artifacts").status, fam(list, "types").status], ["bad", "unchecked"]);
  assert.equal(boardProblemFamily("artifacts : x"), "artifacts");
});

test("the tally counts the families of the file alone: those set, those by default, those to look at", () => {
  const list = boardSettings(detail({ clones: [{ repository: "r", path: "/x", present: false, designated: true }] }, { issues: [{}] }), { "states[0]": 4, "targets": 8, "repositories[0]": 9 }, [{ posts: [{ function: "handler", post: "Idée" }] }] as never, []);
  assert.deepEqual(boardTally(list), { families: 14, set: 4, default: 10 });
});

test("the alerts of every family are listed in the order of the families, each with its family and its status", () => {
  const list = boardSettings(detail({ clones: [{ repository: "docs", path: "/x", present: false, designated: false }] }), { "types[0]": 3, "repositories[0]": 9 }, [], []);
  assert.deepEqual(boardAlerts(list), [{ family: "repositories", status: "warn", kind: "clone", place: "docs" }]);
  assert.deepEqual(boardAlerts(boardSettings(detail(), {}, [], [])), []);
});

const tops = [{ id: "board", top: -300 }, { id: "repositories", top: -40 }, { id: "recipes", top: 90 }, { id: "states", top: 400 }];

test("the dock stays hidden while the detail's heading is still below the line, and shows once it has passed", () => {
  assert.deepEqual(boardDockAt(300, tops, 110), { shown: false, current: "recipes" });
  assert.equal(boardDockAt(110, tops, 110).shown, false);
  assert.equal(boardDockAt(109, tops, 110).shown, true);
});

test("the current chip is the last section whose top is at or above the line, none before the first", () => {
  assert.equal(boardDockAt(0, tops, 110).current, "recipes");
  assert.equal(boardDockAt(0, tops, 400).current, "states");
  assert.equal(boardDockAt(0, tops, -500).current, "");
  assert.equal(boardDockAt(0, [], 110).current, "");
});

test("a file that changed under a draft is a case of the same banner: it warns and says so only while the draft waits", () => {
  const same = { status: "same", path: "/b/x.toml", text: "", problem: "" } as BoardFile;
  assert.deepEqual([health(same, {}, true, "", true).tone, health(same, {}, true, "", true).stale], ["warn", true]);
  assert.equal(health(same, {}, false, "", true).stale, false);
  assert.equal(health(same, {}, true).stale, false);
});

const hold = (agent: string) => ({ function: "x", agent, agent_name: agent.toUpperCase() });
const posted = (more = {}) => ({
  steward: hold("lead"), watch: { steward: hold("lead"), pool: 5, stalled: 30, tries: 2 },
  states: [{ id: "todo", label: "", steward: hold("builder") }, { id: "build", label: "Chantier", steward: hold("builder") }],
  types: [{ id: "m", label: "Mission", handler: hold("maker") }, { id: "n", label: "", handler: hold("maker") }], ...more,
}) as unknown as Parameters<typeof boardPostHolders>[0];
const recruit = (agent: string) => ({ agent });

test("534:C4 the agent that holds the Board Steward and the watch carries two posts: board, then task, with their short and full words", () => {
  const [lead] = boardPostHolders(posted(), [recruit("lead"), recruit("builder")]);
  assert.deepEqual(lead!.posts.map((p) => p.kind), ["board", "task"]);
  assert.deepEqual(lead!.posts.map((p) => p.icon), ["i-lucide-crown", "i-lucide-eye"]);
  assert.deepEqual(lead!.posts[0]!.short, { key: "board.settings.posts.short.board" });
  assert.deepEqual(lead!.posts[1]!.short, { key: "board.settings.posts.short.task", n: 30 });
  assert.equal(lead!.posts[1]!.full.key, "board.settings.posts.task");
});

test("534:C3 the holders follow the recruits' order, a recruit with no post is left out, a state or a type with no label is said by its id", () => {
  const holders = boardPostHolders(posted(), [recruit("guest"), recruit("maker"), recruit("lead"), recruit("builder")]);
  assert.deepEqual(holders.map((h) => h.recruit.agent), ["maker", "lead", "builder"]);
  assert.deepEqual(holders[0]!.posts.map((p) => p.short), ["Mission", "n"]);
  assert.deepEqual(holders[2]!.posts.map((p) => p.short), ["todo", "Chantier"]);
  assert.deepEqual(holders[2]!.posts.map((p) => p.full.params), [{ name: "todo" }, { name: "Chantier" }]);
});

test("534:C2 the tally counts each kind with its icon, and leaves out a kind at 0 (no watch, no task)", () => {
  const tally = boardPostTally(posted());
  assert.deepEqual(tally.map((s) => [s.icon, s.n]), [["i-lucide-crown", 1], ["i-lucide-flag", 2], ["i-lucide-eye", 1], ["i-lucide-wrench", 2]]);
  assert.deepEqual(boardPostTally(posted({ watch: null })).map((s) => s.icon), ["i-lucide-crown", "i-lucide-flag", "i-lucide-wrench"]);
});

test("534:C1 the posts' tile: the figure of holders, their faces in the recruits' order, and a fact with an icon per kind; without a watch, no task", () => {
  const who = ["lead", "guest", "builder", "watcher", "maker"].map((agent) => ({ agent, agent_name: agent.toUpperCase(), has_face: agent === "lead", posts: agent === "guest" ? [] : ["x"] }));
  const board = posted();
  const d = { board: { ...detail().board, ...board }, clones: [] } as unknown as Parameters<typeof boardSettings>[0];
  const posts = fam(boardSettings(d, {}, who as never, []), "posts");
  assert.equal(posts.figure.value, 4);
  assert.deepEqual(posts.faces, [{ id: "lead", name: "LEAD", has_face: true }, { id: "builder", name: "BUILDER", has_face: false }, { id: "watcher", name: "WATCHER", has_face: false }, { id: "maker", name: "MAKER", has_face: false }]);
  assert.deepEqual(posts.facts.map((f) => [f.icon, f.n]), [["i-lucide-crown", 1], ["i-lucide-flag", 2], ["i-lucide-eye", 1], ["i-lucide-wrench", 2]]);
  const noWatch = fam(boardSettings({ ...d, board: { ...d.board, watch: null } }, {}, who as never, []), "posts");
  assert.ok(!noWatch.facts.some((f) => f.icon === "i-lucide-eye"));
});

test("533:C1 the tile's facts count the distinct artifacts a deposit asks (required) and those a demand does (demandable), all types together", () => {
  const a = (id: string, ...by: string[]) => ({ id, gates: by.map((b) => ({ by: b })) });
  const types = [{ artifacts: [a("spec", "deposit"), a("proto", "demand"), a("pr", "deposit", "verdict")], decisions: [], journal: [] }, { artifacts: [a("pr", "deposit"), a("demo", "demand", "verdict"), a("q")], decisions: [], journal: [] }];
  assert.deepEqual(says(fam(boardSettings(detail({}, { types }), PLACED, [], []), "artifacts")), [["required", 2], ["demandable", 2]]);
});

test("the tile of the activity says which cards come first, in words of the reader's language and never in the file's", () => {
  const first = (word: string) => fam(boardSettings(detail({}, { activity: { first: word, late: 60 } }), { board: 1, activity: 2 }, [], []), "activity").facts;
  const text = (word: string, tongue: ReturnType<typeof tongueOf>) => first(word).map((f) => tongue.label(f.key as never));
  assert.deepEqual([text("awaits", tongueOf("fr")), text("failed", tongueOf("fr"))], [["les cartes qui vous attendent passent d'abord"], ["les échecs passent d'abord"]]);
  assert.deepEqual([text("awaits", tongueOf("en")), text("failed", tongueOf("en"))], [["cards awaiting you come first"], ["failures come first"]]);
  assert.deepEqual(first(""), []);
});
