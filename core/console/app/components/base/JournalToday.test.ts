import { test } from "node:test";
import assert from "node:assert/strict";
import { inLanguage } from "../../../test/i18n.ts";
import { mount } from "../../../test/mount.ts";
import type { JournalDigest } from "../../utils/journal.ts";
import JournalToday from "./JournalToday.vue";

const DAY = "2026-11-09";
const DIGEST = (more: Partial<JournalDigest> = {}): JournalDigest => ({
  days: [{ day: DAY, hours: Array(24).fill(0), facts: 5, traces: 2, roles: {}, moved: ["card:42", "card:7"], green: ["card:7"], not_green: ["card:42"],
    ended: [{ owner: "card:7", owner_name: "Sept", end: "success" }, { owner: "card:9", owner_name: "Neuf", end: "failure" }], waits: 2, longest: 7800 }],
  owners: [{ owner: "card:42", owner_name: "Le tri", parent: "board:b", parent_name: "Boutique", waits: [] }, { owner: "card:7", owner_name: "Sept", parent: "board:b", parent_name: "Boutique", waits: [] }],
  waiting_now: [{ owner: "card:42", owner_name: "Le tri", since: "2026-11-09T09:00:00Z", what: ["Validation"] }],
  ...more,
});
const props = (more: Record<string, unknown> = {}) => ({ digest: DIGEST(), day: DAY, clock: () => Date.parse("2026-11-09T11:10:00Z"), ownerTo: (o: string) => `/c/${o}`, ...more });
const box = (find: (s: string) => Element | null, name: string) => find(`[data-test=journal-today-${name}]`) as HTMLElement;

