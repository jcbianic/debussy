import { test } from "node:test";
import assert from "node:assert/strict";
import { CONSOLE_COMMANDS, commandKbds, consoleCommands, goCommand, goId, kbds, keymap, paletteGroups, shortcutKey, shortcuts, whileTyping, navWithKeys, type Command } from "./keys.ts";

const ran: string[] = [];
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
