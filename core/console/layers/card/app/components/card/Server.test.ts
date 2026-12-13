import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import Server from "./Server.vue";

const server = (state: string, more: Record<string, unknown> = {}) => ({ name: "app", state, port: 51734, started_at: "2026-11-25T10:00:00Z", up_at: "", until: "", why: "", code: null, tail: [], commit: "abc1234", path: "", run: ["pnpm", "dev", "--port", "{port}"], cwd: "web", within: 60, drift: null, ...more });
const NOW = Date.parse("2026-11-25T10:00:18Z");
const url = "http://localhost:51734";
const mounted = (state: string, more: Record<string, unknown> = {}, props: Record<string, unknown> = {}) => mount(Server, { server: server(state, more), type: "L'application", url, now: NOW, ...props });
const text = (el: Element | null) => el?.textContent?.replace(/\s+/g, " ").trim();

test("off: the state, the declared command in a dashed frame, a button that launches, and no link", async () => {
  const { find, emitted } = await mounted("off");
  assert.match(text(find("[data-test=server-state]"))!, /arrêté/);
  assert.equal(text(find("[data-test=server-run]")), "pnpm dev --port {port}");
  assert.equal(text(find("[data-test=server-cwd]")), "web");
  assert.equal(find("[data-test=server-open]"), null);
  assert.match(text(find("[data-test=server-act]"))!, /Lancer/);
  (find("[data-test=server-act]") as HTMLElement).click();
  assert.equal(emitted.start?.length, 1);
  assert.equal(emitted.stop, undefined);
});

test("off after a stop of the Director's says so", async () => {
  const { find } = await mounted("off", { why: "manual" });
  assert.match(text(find("[data-test=server-stopped]"))!, /manuel/);
  assert.ok(find("[data-test=server-stopped] .srv__square") && !find("[data-test=server-stopped] .i-lucide-square"), "a filled ■, not a box that looks ticked-off");
});

test("starting: where it listens, how long it has been, a progress bar and the last line of the log; the button stops", async () => {
  const { find, emitted } = await mounted("starting", { tail: ["VITE v5", "ready in 400 ms"] });
  assert.match(text(find("[data-test=server-state]"))!, /démarre/);
  assert.equal(text(find("[data-test=server-where]")), "localhost:51734");
  assert.equal(text(find("[data-test=server-elapsed]")), "18 / 60 s");
  const bar = find("[data-test=server-progress]") as HTMLProgressElement;
  assert.deepEqual([bar.value, bar.max], [18, 60]);
  assert.equal(text(find("[data-test=server-live]")), "ready in 400 ms");
  assert.equal(find("[data-test=server-open]"), null);
  assert.match(text(find("[data-test=server-act]"))!, /Arrêter/);
  (find("[data-test=server-act]") as HTMLElement).click();
  assert.equal(emitted.stop?.length, 1);
});

test("starting past its delay does not count beyond it", async () => {
  const { find } = await mounted("starting", {}, { now: NOW + 3_600_000 });
  assert.equal(text(find("[data-test=server-elapsed]")), "60 / 60 s");
});

test("up: the link to open it in a tab, on the other host, and the address in the frame", async () => {
  const { find } = await mounted("up", { up_at: "2026-11-25T10:00:03Z" });
  assert.match(text(find("[data-test=server-state]"))!, /en ligne/);
  const open = find("[data-test=server-open]") as HTMLAnchorElement;
  assert.deepEqual([open.getAttribute("href"), open.getAttribute("target"), open.getAttribute("rel")], [url, "_blank", "noopener noreferrer"]);
});

const SANDBOX = "allow-scripts allow-same-origin allow-forms allow-popups";

test("up: the application in a frame on the other host, sandboxed, sending no referrer; the console's host never in its address", async () => {
  const { find } = await mounted("up", {}, { url: "http://localhost:51734/panier" });
  const frame = find("iframe") as HTMLIFrameElement;
  assert.equal(frame.getAttribute("src"), "http://localhost:51734/panier");
  assert.equal(frame.getAttribute("sandbox"), SANDBOX);
  assert.equal(frame.getAttribute("referrerpolicy"), "no-referrer");
  assert.ok(frame.getAttribute("title"));
  assert.ok(!/127\.0\.0\.1/.test(frame.getAttribute("src")!), "the console is on 127.0.0.1: never the frame");
});

test("the frame exists in no other state: a stop makes it disappear", async () => {
  for (const state of ["off", "starting", "failed"]) assert.equal((await mounted(state)).find("iframe"), null, state);
});

const drift = (gap: string, ahead: number | null, modified: number) => ({ gap, ahead, modified, deposited: "a1b2c3d", head: "f4e5d6c" });

