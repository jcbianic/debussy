import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { tk } from "./i18n.ts";
import { extensionEntries } from "./nav.ts";
import { CONSOLE_COMMANDS, announced, catalogueSections, commandKbds, consoleCommands, consoleSpecs, extensionCommands, extensionSpecs, keyCatalogue, pageCommands, goCommand, goId, kbds, keymap, paletteGroups, shortcutKey, shortcuts, symbolUnderAlt, typing, whileTyping, navWithKeys, type Command } from "./keys.ts";
const FR_TONGUE = tongueOf("fr");

const ran: string[] = [];
const french = tongueOf("fr");
const command = (id: string, keys?: string[], group: Command["group"] = "console"): Command => ({ id, label: id, group, keys, run: () => ran.push(id) });

test("the command that goes to a page is named by its address, dotted, and goes there", () => {
  assert.equal(goId("/sessions"), "go.sessions");
  assert.equal(goId("/observability/host"), "go.observability.host");
  assert.equal(goId("/boards/flux"), "go.boards.flux");
  const went: string[] = [];
  const c = goCommand({ to: "/instance", label: "Instance", icon: "i-lucide-box", keys: ["g i"] }, (to) => went.push(to));
  assert.deepEqual({ ...c, run: undefined }, { id: "go.instance", label: "Instance", group: "go", icon: "i-lucide-box", keys: ["g i"], run: undefined });
  c.run();
  assert.deepEqual(went, ["/instance"]);
});

test("a destination that names its command keeps that id, whatever its address; the instance's keys for it follow", () => {
  const sessions = { to: "/observability/sessions", command: "go.sessions", label: "Sessions", keys: ["g s"] };
  const went: string[] = [];
  const c = goCommand(sessions, (to) => went.push(to));
  assert.equal(c.id, "go.sessions");
  c.run();
  assert.deepEqual(went, ["/observability/sessions"]);
  assert.equal(goCommand({ to: "/observability/host", label: "Machine" }, () => {}).id, "go.observability.host");
  assert.equal(goId("/observability/host"), "go.observability.host");
  assert.deepEqual(navWithKeys([sessions], keymap([command("go.sessions", ["g s"], "go")])).map((i) => i.keys), [["g s"]]);
  const chosen = keymap([command("go.sessions", ["g s"], "go"), command("go.other", ["g x"], "go")], { "go.sessions": ["g x"] });
  assert.deepEqual(chosen.map((k) => [k.id, k.keys]), [["go.sessions", ["g x"]], ["go.other", []]]);
  assert.deepEqual(navWithKeys([sessions], chosen).map((i) => i.keys), [["g x"]]);
});

test("each command keeps its own keys while the instance chooses nothing", () => {
  const bound = keymap([command("palette", ["meta+k", "?"]), command("go.sessions", ["g s"]), command("up")]);
  assert.deepEqual(bound.map((c) => [c.id, c.keys]), [["palette", ["meta+k", "?"]], ["go.sessions", ["g s"]], ["up", []]]);
});

test("the instance's keys replace a command's own, it may give it none, and a key it gives one is taken from the others", () => {
  const commands = [command("palette", ["meta+k", "?"]), command("go.sessions", ["g s"]), command("go.instance", ["g i"])];
  const bound = keymap(commands, { "go.instance": ["g s", "meta+i"], palette: [] });
  assert.deepEqual(bound.map((c) => [c.id, c.keys]), [["palette", []], ["go.sessions", []], ["go.instance", ["g s", "meta+i"]]]);
});

test("a command the console does not have here is no matter: its keys stay free (a page's commands exist on their page only)", () => {
  const bound = keymap([command("go.sessions", ["g s"])], { "session.tree": ["g s"], "go.nowhere": ["x"] });
  assert.deepEqual(bound.map((c) => [c.id, c.keys]), [["go.sessions", ["g s"]]]);
});

test("a key two commands claim of their own goes to the first: the page's, listed before the console's", () => {
  const bound = keymap([command("session.chat", ["c", "u"], "page"), command("up", ["u"])]);
  assert.deepEqual(bound.map((c) => [c.id, c.keys]), [["session.chat", ["c", "u"]], ["up", []]]);
});

