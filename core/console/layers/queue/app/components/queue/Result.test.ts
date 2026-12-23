import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import type { QueueJob } from "../../utils/queue.ts";
import Result from "./Result.vue";

const job = (over: Partial<QueueJob> = {}): QueueJob => ({
  id: 4, owner: "director", owner_name: "Directeur", owner_where: [], command: "make test", cwd: "/w/repo", state: "done", requested_at: "2026-11-11T10:00:00Z", started_at: "2026-11-11T10:00:05Z", ended_at: "2026-11-11T10:01:05Z",
  pid: null, returncode: 3, timeout_s: 1800, group_key: "", group_share: 0, place: null, held_by: "", lost: false, mem_limit_mib: 2048, peak_mib: 1024, stopped_by: "", ending: "failed", detached: false, ...over,
});
const props = (over: Record<string, unknown> = {}) => ({ job: job(), text: "Error: boom\n", failed: false, truncated: false, now: Date.parse("2026-11-11T10:02:00Z"), ...over });

test("a failed job shows its command, where it ran, who asked, how it ended with its code, its peak, its two durations and what it wrote", async () => {
  const { find } = await mount(Result, props());
  const facts = find("[data-test=queue-result-facts]")!.textContent!;
  assert.match(find("h2")!.textContent!, /Job 4/);
  assert.match(facts, /make test/);
  assert.match(facts, /\/w\/repo/);
  assert.match(facts, /Directeur/);
  assert.match(find("[data-test=queue-ended]")!.textContent!, /échoué \(code 3\)/);
  assert.match(facts, /1 Gio/);
  assert.match(find("[data-test=queue-waited]")!.textContent!, /5 s/);
  assert.match(find("[data-test=queue-ran]")!.textContent!, /1 min/);
  assert.equal(find("[data-test=queue-output-text]")!.textContent, "Error: boom\n");
});

test("the facts say when the job was asked, started and finished, in the reader's zone; what has not happened yet is not said", async () => {
  const { find, set } = await mount(Result, props());
  const at = (what: string) => find(`[data-test=queue-${what}]`)?.textContent;
  assert.deepEqual([at("asked"), at("started"), at("at")], ["11:00", "11:00", "11:01"]);
  await set({ job: job({ state: "queued", started_at: null, ended_at: null }), now: Date.parse("2026-11-12T10:02:00Z") });
  assert.deepEqual([at("asked"), at("started"), at("at")], ["11/11 11:00", undefined, undefined]);
});

test("a job that has not started says so, and a running one says the time it has left", async () => {
  const { find, set } = await mount(Result, props({ job: job({ state: "queued", started_at: null, ended_at: null, returncode: null }), text: "" }));
  assert.equal(find("[data-test=queue-output-empty]")!.textContent, "Il n'a pas commencé.");
  assert.equal(find("[data-test=queue-left]"), null);
  await set({ job: job({ state: "running", ended_at: null, returncode: null }) });
  assert.equal(find("[data-test=queue-output-empty]")!.textContent, "Rien d'écrit pour l'instant.");
  assert.match(find("[data-test=queue-left]")!.textContent!, /reste/);
});

test("a file that cannot be read is said", async () => {
  const { find } = await mount(Result, props({ failed: true, text: "" }));
  assert.match(find("[data-test=queue-output-failed]")!.textContent!, /ne se lit pas/);
});

test("a window whose beginning is cut says it, and the raw file is a link to a new tab", async () => {
  const { find, set } = await mount(Result, props());
  assert.equal(find("[data-test=queue-output-cut]"), null);
  await set({ truncated: true });
  assert.match(find("[data-test=queue-output-cut]")!.textContent!, /Début tronqué/);
  const raw = find("[data-test=queue-raw]") as HTMLAnchorElement;
  assert.equal(raw.getAttribute("href"), "/api/queue/jobs/4/output/raw");
  assert.equal(raw.getAttribute("target"), "_blank");
});

test("« Suivre la fin » is ticked for a job that runs and is not offered for one that ended", async () => {
  const { find, set } = await mount(Result, props({ job: job({ state: "running", ended_at: null, returncode: null }) }));
  assert.equal((find("[data-test=queue-follow]") as HTMLInputElement).checked, true);
  await set({ job: job() });
  assert.equal(find("[data-test=queue-follow]"), null);
});

