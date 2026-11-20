import { test } from "node:test";
import assert from "node:assert/strict";
import { tongueOf } from "../../test/i18n.ts";
import { tk } from "./i18n.ts";
import { CONSOLE_COMMANDS, catalogueSections, commandKbds, consoleCommands, consoleSpecs, extensionCommands, extensionSpecs, keyCatalogue, pageCommands, goCommand, goId, kbds, keymap, paletteGroups, shortcutKey, shortcuts, whileTyping, navWithKeys, type Command } from "./keys.ts";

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
  const cs = consoleCommands({ palette: act, up: act, sidebar: act });
  assert.deepEqual(cs.map((c) => [c.id, c.group]), [["palette", "console"], ["up", "go"], ["sidebar", "console"]]);
  assert.deepEqual(cs[0]!.keys, ["meta+k", "?"]);
});

test("the console's own keys never collide, and the shortcut that opens the palette is ⌘K or ?", () => {
  const keys = Object.values(CONSOLE_COMMANDS).flatMap((c) => c.keys);
  assert.equal(new Set(keys).size, keys.length);
  assert.deepEqual(CONSOLE_COMMANDS.palette.keys, ["meta+k", "?"]);
  assert.deepEqual(CONSOLE_COMMANDS.sidebar.keys, ["meta+b"]);
});

test("the palette groups the commands, this page's first, then where to go and the console's, without an empty group", () => {
  const bound = keymap([command("palette", ["meta+k"]), command("go.sessions", ["g s"], "go"), command("go.account", undefined, "go")]);
  assert.deepEqual(paletteGroups(bound), [
    { id: "go", label: "Aller à", items: [{ id: "go.sessions", label: "go.sessions", icon: undefined, kbds: ["G", "S"] }, { id: "go.account", label: "go.account", icon: undefined, kbds: [] }] },
    { id: "console", label: "Console", items: [{ id: "palette", label: "palette", icon: undefined, kbds: ["meta", "K"] }] },
  ]);
  assert.equal(paletteGroups(keymap([command("session.tree", ["a"], "page"), command("up")]))[0]!.label, "Cette page");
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

test("the catalogue has every command, the console's gestures whether they act here or not, each page's with the keys that act there", () => {
  assert.deepEqual(consoleSpecs().map((c) => [c.id, c.group]), [["palette", "console"], ["search", "console"], ["newCard", "console"], ["up", "go"], ["sidebar", "console"], ["rail", "console"]]);
  const global = [{ id: "go.sessions", label: "Sessions", group: "go" as const, keys: ["g s"] }, { id: "up", label: "Remonter", group: "go" as const, keys: ["u"] }];
  const pages = [
    { page: tk("session.one"), list: [{ id: "session.chat", label: tk("session.commands.chat"), keys: ["c", "u"] }] },
    { page: tk("session.title"), list: [{ id: "sessions.page.next", label: tk("session.commands.pageNext"), keys: ["n"] }] },
  ];
  const entries = keyCatalogue(global, pages, { "go.sessions": ["g x"] }, french);
  assert.deepEqual(entries.map((e) => [e.id, e.page, e.own, e.keys, e.chosen]), [
    ["go.sessions", "", ["g s"], ["g x"], true],
    ["up", "", ["u"], ["u"], false],   // everywhere « u » goes up…
    ["session.chat", "Session", ["c", "u"], ["c", "u"], false],   // …but on a session's page, the page's command takes it first
    ["sessions.page.next", "Sessions", ["n"], ["n"], false],
  ]);
  assert.deepEqual(entries.map((e) => e.label), ["Sessions", "Remonter", "Conversation", "Page suivante"]);
  assert.deepEqual(keyCatalogue(global, pages, {}, tongueOf("en")).slice(2).map((e) => [e.page, e.label]), [["Session", "Conversation"], ["Sessions", "Next page"]]);
  assert.deepEqual(catalogueSections(entries).map((s) => [s.title, s.entries.map((e) => e.id)]), [
    ["Aller à", ["go.sessions", "up"]], ["Page Session", ["session.chat"]], ["Page Sessions", ["sessions.page.next"]],
  ]);
});

test("the console's own gestures are said in the reader's language, from their keys", () => {
  assert.equal(consoleSpecs().find((c) => c.id === "palette")!.label, "Palette des commandes et des raccourcis");
  assert.equal(consoleSpecs(tongueOf("en")).find((c) => c.id === "palette")!.label, "Command and shortcut palette");
  assert.equal(consoleCommands({ up: () => 0 }, tongueOf("en"))[0]!.label, "Go up one level");
});

test("TRANSITION (T16 removes it): an extension's label that is not a key is shown as it is, and one that is a key is said", () => {
  const declared = [{ id: "voice.dictate", label: "Dicter dans le champ actif" }, { id: "x.a", label: "shell.palette.groups.go" }];
  assert.deepEqual(extensionSpecs(declared, tongueOf("en")).map((c) => c.label), ["Dicter dans le champ actif", "Go to"]);
});

test("an extension's commands are the console's gestures: listed whatever they do now, bound once the extension gives them an act", () => {
  const declared = [{ id: "ext.act", label: "Agir", keys: ["meta+shift+e"] }, { id: "ext.later", label: "Plus tard" }];
  assert.deepEqual(extensionSpecs(declared).map((c) => [c.id, c.group]), [["ext.act", "console"], ["ext.later", "console"]]);
  assert.deepEqual(extensionCommands(declared, {}), []);  // no act: not bound, not in the palette
  const bound = keymap(extensionCommands(declared, { "ext.act": () => ran.push("ext.act") }));
  assert.deepEqual(bound.map((c) => [c.id, c.keys]), [["ext.act", ["meta+shift+e"]]]);
  assert.deepEqual(paletteGroups(bound).map((g) => [g.id, g.items.map((i) => i.id)]), [["console", ["ext.act"]]]);
  assert.equal(keymap(extensionCommands(declared, { "ext.act": () => 0 }), { "ext.act": ["meta+j"] })[0]!.keys[0], "meta+j");  // the instance's choice, by id
  const entries = keyCatalogue([...extensionSpecs(declared)], [], { "ext.later": ["g x"] }, french);
  assert.deepEqual(entries.map((e) => [e.id, e.keys, e.chosen]), [["ext.act", ["meta+shift+e"], false], ["ext.later", ["g x"], true]]);
  assert.equal(whileTyping("meta+shift+e"), true);  // a chord with a modifier acts while a field is typed in: the extension acts on that field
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

test("in English, the palette's groups and the catalogue's sections are named in English", () => {
  const en = tongueOf("en");
  assert.equal(paletteGroups(keymap([command("session.tree", ["a"], "page")]), en)[0]!.label, "This page");
  assert.deepEqual(catalogueSections([{ id: "a", label: "A", group: "go", page: "", own: [], keys: [], chosen: false }, { id: "b", label: "B", group: "page", page: "Card", own: [], keys: [], chosen: false }], en).map((s) => s.title), ["Go to", "Card page"]);
});