test("defineShortcuts reads a chord with underscores and two keys with a dash; a modified chord acts while typing, a plain key never", () => {
  assert.deepEqual(["meta+k", "ctrl+shift+b", "?", "g s", "meta+-", "escape"].map(shortcutKey), ["meta_k", "ctrl_shift_b", "?", "g-s", "meta_-", "escape"]);
  assert.deepEqual(["meta+k", "alt+1", "ctrl+shift+b", "shift+a", "?", "g s", "/"].map(whileTyping), [true, true, true, false, false, false, false]);
  ran.length = 0;
  const bound = keymap([command("palette", ["meta+k", "?"]), command("go.sessions", ["g s"]), command("up")]);
  const config = shortcuts(bound);
  assert.deepEqual(Object.keys(config), ["meta_k", "?", "g-s"]);
  assert.deepEqual([config.meta_k!.usingInput, config["?"]!.usingInput, config["g-s"]!.usingInput], [true, false, false]);
  config["g-s"]!.handler();
  assert.deepEqual(ran, ["go.sessions"]);
});

test("a command announced says what it is and how it was asked, then runs; the others it leaves alone", () => {
  ran.length = 0;
  const said: unknown[] = [];
  const say = (e: unknown) => { said.push(e); ran.push("said"); };
  const palette = announced(command("go.sessions", ["g s"]), "palette", say);
  assert.deepEqual([palette.id, palette.keys], ["go.sessions", ["g s"]]);
  palette.run();
  assert.deepEqual(said, [{ type: "command", id: "go.sessions", via: "palette" }]);
  assert.deepEqual(ran, ["said", "go.sessions"], "it says before it acts");
});

test("the shortcuts of an announced list say before they run, one event per press", () => {
  ran.length = 0;
  const said: unknown[] = [];
  const say = (e: unknown) => { said.push(e); ran.push("said"); };
  const config = shortcuts(keymap([command("palette", ["meta+k"]), command("go.sessions", ["g s"])]).map((c) => announced(c, "key", say)));
  config["g-s"]!.handler();
  config.meta_k!.handler();
  assert.deepEqual(said, [{ type: "command", id: "go.sessions", via: "key" }, { type: "command", id: "palette", via: "key" }]);
  assert.deepEqual(ran, ["said", "go.sessions", "said", "palette"]);
});

test("a shortcut is drawn key by key, and a tooltip shows a command's first", () => {
  assert.deepEqual(kbds("meta+shift+b"), ["meta", "shift", "B"]);
  assert.deepEqual(kbds("g s"), ["G", "S"]);
  assert.deepEqual(kbds("ctrl+?"), ["ctrl", "?"]);
  assert.deepEqual(kbds("alt+arrowleft"), ["alt", "arrowleft"]);
  assert.deepEqual(kbds("meta+-"), ["meta", "-"]);
  assert.deepEqual(kbds(undefined), []);
  const bound = keymap([command("palette", ["meta+k", "?"]), command("up")]);
  assert.deepEqual(commandKbds(bound, "palette"), ["meta", "K"]);
  assert.deepEqual(commandKbds(bound, "up"), []);
  assert.deepEqual(commandKbds(bound, "nothing"), []);
});

test("the console's commands are those it has an act for now; up is a way to go, the others its gestures", () => {
  const act = () => undefined;
  const cs = consoleCommands({ palette: act, up: act, sidebar: act }, FR_TONGUE);
  assert.deepEqual(cs.map((c) => [c.id, c.group]), [["palette", "console"], ["up", "go"], ["sidebar", "console"]]);
  assert.deepEqual(cs[0]!.keys, ["meta+k", "?"]);
});

test("the request for an evolution is a gesture of the console that exists only when the layout gives it an act (the instance has a board of its own)", () => {
  const act = () => undefined;
  const none = consoleCommands({ palette: act }, FR_TONGUE);
  assert.equal(none.find((c) => c.id === "evolution.ask"), undefined);
  const [ask] = consoleCommands({ "evolution.ask": act }, FR_TONGUE);
  assert.deepEqual([ask!.id, ask!.group, ask!.label, ask!.keys], ["evolution.ask", "console", "Demander une évolution", []]);
});

test("414:C10 « Publier le brouillon » is a gesture of the console, with no key of its own, there only when it is given an act", () => {
  const act = () => undefined;
  assert.equal(consoleCommands({ palette: act }, FR_TONGUE).find((c) => c.id === "draft.publish"), undefined);
  const [publish] = consoleCommands({ "draft.publish": act }, FR_TONGUE);
  assert.deepEqual([publish!.id, publish!.group, publish!.label, publish!.keys], ["draft.publish", "console", "Publier le brouillon", []]);
});