test("the four boxes count who moved, the verdicts (green and sent back), who was delivered or closed, and who waits for the Director", async () => {
  const { find } = await mount(JournalToday, props());
  assert.match(box(find, "moved").textContent!, /^2\s*ont changé d'état/);
  assert.match(box(find, "verdicts").textContent!, /^2\s*verdicts.*1 vert.*1 renvoyé/);
  assert.match(box(find, "ended").textContent!, /^2\s*1 livrée.*1 fermée/);
  assert.match(box(find, "waiting").textContent!, /^1\s*vous attend maintenant.*2 attentes.*la plus longue 2 h 10/);
});

test("the numbers are links where the page says (`ownerTo`), named by their card", async () => {
  const { find } = await mount(JournalToday, props());
  const links = [...box(find, "moved").querySelectorAll("a")];
  assert.deepEqual(links.map((a) => a.textContent!.trim()), ["n° 42", "n° 7"]);
  assert.deepEqual(links.map((a) => a.getAttribute("href")), ["/c/card:42", "/c/card:7"]);
  assert.equal(links[0]!.closest("[data-tip]")!.getAttribute("data-tip"), "Le tri");
  assert.equal(find("[title]"), null);
  assert.equal(box(find, "verdicts").querySelectorAll("[data-tone=ok] a").length, 1);
  assert.equal(box(find, "verdicts").querySelectorAll("[data-tone=bad] a").length, 1);
});

test("without a link for an owner, its number is not a link", async () => {
  const { find } = await mount(JournalToday, props({ ownerTo: undefined }));
  assert.equal(find("[data-test=journal-today] a"), null);
  assert.match(box(find, "moved").textContent!, /n° 42/);
});

test("the pink box is full while someone waits, with since when, and empty (and calm) when no one does", async () => {
  const { find, set } = await mount(JournalToday, props());
  assert.equal(box(find, "waiting").getAttribute("data-empty"), null);
  assert.match(box(find, "waiting").textContent!, /depuis 2 h 10/);
  await set({ digest: DIGEST({ waiting_now: [] }) });
  assert.equal(box(find, "waiting").getAttribute("data-empty"), "true");
  assert.match(box(find, "waiting").textContent!, /^0\s*personne ne vous attend/);
});

test("a day with nothing says zero everywhere, and the glance ignores any filter: it reads the digest alone", async () => {
  const { find } = await mount(JournalToday, props({ day: "2026-11-10" }));
  assert.match(box(find, "moved").textContent!, /^0/);
  assert.match(box(find, "verdicts").textContent!, /^0/);
  assert.match(box(find, "ended").textContent!, /^0/);
});

test("the lead sentence agrees each term in French: zero and one are singular, two and more plural", async () => {
  const day = (facts: number, traces: number) => DIGEST({ days: [{ ...DIGEST().days[0]!, facts, traces }] });
  const lead = async (facts: number, traces: number) => (await mount(JournalToday, props({ digest: day(facts, traces) }))).find("header span:last-child")!.textContent!.trim();
  assert.equal(await lead(6, 3), "9 lignes, dont 3 dépôts et points d'avancement");
  assert.equal(await lead(0, 1), "1 ligne, dont 1 dépôt ou point d'avancement");
  assert.equal(await lead(1, 0), "1 ligne, dont 0 dépôt ou point d'avancement");
  assert.equal(await lead(0, 0), "0 ligne, dont 0 dépôt ou point d'avancement");
});

test("UX 92: where the page mixes boards (`titled`), a card is named by its title, its number and its board in small, its tip no native title", async () => {
  const { find } = await mount(JournalToday, props({ titled: true }));
  const [tri] = box(find, "moved").querySelectorAll(".journal-chip");
  assert.equal(tri!.querySelector("a")!.textContent, "Le tri");
  assert.equal(tri!.querySelector(".journal-chip__under")!.textContent, "n° 42 · Boutique");
  assert.equal(tri!.querySelector("[data-tip]")!.getAttribute("data-tip"), "Le tri");
  const waits = box(find, "waiting").querySelector(".journal-chip")!;
  assert.match(waits.textContent!, /^Le tri\s*· 2 h 10\s*n° 42 · Boutique$/);
  assert.equal(waits.querySelector("[data-tip]")!.getAttribute("data-tip"), "Le tri : Validation");
  assert.equal(find("[title]"), null);
  const [, unknown] = box(find, "ended").querySelectorAll(".journal-chip");   // an owner the digest does not list: no board to say
  assert.equal(unknown!.querySelector(".journal-chip__under")!.textContent, "n° 9");
});

test("UX 92: past six, a line says how many others and leads to the journal narrowed to them; without a place to lead to, it says them all", async () => {
  const moved = Array.from({ length: 14 }, (_, i) => `card:${i + 1}`);
  const many = DIGEST({ days: [{ ...DIGEST().days[0]!, moved }] });
  const { find } = await mount(JournalToday, props({ digest: many, titled: true, moreTo: (what: string) => `/journal?journal=${what}` }));
  assert.equal(box(find, "moved").querySelectorAll(".journal-chip").length, 6);
  const rest = box(find, "moved").querySelector("[data-test=journal-today-rest]")!;
  assert.equal(rest.textContent, "et 8 autres");
  assert.equal(rest.getAttribute("href"), "/journal?journal=states");
  assert.equal(box(find, "waiting").querySelector("[data-test=journal-today-rest]"), null);
  const whole = await mount(JournalToday, props({ digest: many }));
  assert.equal(box(whole.find, "moved").querySelectorAll(".journal-chip").length, 14);
});

test("one card that changed state is said in the singular, several in the plural, and the waits of the day stand apart from what waits now, in both languages", async () => {
  const said = async (moved: string[]) => {
    const { find } = await mount(JournalToday, props({ digest: DIGEST({ days: [{ ...DIGEST().days[0]!, moved }] }) }));
    return [box(find, "moved").querySelector("span")!.textContent, box(find, "waiting").querySelector("span")!.textContent];
  };
  assert.deepEqual(await said(["card:7"]), ["a changé d'état", "vous attend maintenant · aujourd'hui, 2 attentes, la plus longue 2 h 10"]);
  assert.equal((await said(["card:7", "card:42"]))[0], "ont changé d'état");
  await inLanguage("en", async () => assert.deepEqual(await said(["card:7"]), ["changed state", "waits for you now · today, 2 waits, the longest 2 h 10"]));
});