test("the drift badge is drawn in every state, with its tone and its tooltip", async () => {
  const cases: [string, number | null, number, string, string, RegExp][] = [
    ["at", 0, 0, "ok", "", /^✓ au dépôt$/],
    ["ahead", 3, 0, "warn", "", /^↑ \+3$/],
    ["modified", 3, 4, "warn", "", /^± 4$/],
    ["elsewhere", null, 0, "warn", "", /^≠ autre historique$/],
  ];
  for (const state of ["off", "starting", "up", "failed"]) {
    for (const [gap, ahead, modified, tone, , label] of cases) {
      const { find } = await mounted(state, { drift: drift(gap, ahead, modified) });
      const badge = find("[data-test=server-drift]") as HTMLElement;
      assert.ok(badge, `${state} ${gap}`);
      assert.match(text(badge)!, label);
      assert.equal(badge.getAttribute("data-tone"), tone);
      assert.equal(badge.hasAttribute("data-outline"), true);
      assert.equal(badge.getAttribute("title"), "déposé a1b2c3d → dossier f4e5d6c");
    }
  }
});

test("without a drift there is no badge", async () => {
  assert.equal((await mounted("up", { drift: null })).find("[data-test=server-drift]"), null);
  assert.equal((await mounted("off")).find("[data-test=server-drift]"), null);
});

test("failed: an alert with the reason, the last 20 lines of the log, copy and quote, and a button that starts again", async () => {
  const lines = Array.from({ length: 20 }, (_, i) => `ligne ${i}`);
  const { find, findAll, emitted } = await mounted("failed", { why: "exit", code: 1, tail: lines });
  assert.match(text(find("[data-test=server-state]"))!, /échec/);
  assert.match(text(find("[data-test=server-reason]"))!, /exit 1/);
  const alert = find("[data-test=server-failed] [role=alert]");
  assert.ok(alert && /n'a pas démarré : exit 1/.test(text(alert)!));
  assert.equal(find("[data-test=server-log]")!.textContent!.split("\n").length, 20);
  assert.equal(findAll("[data-test=server-open]").length, 0);
  assert.match(text(find("[data-test=server-act]"))!, /Relancer/);
  (find("[data-test=server-copy]") as HTMLElement).click();
  (find("[data-test=server-quote]") as HTMLElement).click();
  (find("[data-test=server-act]") as HTMLElement).click();
  assert.deepEqual(emitted.copy, [[lines.join("\n")]]);   // the log, as it is
  assert.deepEqual(emitted.quote, [["Le serveur ne démarre pas (exit 1) :\n" + lines.slice(-5).map((l) => `    ${l}`).join("\n") + "\n"]]);
  assert.equal(emitted.start?.length, 1);
});

test("500:C4 a timeout says its delay and the port Debussy waited on, in the reason, the alert and the quotation; a refusal of the launch is an alert of its own", async () => {
  const { find, emitted } = await mounted("failed", { why: "timeout", port: 51234 }, { failure: "carte 1 : pas de dossier de travail" });
  assert.match(text(find("[data-test=server-reason]"))!, /60 s sans réponse sur 127\.0\.0\.1:51234/);
  assert.match(text(find("[data-test=server-failed]"))!, /60 s sans réponse sur 127\.0\.0\.1:51234/);
  assert.match(text(find("[data-test=server-failure]"))!, /pas de dossier de travail/);
  (find("[data-test=server-quote]") as HTMLElement).click();
  assert.match(String(emitted.quote?.[0]?.[0]), /60 s sans réponse sur 127\.0\.0\.1:51234/);
});

test("the state is announced in a polite region", async () => {
  const { find } = await mounted("up");
  assert.equal(find("[data-test=server-state]")!.getAttribute("aria-live"), "polite");
});

test("up: the time left before the automatic stop, orange at 5 minutes or less (T3)", async () => {
  const { find } = await mounted("up", { until: "2026-11-25T11:00:00Z" }, { now: Date.parse("2026-11-25T10:02:00Z") });
  const left = find("[data-test=server-left]") as HTMLElement;
  assert.equal(text(left), "⏱ 58 min");
  assert.equal(left.getAttribute("data-tone"), null);
  const soon = (await mounted("up", { until: "2026-11-25T11:00:00Z" }, { now: Date.parse("2026-11-25T10:56:00Z") })).find("[data-test=server-left]") as HTMLElement;
  assert.equal(text(soon), "⏱ 4 min");
  assert.equal(soon.getAttribute("data-tone"), "warn");
});

test("no countdown while it is off, starting or failed", async () => {
  for (const state of ["off", "starting", "failed"]) assert.equal((await mounted(state, { until: "2026-11-25T11:00:00Z" })).find("[data-test=server-left]"), null, state);
});

test("off says why it stopped, in the Chantier's closed words (T3)", async () => {
  const says: [string, RegExp][] = [["manual", /manuel/], ["expired", /1 h/], ["verdict", /verdict/], ["archive", /archivage/], ["stop", /arrêt de Debussy/], ["lost", /perdu/]];
  for (const [why, words] of says) assert.match(text((await mounted("off", { why })).find("[data-test=server-stopped]"))!, words, why);
  assert.equal((await mounted("off", { why: "" })).find("[data-test=server-stopped]"), null);
});

test("failed because it listened beyond the loopback says so", async () => {
  assert.match(text((await mounted("failed", { why: "exposed" })).find("[data-test=server-reason]"))!, /écoute hors boucle locale/);
});