test("the console's own keys never collide, and the shortcut that opens the palette is ⌘K or ?", () => {
  const keys = Object.values(CONSOLE_COMMANDS).flatMap((c) => c.keys);
  assert.equal(new Set(keys).size, keys.length);
  assert.deepEqual(CONSOLE_COMMANDS.palette.keys, ["meta+k", "?"]);
  assert.deepEqual(CONSOLE_COMMANDS.sidebar.keys, ["meta+b"]);
});

test("the palette groups the commands, this page's first, then where to go and the console's, without an empty group", () => {
  const bound = keymap([command("palette", ["meta+k"]), command("go.sessions", ["g s"], "go"), command("go.account", undefined, "go")]);
  assert.deepEqual(paletteGroups(bound, FR_TONGUE), [
    { id: "go", label: "Aller à", items: [{ id: "go.sessions", label: "go.sessions", icon: undefined, kbds: ["G", "S"] }, { id: "go.account", label: "go.account", icon: undefined, kbds: [] }] },
    { id: "console", label: "Console", items: [{ id: "palette", label: "palette", icon: undefined, kbds: ["meta", "K"] }] },
  ]);
  assert.equal(paletteGroups(keymap([command("session.tree", ["a"], "page"), command("up")]), FR_TONGUE)[0]!.label, "Cette page");
});

test("the sidebar's entries carry the keys that go to them now, none when the instance took them", () => {
  const bound = keymap([command("go.sessions", ["g s"]), command("go.instance", ["g i"])], { "go.instance": [] });
  const items = [{ to: "/sessions", label: "Sessions", keys: ["g s"] }, { to: "/instance", label: "Instance", keys: ["g i"] }, { to: "/elsewhere", label: "?" }];
  assert.deepEqual(navWithKeys(items, bound).map((i) => i.keys), [["g s"], [], []]);
});

test("a page's commands act while it gives them an act: those without one are neither bound nor listed", () => {
  const declared = { page: tk("session.one"), list: [{ id: "session.chat", label: tk("session.commands.chat"), keys: ["c"] }, { id: "session.link.next", label: tk("session.commands.linkNext"), keys: ["j"] }] };
  const cs = pageCommands(declared, { "session.chat": () => ran.push("chat"), "session.link.next": undefined }, french);
  assert.deepEqual(cs.map((c) => [c.id, c.group]), [["session.chat", "page"]]);
  assert.deepEqual(pageCommands(declared, { "session.link.next": () => 0 }, french).map((c) => c.label), ["Lien suivant, dans l'arbre"]);
  assert.deepEqual(pageCommands(declared, { "session.link.next": () => 0 }, tongueOf("en")).map((c) => c.label), ["Next link, in the tree"]);
  assert.deepEqual(pageCommands(undefined, {}, french), []);
});

test("two pages of one name that share a command list it once: the board's page and its configuration, which both carry the board's commands (card 476)", () => {
  const board = tk("board.one");
  const pages = [
    { page: board, list: [{ id: "board.steward", label: tk("board.commands.steward"), keys: ["s"] }, { id: "board.clone", label: tk("board.commands.team"), keys: ["c"] }] },
    { page: board, list: [{ id: "board.steward", label: tk("board.commands.steward"), keys: ["s"] }, { id: "board.team", label: tk("board.commands.team"), keys: ["e"] }] },
  ];
  assert.deepEqual(keyCatalogue([], pages, {}, french).map((e) => [e.id, e.page]), [["board.steward", "Board"], ["board.clone", "Board"], ["board.team", "Board"]]);
});

