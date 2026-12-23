import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { AgentPreview } from "../../utils/library.ts";
import TemplateScreen from "./TemplateScreen.vue";

const screen = {
  word: "ravel", source: "acme/s", version: "abc1234", text: 'instructions = "Tu es Ravel."\nmodel = "opus"\n',
  model: "opus", effort: "high", allowed_tools: ["Bash(debussy *)", "Read"], disallowed_tools: ["WebFetch"], owns: ["repo:docs"],
  skills: ["tdd", "pr", "ci"],
  skills_needed: [{ name: "tdd", state: "to_pin", source: "acme/s", version: "abc1234" }, { name: "pr", state: "here", source: "", version: "" }, { name: "ci", state: "unknown", source: "", version: "" }],
  commands: [{ agent: "ravel", command: "debussy agent show", words: ["agent", "show"], options: ["--id"], wrong: "" }],
  face: "avatars/ravel.png", face_missing: true, face_offer: "ravel.png",
} as AgentPreview;

const mounted = (more: Partial<AgentPreview> = {}) => mount(TemplateScreen, { open: true, screen: { ...screen, ...more }, error: "" });

test("the screen says what the agent grants and asks before the file whole: model, tools, paths, skills (to pin and unknown marked), face", async () => {
  const { find, findAll } = await mounted();
  const text = find("[data-test=template-screen]")!.textContent!;
  assert.match(text, /ravel[\s\S]*acme\/s[\s\S]*abc1234/);
  assert.match(text, /opus[\s\S]*high/);
  assert.match(text, /Bash\(debussy \*\)[\s\S]*Read/);
  assert.match(text, /WebFetch/);
  assert.match(text, /repo:docs/);
  assert.equal(findAll("[data-test=screen-skill-to-pin]").length, 1);
  assert.match(find("[data-test=screen-skill-to-pin]")!.textContent!, /tdd[\s\S]*à épingler[\s\S]*abc1234/);
  assert.equal(findAll("[data-test=screen-skill-unknown]").length, 1);
  assert.match(find("[data-test=screen-skill-unknown]")!.textContent!, /ci[\s\S]*inconnu/);
  assert.match(find("[data-test=screen-text]")!.textContent!, /instructions = "Tu es Ravel\."/);
});

test("with every command existing, Pull is open and emits the pull; the page holds the word, the source and the version shown", async () => {
  const { find, emitted } = await mounted();
  assert.equal(find("[data-test=screen-wrong]"), null);
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, false);
  find("form")!.dispatchEvent(new Event("submit", { cancelable: true }));
  assert.deepEqual(emitted.pull, [[]]);
});

test("a command the CLI lacks is shown with why and Pull is disabled", async () => {
  const { find } = await mounted({ commands: [{ agent: "ravel", command: "debussy agent shw", words: ["agent", "shw"], options: [], wrong: "no command `debussy agent shw`" }] });
  assert.match(find("[data-test=screen-wrong]")!.textContent!, /debussy agent shw[\s\S]*no command/);
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
  assert.ok(find("[data-test=screen-blocked]"));
});

test("a face the instance lacks and a source offers gives a button that pulls that avatar alone, an act of its own", async () => {
  const { find, emitted } = await mounted();
  (find("[data-test=screen-pull-avatar]") as HTMLButtonElement).click();
  assert.deepEqual(emitted.avatar, [["ravel.png"]]);
  assert.equal(emitted.pull, undefined);
});

test("no button for a face the instance holds, nor for one no source offers", async () => {
  const held = await mounted({ face_missing: false, face_offer: "" });
  assert.equal(held.find("[data-test=screen-pull-avatar]"), null);
  const none = await mounted({ face_missing: true, face_offer: "" });
  assert.equal(none.find("[data-test=screen-pull-avatar]"), null);
  assert.match(none.find("[data-test=template-screen]")!.textContent!, /ne l'offre/);
});

test("once the agent is pulled, the screen offers to cast a persona on it with a link to its page, and Pull is closed; nothing is cast", async () => {
  const { find, emitted } = await mount(TemplateScreen, { open: true, screen, error: "", pulled: "a1b2c3" });
  const link = find("[data-test=screen-associate]") as HTMLAnchorElement;
  assert.match(link.textContent!, /Lui associer une persona/);
  assert.match(link.getAttribute("href") ?? "", /\/agents\/a1b2c3\?persona=pick/);
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
  assert.equal(emitted.cast, undefined);
});

test("before any pull, no persona is offered", async () => {
  const { find } = await mounted();
  assert.equal(find("[data-test=screen-associate]"), null);
});

test("a skill to plug has a button per source the agent names, which emits plug(source) and pulls nothing", async () => {
  const { find, findAll, emitted } = await mounted({ skills_needed: [{ name: "pr", state: "to_plug", source: "", version: "", sources: ["a/x", "b/y"] }] });
  assert.match(find("[data-test=screen-skill-to-plug]")!.textContent!, /pr[\s\S]*à brancher/);
  const buttons = findAll("[data-test=screen-plug]") as HTMLButtonElement[];
  assert.deepEqual(buttons.map((b) => b.textContent!.trim()), ["Brancher a/x", "Brancher b/y"]);
  buttons[0]!.click();
  assert.deepEqual(emitted.plug, [["a/x"]]);
  assert.equal(emitted.pull, undefined);
});

test("a template an agent already serves shows what separates them, and cannot be pulled", async () => {
  const gap = ["--- agents/a1.toml", "+++ acme/s", '-model = "opus"', '+model = "sonnet"'];
  const { find } = await mount(TemplateScreen, { open: true, screen: { ...screen, gap }, error: "", held: "Maurice" });
  assert.match(find("[data-test=screen-held]")!.textContent!, /sépare Maurice/);
  assert.doesNotMatch(find("[data-test=template-screen]")!.textContent!, /sera écrit/);
  assert.match(find("[data-test=screen-gap]")!.textContent!, /model = "sonnet"/);
  assert.equal((find("button[type=submit]") as HTMLButtonElement).disabled, true);
  const same = await mount(TemplateScreen, { open: true, screen: { ...screen, gap: [] }, error: "", held: "Maurice" });
  assert.match(same.find("[data-test=screen-held]")!.textContent!, /Maurice est identique/);
});