test("the reader who scrolls up unticks « Suivre la fin », and who ticks it again is brought down", async () => {
  const { find } = await mount(Result, props({ job: job({ state: "running", ended_at: null, returncode: null }), text: "a\n".repeat(500) }));
  const pre = find("[data-test=queue-output-text]") as HTMLElement;
  Object.defineProperty(pre, "scrollHeight", { value: 1000, configurable: true });
  Object.defineProperty(pre, "clientHeight", { value: 100, configurable: true });
  pre.scrollTop = 0;
  pre.dispatchEvent(new Event("scroll"));
  await new Promise((r) => setTimeout(r, 2));
  const box = find("[data-test=queue-follow]") as HTMLInputElement;
  assert.equal(box.checked, false);
  box.click();
  await new Promise((r) => setTimeout(r, 2));
  assert.equal(box.checked, true);
  assert.equal(pre.scrollTop, 1000);
});

test("× closes the panel", async () => {
  const { find, emitted } = await mount(Result, props());
  (find("[data-test=queue-result-close]") as HTMLElement).click();
  assert.equal(emitted.close?.length, 1);
});

const settle = () => new Promise((r) => setTimeout(r, 2));
const type = async (el: HTMLInputElement, value: string) => { el.value = value; el.dispatchEvent(new Event("input", { bubbles: true })); await settle(); };

test("searching marks the occurrences in the output and counts them, whatever the case", async () => {
  const { find, findAll } = await mount(Result, props({ text: "Error: a\nerror: b\nfine\n" }));
  assert.equal(findAll("mark").length, 0);
  await type(find("[data-test=queue-search]") as HTMLInputElement, "ERROR");
  assert.equal(findAll("[data-test=queue-output-text] mark").length, 2);
  assert.match(find("[data-test=queue-matches]")!.textContent!, /2 occurrences/);
  assert.equal(find("[data-test=queue-output-text]")!.textContent, "Error: a\nerror: b\nfine\n");
});

test("Enter goes to the next occurrence and Shift+Enter to the previous, round the ring, the current one brought into view", async () => {
  const { find, findAll } = await mount(Result, props({ text: "e e e" }));
  const seen: Element[] = [];
  (Element.prototype as unknown as { scrollIntoView: () => void }).scrollIntoView = function (this: Element) { seen.push(this); };
  const field = find("[data-test=queue-search]") as HTMLInputElement;
  await type(field, "e");
  const current = () => findAll("mark").findIndex((m) => m.hasAttribute("data-current"));
  assert.equal(current(), 0);
  const press = async (shiftKey: boolean) => { field.dispatchEvent(new KeyboardEvent("keydown", { key: "Enter", shiftKey, bubbles: true })); await settle(); };
  await press(false); assert.equal(current(), 1);
  await press(false); await press(false); assert.equal(current(), 0);
  await press(true); assert.equal(current(), 2);
  assert.equal(seen.at(-1), findAll("mark")[2]);
});

test("a search that finds nothing says so, and searching suspends « Suivre la fin »", async () => {
  const { find } = await mount(Result, props({ job: job({ state: "running", ended_at: null, returncode: null }) }));
  assert.equal((find("[data-test=queue-follow]") as HTMLInputElement).checked, true);
  await type(find("[data-test=queue-search]") as HTMLInputElement, "zzz");
  assert.match(find("[data-test=queue-matches]")!.textContent!, /0 occurrence/);
  assert.equal((find("[data-test=queue-follow]") as HTMLInputElement).checked, false);
});

test("« Copier » emits the window shown, whole, and says when it is only the end", async () => {
  const { find, emitted, set } = await mount(Result, props({ text: "Error: boom\n" }));
  const button = find("[data-test=queue-copy]") as HTMLButtonElement;
  assert.equal(button.textContent!.trim(), "Copier");
  button.click();
  assert.deepEqual(emitted.copy, [["Error: boom\n"]]);
  await set({ truncated: true });
  assert.equal(find("[data-test=queue-copy]")!.textContent!.trim(), "Copier (fin seulement)");
});