test("the catalogue has every command, the console's gestures whether they act here or not, each page's with the keys that act there", () => {
  assert.deepEqual(consoleSpecs(FR_TONGUE).map((c) => [c.id, c.group]), [["palette", "console"], ["search", "console"], ["newCard", "console"], ["draft.publish", "console"], ["evolution.ask", "console"], ["hub", "console"], ["up", "go"], ["sidebar", "console"], ["rail", "console"], ["thread.next", "console"], ["thread.prev", "console"]]);
  const global = [{ id: "go.sessions", label: "Sessions", group: "go" as const, keys: ["g s"] }, { id: "up", label: "Remonter", group: "go" as const, keys: ["u"] }];
  const pages = [
    { page: tk("session.one"), list: [{ id: "session.chat", label: tk("session.commands.chat"), keys: ["c", "u"] }] },
    { page: tk("session.title"), list: [{ id: "sessions.page.next", label: tk("session.commands.pageNext"), keys: ["n"] }] },
  ];
  const entries = keyCatalogue(global, pages, { "go.sessions": ["g x"] }, french);
  assert.deepEqual(entries.map((e) => [e.id, e.page, e.own, e.keys, e.chosen]), [
    ["go.sessions", "", ["g s"], ["g x"], true],
    ["up", "", ["u"], ["u"], false],
    ["session.chat", "Session", ["c", "u"], ["c", "u"], false],
    ["sessions.page.next", "Sessions", ["n"], ["n"], false],
  ]);
  assert.deepEqual(entries.map((e) => e.label), ["Sessions", "Remonter", "Conversation", "Page suivante"]);
  assert.deepEqual(keyCatalogue(global, pages, {}, tongueOf("en")).slice(2).map((e) => [e.page, e.label]), [["Session", "Conversation"], ["Sessions", "Next page"]]);
  assert.deepEqual(catalogueSections(entries, FR_TONGUE).map((s) => [s.title, s.entries.map((e) => e.id)]), [
    ["Aller à", ["go.sessions", "up"]], ["Page Session", ["session.chat"]], ["Page Sessions", ["sessions.page.next"]],
  ]);
});

test("UX 95: a command several pages declare has one row, its pages listed, and says where another command takes its key", () => {
  const context = { id: "card.question.context", label: tk("card.commands.questionContext"), keys: ["c"] };
  const focus = { id: "card.focus", label: tk("card.commands.focus"), keys: ["f"] };
  const pages = [
    { page: tk("card.one"), list: [context, focus] },
    { page: tk("card.artifact"), list: [context, { id: "card.viewer.full", label: tk("card.commands.viewerFull"), keys: ["f"] }, focus] },
  ];
  const sections = catalogueSections(keyCatalogue([], pages, {}, french), french);
  assert.deepEqual(sections.map((s) => [s.title, s.entries.map((e) => e.id)]), [["Page Carte", ["card.question.context", "card.focus"]], ["Page Artefact", ["card.viewer.full"]]]);
  const [first, second] = sections[0]!.entries;
  assert.deepEqual([first!.pages, first!.differs], ["Page Carte, Page Artefact", ""]);
  const full = sections[1]!.entries[0]!;
  assert.deepEqual([second!.pages, second!.keys, second!.differs], ["Page Carte, Page Artefact", ["f"], `F sur la page Carte, prise par ${full.label} sur la page Artefact`]);
  assert.deepEqual([full.pages, full.differs], ["", ""]);
});

test("UX 95: the row keeps the keys that act somewhere, whichever page loses them, and says none where nothing takes them", () => {
  const entry = (page: string, keys: string[], id = "x") => ({ id, label: "X", group: "page" as const, page, own: ["f"], keys, chosen: false });
  const [section] = catalogueSections([entry("A", []), entry("B", ["f", "g i"])], french);
  assert.deepEqual(section!.entries.map((e) => [e.page, e.keys, e.differs]), [["A", ["f", "g i"], "F, G I sur la page B, aucune sur la page A"]]);
});

test("the console's own gestures are said in the reader's language, from their keys", () => {
  assert.equal(consoleSpecs(FR_TONGUE).find((c) => c.id === "palette")!.label, "Palette des commandes et des raccourcis");
  assert.equal(consoleSpecs(tongueOf("en")).find((c) => c.id === "palette")!.label, "Command and shortcut palette");
  assert.equal(consoleCommands({ up: () => 0 }, tongueOf("en"))[0]!.label, "Go up one level");
});

