import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../test/mount.ts";
import type { JournalDigest } from "../../utils/journal.ts";
import JournalToday from "./JournalToday.vue";

const DAY = "2026-11-09";
const DIGEST = (more: Partial<JournalDigest> = {}): JournalDigest => ({
  days: [{ day: DAY, hours: Array(24).fill(0), facts: 5, traces: 2, roles: {}, moved: ["card:42", "card:7"], green: ["card:7"], not_green: ["card:42"],
    ended: [{ owner: "card:7", owner_name: "Sept", end: "success" }, { owner: "card:9", owner_name: "Neuf", end: "failure" }], waits: 2, longest: 7800 }],
  owners: [{ owner: "card:42", owner_name: "Le tri", parent: "board:b", course: [], waits: [] }, { owner: "card:7", owner_name: "Sept", parent: "board:b", course: [], waits: [] }],
  waiting_now: [{ owner: "card:42", owner_name: "Le tri", since: "2026-11-09T09:00:00Z", what: ["Validation"] }],
  ...more,
});
const props = (more: Record<string, unknown> = {}) => ({ digest: DIGEST(), day: DAY, now: Date.parse("2026-11-09T11:10:00Z"), ownerTo: (o: string) => `/c/${o}`, ...more });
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
  assert.equal(links[0]!.getAttribute("title"), "Le tri");
  assert.equal(box(find, "verdicts").querySelectorAll("a[data-tone=ok]").length, 1);
  assert.equal(box(find, "verdicts").querySelectorAll("a[data-tone=bad]").length, 1);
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
