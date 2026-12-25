import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { dayNetwork } from "../../utils/boardDay.ts";
import { dayLine as line, dayCall, BOARDS, DAY } from "../../test/day.ts";
import DaySide from "./DaySide.vue";

const PR = { name: "PR", label: "PR", url: "https://github.com/acme/forge/pull/4", form: "link" } as never;
const net = dayNetwork(DAY, [line(1, { kind: "comment", text: "première" }), line(2, { at: `${DAY}T10:00:00Z`, role: "attaches", kind: "artifact", text: "la PR", file: PR })], BOARDS);
const side = (selected: string | null, i = 1) => mount(DaySide, { net, i, day: DAY, director: null, selected });
const links = (s: Awaited<ReturnType<typeof side>>) => [...s.findAll("a")].map((a) => [a.textContent!.trim(), a.getAttribute("href")]);

test("with nothing chosen, the panel says the minute and writes its lines, a card a button away", async () => {
  const s = await side(null);
  assert.equal(s.findAll("[data-test=day-row]").length, 1);
  assert.match(s.find("[data-test=day-row]")!.textContent!, /Ada.*la PR/);
  (s.find("[data-test=day-row] button") as HTMLElement).click();
  assert.deepEqual(s.emitted.select, [["c:1"]]);
});

test("a chosen card shows its lines and leads to it, an agent to their page, a repository nowhere", async () => {
  const card = await side("c:1");
  assert.equal(card.findAll("[data-test=day-row]").length, 2);
  assert.match(card.find("h2")!.textContent!, /Une carte/);
  assert.deepEqual(links(card), [["Ouvrir la carte", "/cards/1"]]);
  assert.deepEqual(links(await side("a:ada")), [["Ouvrir sa page", "/agents/ada"]]);
  const repo = await side("r:acme/forge");
  assert.equal(repo.find("h2")!.textContent, "forge");
  assert.deepEqual(links(repo), []);
});

test("the close button and Escape let the choice go; a node not born yet at this minute shows nothing of it", async () => {
  const s = await side("c:1");
  (s.find("[data-test=day-close]") as HTMLElement).click();
  s.find("section")!.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
  assert.deepEqual(s.emitted.select, [[null], [null]]);
  assert.equal((await side("r:acme/forge", 0)).find("h2"), null);
});

test("a card keeps its state under more lines than the panel shows", async () => {
  const lines = [line(1, { role: "moves", state_label: "En cours" }), ...Array.from({ length: 70 }, (_, k) => line(k + 2))];
  const s = await mount(DaySide, { net: dayNetwork(DAY, lines, BOARDS), i: 0, day: DAY, director: null, selected: "c:1" });
  assert.match(s.find("p")!.textContent!, /En cours/);
});

test("a chosen skill or server counts its calls, names who called it and has no page", async () => {
  const of = dayNetwork(DAY, [line(1)], BOARDS, [dayCall({ skills: { "debussy:tdd": 2 }, servers: { github: 1 } })]);
  for (const [id, said] of [["s:debussy:tdd", /Skill · 2 appels/], ["m:github", /Serveur MCP · 1 appel/]] as const) {
    const s = await mount(DaySide, { net: of, i: 0, day: DAY, director: null, selected: id });
    assert.match(s.find(".day-side__pick p")!.textContent!, said);
    assert.match(s.find(".day-side__who")!.textContent!, /Ada/);
    assert.deepEqual(links(s), []);
    assert.equal(s.findAll(".day-side__row").length, 0);
  }
  const agent = await mount(DaySide, { net: of, i: 0, day: DAY, director: null, selected: "a:ada" });
  assert.match(agent.find(".day-side__pick p")!.textContent!, /^1 ligne · 1 carte$/);
});