test("an extension's commands are the console's gestures: listed whatever they do now, bound once the extension gives them an act", () => {
  const declared = [{ id: "ext.act", label: tk("shell.palette.groups.go"), keys: ["meta+shift+e"] }, { id: "ext.later", label: tk("shell.palette.groups.console") }];
  assert.deepEqual(extensionSpecs(declared, FR_TONGUE).map((c) => [c.id, c.group]), [["ext.act", "console"], ["ext.later", "console"]]);
  assert.deepEqual(extensionCommands(declared, {}, FR_TONGUE), []);
  const bound = keymap(extensionCommands(declared, { "ext.act": () => ran.push("ext.act") }, FR_TONGUE));
  assert.deepEqual(bound.map((c) => [c.id, c.keys]), [["ext.act", ["meta+shift+e"]]]);
  assert.deepEqual(paletteGroups(bound, FR_TONGUE).map((g) => [g.id, g.items.map((i) => i.id)]), [["console", ["ext.act"]]]);
  assert.equal(keymap(extensionCommands(declared, { "ext.act": () => 0 }, FR_TONGUE), { "ext.act": ["meta+j"] })[0]!.keys[0], "meta+j");
  const entries = keyCatalogue([...extensionSpecs(declared, FR_TONGUE)], [], { "ext.later": ["g x"] }, french);
  assert.deepEqual(entries.map((e) => [e.id, e.keys, e.chosen]), [["ext.act", ["meta+shift+e"], false], ["ext.later", ["g x"], true]]);
  assert.equal(whileTyping("meta+shift+e"), true);
});

test("the Instance Steward's destination names its command, and its keys collide with none of the sidebar's", () => {
  const steward = { to: "/instance#instance-sessions", command: "go.instance.steward", label: "Instance Steward", keys: ["g m"] };
  const went: string[] = [];
  const c = goCommand(steward, (to) => went.push(to));
  assert.equal(c.id, "go.instance.steward");   // not the address's, which would carry its fragment
  c.run();
  assert.deepEqual(went, ["/instance#instance-sessions"]);
  const others = ["g i", "g o", "g a", "g b", "g c", "g s"];
  assert.ok(!others.includes(steward.keys[0]!));
});

test("an extension's entry is a destination like the sidebar's: its command is go.<path>, its keys the instance's to rebind by that id", () => {
  const [usage] = extensionEntries([{ extension: "usage", to: "/usage", label: tk("shell.home.title"), icon: "i-lucide-chart-no-axes-column", keys: ["g u"] }], [{ name: "usage", state: "loaded" }], FR_TONGUE);
  const went: string[] = [];
  const c = goCommand(usage!, (to) => went.push(to));
  assert.equal(c.id, "go.usage");
  c.run();
  assert.deepEqual(went, ["/usage"]);
  assert.deepEqual(keymap([c])[0]!.keys, ["g u"]);
  assert.deepEqual(keymap([c], { "go.usage": ["g j"] })[0]!.keys, ["g j"]);
});

test("in English, the palette's groups and the catalogue's sections are named in English", () => {
  const en = tongueOf("en");
  assert.equal(paletteGroups(keymap([command("session.tree", ["a"], "page")]), en)[0]!.label, "This page");
  assert.deepEqual(catalogueSections([{ id: "a", label: "A", group: "go", page: "", own: [], keys: [], chosen: false }, { id: "b", label: "B", group: "page", page: "Card", own: [], keys: [], chosen: false }], en).map((s) => s.title), ["Go to", "Card page"]);
});

const FOUND = [
  { id: 99, title: "La palette cherche", board: "self", board_name: "Self", state: "draft", state_label: "Brouillon", archived: false },
  { id: 12, title: "Vieille carte", board: "old", board_name: "Ancien", state: "done", state_label: "Fini", archived: true },
];

test("without cards, the palette's groups are what they were", () => {
  const bound = keymap([command("palette", ["meta+k"]), command("go.sessions", ["g s"], "go")]);
  assert.deepEqual(paletteGroups(bound, FR_TONGUE, []), paletteGroups(bound, FR_TONGUE));
  assert.ok(!paletteGroups(bound, FR_TONGUE).some((g) => g.id === "cards"));
});

test("with cards, a last group lists them, unfiltered by the palette's fuzzy search: #number, title, board · state, the archived marked", () => {
  const bound = keymap([command("palette", ["meta+k"])]);
  const groups = paletteGroups(bound, FR_TONGUE, FOUND);
  const last = groups.at(-1)!;
  assert.equal(last.id, "cards");
  assert.equal(last.label, "Cartes");
  assert.equal(last.ignoreFilter, true);
  assert.deepEqual(last.items.map((i) => [i.card, i.prefix, i.label, i.suffix]), [
    [99, "#99", "La palette cherche", "Self · Brouillon"],
    [12, "#12", "Vieille carte", "Ancien · Fini · archivée"],
  ]);
  assert.equal(groups[0]!.id, "console");
});

test("in English, the cards' group is « Cards » and the archived mark is English", () => {
  const last = paletteGroups(keymap([]), tongueOf("en"), FOUND).at(-1)!;
  assert.equal(last.label, "Cards");
  assert.equal(last.items[1]!.suffix, "Ancien · Fini · archived");
});

