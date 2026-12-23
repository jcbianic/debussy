import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import type { Owners } from "../../../../../app/utils/owner.ts";
import type { SessionRow, SessionView } from "../../utils/sessions.ts";
import Table from "./Table.vue";

const session = (o: Partial<SessionView> = {}): SessionView => ({
  id: "s-1", name: "lead-48", label: "Bach · Click & collect", agent_name: "Bach", for_name: "", place: "ticket:48", place_name: "Click & collect", owner: "assignment:7", owner_name: "assignment:7",
  status: "done", pending: 0, archived: false, thread: "", cwd: "runtime:work/48", model: "sonnet", harness: "claude", cost_usd: 0.42, sub_sessions: 0, started_at: "2026-12-13T17:30:00Z", ended_at: "2026-12-13T17:40:00Z", ...o,
}) as SessionView;
const rows = (...sessions: SessionView[]): SessionRow[] => sessions.map((s) => ({ session: s, depth: 0, open: false, ownerSession: "" }));
const owners: Owners = { ticket: (ref, name) => ({ icon: "i-x", label: `#${ref} ${name}`, to: `/tickets/${ref}` }) };
const props = (...sessions: SessionView[]) => ({ rows: rows(...sessions), now: Date.parse("2026-12-14T10:00:00Z"), sort: { key: "started", asc: false }, tree: false, owners });
const heads = (all: Element[]) => all.map((th) => th.textContent!.trim());

test("the cost and the start come before what the session is for, and no thread column is drawn when no row has one", async () => {
  const { findAll, set } = await mount(Table, props(session()));
  assert.deepEqual(heads(findAll("th")), ["Statut", "Nom", "Coût", "Démarrée", "Pour"]);
  await set({ rows: rows(session(), session({ id: "s-2", thread: "revue" })) });
  assert.deepEqual(heads(findAll("th")), ["Statut", "Nom", "Coût", "Démarrée", "Pour", "Fil"]);
});

test("« Pour » is what the session works for, a link, its folder in the tooltip and never on the page", async () => {
  const { find } = await mount(Table, props(session()));
  const cell = find("[data-test=session-for]")!;
  assert.equal(cell.textContent!.trim(), "#48 Click & collect");
  assert.equal(cell.querySelector("a")!.getAttribute("href"), "/tickets/48");
  assert.equal(cell.getAttribute("title"), "runtime:work/48");
  assert.doesNotMatch(find("[data-test=session-row]")!.textContent!, /runtime|assignment/);
});

test("a mission nobody names shows no key", async () => {
  const { find } = await mount(Table, props(session({ place: "", place_name: "" })));
  assert.equal(find("[data-test=session-for]")!.textContent!.trim(), "—");
});

test("a delegation says for whom it was asked, in the reader's language, and only a delegation does", async () => {
  const asked = async () => (await mount(Table, props(session({ label: "Vivaldi · #34 CI", for_name: "Bach" })))).find("[data-test=session-asked]")!.textContent;
  assert.equal(await asked(), "pour Bach");
  assert.equal(await inLanguage("en", asked), "for Bach");
  assert.equal((await mount(Table, props(session()))).find("[data-test=session-asked]"), null);
});