test("j and k step through the threads: gestures of the console, plain keys that do not act while typing, which the instance may choose again", () => {
  assert.deepEqual([CONSOLE_COMMANDS["thread.next"].keys, CONSOLE_COMMANDS["thread.prev"].keys], [["j"], ["k"]]);
  const tongue = { label: (k: string) => k } as Parameters<typeof consoleSpecs>[0];
  assert.deepEqual(consoleSpecs(tongue).filter((c) => c.id.startsWith("thread.")).map((c) => [c.id, c.group]), [["thread.next", "console"], ["thread.prev", "console"]]);
  const bound = keymap(consoleSpecs(tongue).map((c) => ({ ...c, run: () => {} })).filter((c) => c.id.startsWith("thread.")));
  const config = shortcuts(bound);
  assert.deepEqual([config.j!.usingInput, config.k!.usingInput], [false, false]);
  const chosen = keymap([command("thread.next", ["j"]), command("thread.prev", ["k"])], { "thread.next": ["n"] });
  assert.deepEqual(chosen.map((c) => [c.id, c.keys]), [["thread.next", ["n"]], ["thread.prev", ["k"]]]);
});

test("548:C9 a plain key does nothing while a select has the focus; a chord still acts", () => {
  ran.length = 0;
  let focus: { tagName?: string } | null = { tagName: "SELECT" };
  const config = shortcuts(keymap([command("card.next", ["arrowright"]), command("palette", ["meta+k"]), command("go.sessions", ["g s"])]), () => typing(focus));
  config.arrowright!.handler();
  config["g-s"]!.handler();
  assert.deepEqual(ran, []);
  config.meta_k!.handler();
  assert.deepEqual(ran, ["palette"]);
  focus = { tagName: "BODY" };
  config.arrowright!.handler();
  assert.deepEqual(ran, ["palette", "card.next"]);
});

const keyEvent = (key: string, more: Partial<Parameters<typeof symbolUnderAlt>[1]> = {}) => ({ key, altKey: false, ctrlKey: false, metaKey: false, altGraph: false, ...more });
const symbols = [{ ...command("card.column.next", ["}"]), keys: ["}"] }, { ...command("card.course.next", ["]"]), keys: ["]"] }, { ...command("card.pause", ["shift+p"]), keys: ["shift+p"] }, { ...command("alt.b", ["alt+b"]), keys: ["alt+b"] }, { ...command("card.decide", ["d"]), keys: ["d"] }];

test("a symbol key answers when ⌥ (Mac) or AltGr (ctrl+alt, AltGraph) makes it", () => {
  assert.equal(symbolUnderAlt(symbols, keyEvent("}", { altKey: true }))?.id, "card.column.next");
  assert.equal(symbolUnderAlt(symbols, keyEvent("]", { altKey: true, ctrlKey: true, altGraph: true }))?.id, "card.course.next");
});

test("ctrl+alt without AltGraph, and meta, never answer", () => {
  assert.equal(symbolUnderAlt(symbols, keyEvent("}", { altKey: true, ctrlKey: true })), undefined);
  assert.equal(symbolUnderAlt(symbols, keyEvent("}", { altKey: true, metaKey: true })), undefined);
});

test("a symbol without ⌥ is left to defineShortcuts: it must not fire twice", () => {
  assert.equal(symbolUnderAlt(symbols, keyEvent("}")), undefined);
});

test("a letter under ⌥, a key declared with a modifier, and a key no command has are not touched", () => {
  assert.equal(symbolUnderAlt(symbols, keyEvent("d", { altKey: true })), undefined);
  assert.equal(symbolUnderAlt(symbols, keyEvent("b", { altKey: true })), undefined);
  assert.equal(symbolUnderAlt(symbols, keyEvent("P", { altKey: true })), undefined);
  assert.equal(symbolUnderAlt(symbols, keyEvent("{", { altKey: true })), undefined);
});

test("nothing answers while the Director types in a field", () => {
  assert.equal(typing({ tagName: "INPUT" }), true);
  assert.equal(typing({ tagName: "TEXTAREA" }), true);
  assert.equal(typing({ tagName: "DIV", isContentEditable: true }), true);
  assert.equal(typing({ tagName: "DIV" }), false);
  assert.equal(typing(null), false);
});
