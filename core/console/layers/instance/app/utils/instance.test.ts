import { test } from "node:test";
import assert from "node:assert/strict";
import {
  debussyVersion, instanceActButton, instanceBrand, instanceDefinitionFacts, displayName, instanceEngine, instanceFaviconUrl, instanceIconUrl, instanceInitial,
  instanceBusy, instanceHint, instanceLastRestart, instanceShortcutChoice, instanceShortcutCommands, instanceShortcutDraft, instanceShortcutKept, instanceShortcutsChanged, instanceShortcutsSaid, instanceTitle,
  EXTENSIONS_NAV, extensionsAlert, extensionState, extensionWhy, extensionSuggestions, instanceExtensionsSaid, instanceExtensionsRestart,
  INSTANCE_STEWARD_NAV, stewardNamed, stewardSaid, stewardText, nextInstanceTransition, instanceProductUrl, instanceTransitionSteps, instanceTransitionTitle, instanceVersions, updateLag, updatePill, updateVerdict, instanceVersionTrack, ledgerMismatch, instanceAlert, attentionCommands, instancePillTone, instanceRefusal,
  type About, type Attention, type Updating, type Instance, type Phase, type Transition, type UpdateCheck, type Upkeep,
} from "./instance.ts";
import { isCurrent } from "../../../../app/utils/nav.ts";
import { tongueOf } from "../../../../test/i18n.ts";
const FR_TONGUE = tongueOf("fr");

const check = (o: Partial<UpdateCheck>): UpdateCheck =>
  ({ by: "tag", channel: "stable", running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "u", checked_at: "t", ...o });
const demo: Instance = { folder: "/m", id: "demo", name: "Démo", version: "0.3.0", icon: null, language: "fr", product: "acme/demo", ports: { gateway: 3151, console: 3150 } };
const about = (o: Partial<About> = {}): About => ({ debussy: "0.1.0", checkout: null, commit: null, instance: demo, runtime: "/s", updatable: false, extensions: [], claude_dir: null, vibe_dir: null, pinned: null, ...o });

test("the verdict of a check: nothing published, up to date, or behind", () => {
  assert.equal(updateVerdict(check({ latest: null }), FR_TONGUE).tone, "neutral");
  assert.deepEqual(updateVerdict(check({}), FR_TONGUE), { tone: "ok", text: "À jour (dernière version : 0.1.0)." });
  assert.deepEqual(updateVerdict(check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false }), FR_TONGUE), { tone: "warn", text: "2 versions en retard : 0.2.0, 0.3.0." });
  assert.equal(updateVerdict(check({ latest: "0.2.0", behind: ["0.2.0"], up_to_date: false }), FR_TONGUE).text, "1 version en retard : 0.2.0.");
});

test("on the nightly channel, the verdict counts the nightlies and says so", () => {
  assert.equal(updateVerdict(check({ channel: "nightly", latest: "0.2.0-nightly.2" }), FR_TONGUE).text, "À jour (dernière version, nightlies comprises : 0.2.0-nightly.2).");
  assert.equal(
    updateVerdict(check({ channel: "nightly", latest: "0.2.0-nightly.2", behind: ["0.2.0-nightly.2"], up_to_date: false }), FR_TONGUE).text,
    "1 version en retard, nightlies comprises : 0.2.0-nightly.2.",
  );
});

test("the lag is counted in versions, never in commits", () => {
  const behind = check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false });
  assert.equal(updateLag(behind, FR_TONGUE), "2 versions");
  assert.equal(updatePill(behind, FR_TONGUE), "Debussy 0.3.0 disponible");
  assert.equal(updatePill(check({}), FR_TONGUE), null);
});

test("a ledger the code does not read is the attention's own element, and it takes the pill's tone over the verdict", () => {
  const alert: Attention = { kind: "ledger_mismatch", tone: "bad", act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], connectors: [], agents: [], names: [], window: "", until: "", ledger: 75, reads: 74, command: "" };
  assert.equal(ledgerMismatch({ ...upkeepAt("nothing"), attention: [alert] }), alert);
  assert.equal(ledgerMismatch(upkeepAt("nothing")), null);
  assert.equal(ledgerMismatch(null), null);
  assert.equal(instancePillTone("warn", alert), "bad");
  assert.equal(instancePillTone("ok", null), "ok");
  assert.equal(instancePillTone(null, null), "neutral");
});

test("the header's pill says a lag only when Debussy lags", () => {
  assert.equal(updatePill(null, FR_TONGUE), null);
  assert.equal(updatePill(check({}), FR_TONGUE), null);
  assert.equal(updatePill(check({ latest: null }), FR_TONGUE), null);
  assert.equal(updatePill(check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false }), FR_TONGUE), "Debussy 0.3.0 disponible");
});

test("the version of Debussy that runs: its package's, and from a checkout its commit", () => {
  assert.equal(debussyVersion(about()), "0.1.0");
  assert.equal(debussyVersion(about({ checkout: "/src/debussy", commit: "4853a38" })), "0.1.0+4853a38");
});

test("one version runs on a page: the check's, when it counts by tag, over an About read before an update", () => {
  const stale = about({ debussy: "0.2.0-nightly.2" });
  assert.equal(debussyVersion(stale, check({ running: "0.2.0-nightly.4" })), "0.2.0-nightly.4");
  assert.equal(debussyVersion(stale, null), "0.2.0-nightly.2");
  assert.equal(debussyVersion(about({ checkout: "/src/debussy", commit: "4853a38" }), check({ running: "x" })), "0.1.0+4853a38");
  assert.equal(instanceHint(stale, check({ running: "0.2.0-nightly.4" }), FR_TONGUE), "Debussy 0.2.0-nightly.4");
});

test("the track of versions: the running one, then those above, the middle ones counted past three", () => {
  assert.deepEqual(instanceVersionTrack(check({})), [{ label: "0.1.0", at: "running" }]);
  assert.deepEqual(instanceVersionTrack(check({ behind: ["0.2.0", "0.3.0"] })).map((s) => s.label), ["0.1.0", "0.2.0", "0.3.0"]);
  assert.deepEqual(instanceVersionTrack(check({ behind: ["0.2.0", "0.3.0", "0.4.0", "0.5.0", "0.6.0"] })), [
    { label: "0.1.0", at: "running" }, { label: "0.2.0", at: "behind" }, { label: "+3", at: "skipped" }, { label: "0.6.0", at: "behind" },
  ]);
});

test("the name shown is the instance's, else Debussy, and its initial stands for a missing icon", () => {
  assert.equal(displayName(null), "Debussy");
  assert.equal(displayName(about({ instance: null })), "Debussy");
  assert.equal(displayName(about()), "Démo");
  assert.equal(instanceInitial(about({ instance: { ...demo, name: " acme" } })), "A");
  assert.equal(instanceInitial(null), "D");
});

test("the icon is served by the gateway, its address moving with the definition, and with each icon the console writes over it", () => {
  assert.equal(instanceIconUrl(demo), null);
  assert.equal(instanceIconUrl(null), null);
  assert.equal(instanceIconUrl({ ...demo, icon: "imagery/logo.svg" }), "/api/instance/icon?v=imagery%2Flogo.svg%400.3.0");
  assert.equal(instanceIconUrl({ ...demo, icon: "imagery/logo.svg" }, 2), "/api/instance/icon?v=imagery%2Flogo.svg%400.3.0&t=2");
});

test("the favicon is drawn from the icon by the gateway, else it is Debussy's", () => {
  assert.equal(instanceFaviconUrl({ ...demo, icon: "logo.png" }, 1), "/api/instance/favicon?v=logo.png%400.3.0&t=1");
  assert.equal(instanceFaviconUrl(demo), "/debussy.svg");
  assert.equal(instanceFaviconUrl(null), "/debussy.svg");
});

test("the brand is the instance's, its name over Debussy's; Debussy's console when it runs bare", () => {
  assert.deepEqual(instanceBrand(about({ instance: { ...demo, icon: "logo.png" } })), { name: "Démo", logo: "/api/instance/icon?v=logo.png%400.3.0", by: "Debussy" });
  assert.deepEqual(instanceBrand(about()), { name: "Démo", logo: null, by: "Debussy" });
  assert.deepEqual(instanceBrand(about({ instance: null })), { name: "Debussy", logo: null, by: "console" });
  assert.deepEqual(instanceBrand(null), { name: "Debussy", logo: null, by: "console" });
});

test("the tab's title is the page's then the instance's", () => {
  assert.equal(instanceTitle("Sessions", about()), "Sessions · Démo");
  assert.equal(instanceTitle(undefined, about()), "Démo");
  assert.equal(instanceTitle("Démo", about()), "Démo");   // a page named as the instance is not named twice
  assert.equal(instanceTitle("Sessions", null), "Sessions · Debussy");
});

test("the tab's title starts with what awaits the Director, and with nothing at 0", () => {
  assert.equal(instanceTitle("Accueil", about(), 3), "(3) Accueil · Démo");
  assert.equal(instanceTitle(undefined, about(), 12), "(12) Démo");
  assert.equal(instanceTitle("Accueil", about(), 0), "Accueil · Démo");
  assert.equal(instanceTitle("Accueil", about(), null), "Accueil · Démo", "not read yet");
});

test("where Debussy runs from, in a word, and the Product's page", () => {
  assert.equal(instanceEngine(about(), FR_TONGUE), "installé");
  assert.equal(instanceEngine(about({ pinned: "0.2.0-nightly.3" }), FR_TONGUE), "installé, épinglé sur v0.2.0-nightly.3");
  assert.equal(instanceEngine(about({ checkout: "/src/debussy" }), FR_TONGUE), "checkout");
  assert.equal(instanceProductUrl("acme/demo"), "https://github.com/acme/demo");
});

test("the definition's facts mark the fields a restart would change", () => {
  const facts = instanceDefinitionFacts({ ...demo, name: "Démo II" }, [{ field: "name", running: "Démo", defined: "Démo II", running_off: [], defined_off: [], reconfigured: false }], FR_TONGUE);
  assert.deepEqual(facts.map((f) => f.label), ["Nom", "Id", "Version", "Product", "Icône", "Ports (debussy.toml)"]);
  assert.deepEqual(facts.filter((f) => f.changed).map((f) => f.value), ["Démo II"]);
  assert.equal(facts[4]!.value, "");
  assert.equal(facts.find((f) => f.label === "Ports (debussy.toml)")!.value, "gateway 3151 · console 3150");
});

test("the ports are one fact, marked when the file moves one of them", () => {
  const moved = { ...demo, ports: { gateway: 3251, console: 3150 } };
  const facts = instanceDefinitionFacts(moved, [{ field: "ports", running: "gateway 3151 · console 3150", defined: "gateway 3251 · console 3150", running_off: [], defined_off: [], reconfigured: false }], FR_TONGUE);
  assert.deepEqual(facts.filter((f) => f.changed).map((f) => [f.label, f.value]), [["Ports (debussy.toml)", "gateway 3251 · console 3150"]]);
});

test("the last restart or update, in a line", () => {
  const ago = (iso: string) => `(${iso})`;
  const r = (o: Partial<Phase>): Phase => ({ state: "done", kind: "restart", asked_at: "a", done_at: "d", why: "", debussy: "0.2.0", target: "", stage: "", pin: "", ...o });
  assert.equal(instanceLastRestart(null, ago, FR_TONGUE), null);
  assert.equal(instanceLastRestart(r({ state: "nothing", kind: null }), ago, FR_TONGUE), null);
  assert.deepEqual(instanceLastRestart(r({}), ago, FR_TONGUE), { tone: "ok", text: "Redémarré (d)" });
  assert.deepEqual(instanceLastRestart(r({ kind: "update" }), ago, FR_TONGUE), { tone: "ok", text: "Mis à jour (d), Debussy 0.2.0" });
  assert.deepEqual(instanceLastRestart(r({ kind: "update", state: "failed", why: "not a fast-forward" }), ago, FR_TONGUE), { tone: "bad", text: "Mise à jour échouée (d) : not a fast-forward" });
  assert.deepEqual(instanceLastRestart(r({ state: "failed" }), ago, FR_TONGUE), { tone: "bad", text: "Redémarrage échoué (d)" });
  assert.deepEqual(instanceLastRestart(r({ state: "going", done_at: null }), ago, FR_TONGUE), { tone: "active", text: "Redémarrage en cours, demandé (a)" });
  assert.equal(instanceLastRestart(r({ kind: "update", state: "asked", done_at: null }), ago, FR_TONGUE)!.text, "Mise à jour en cours, demandée (a)");
});

test("an installed Debussy's update says its target, its stage and a pin the former code could not push", () => {
  const ago = (iso: string) => `(${iso})`;
  const u = (o: Partial<Phase>): Phase => ({ state: "going", kind: "update", asked_at: "a", done_at: null, why: "", debussy: "", target: "0.4.0", stage: "", pin: "", ...o });
  assert.deepEqual(instanceLastRestart(u({ stage: "preparing" }), ago, FR_TONGUE), { tone: "active", text: "Mise à jour vers 0.4.0 en cours (préparation), demandée (a)" });
  assert.equal(instanceLastRestart(u({ stage: "ready" }), ago, FR_TONGUE)!.text, "Mise à jour vers 0.4.0 en cours (prête), demandée (a)");
  assert.deepEqual(instanceLastRestart(u({ state: "done", done_at: "d", debussy: "0.4.0" }), ago, FR_TONGUE), { tone: "ok", text: "Mis à jour (d), Debussy 0.4.0" });
  assert.deepEqual(
    instanceLastRestart(u({ state: "done", done_at: "d", debussy: "0.4.0", pin: "le distant a avancé" }), ago, FR_TONGUE),
    { tone: "warn", text: "Mis à jour (d), Debussy 0.4.0 ; l'épingle n'est pas poussée : le distant a avancé" },
  );
});

test("the versions an installed Debussy may be updated to: those its channel offers above it, none for a checkout or a dev instance", () => {
  const behind = check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false });
  assert.deepEqual(instanceVersions(about({ updatable: true }), behind), ["0.2.0", "0.3.0"]);
  assert.deepEqual(instanceVersions(about({ updatable: true, checkout: "/src/debussy" }), behind), []);
  assert.deepEqual(instanceVersions(about({ updatable: false }), behind), []);
  assert.deepEqual(instanceVersions(about({ updatable: true }), null), []);
});

test("each act has its button, and those that restart everything want a confirmation", () => {
  assert.equal(instanceActButton("restart", FR_TONGUE)!.confirm, "Confirmer le redémarrage");
  assert.match(instanceActButton("update", FR_TONGUE)!.confirm!, /mise à jour et le redémarrage/);
  for (const act of ["start", "open", "library"] as const) assert.ok(instanceActButton(act, FR_TONGUE)!.label && !instanceActButton(act, FR_TONGUE)!.confirm);
  assert.equal(instanceActButton("start", FR_TONGUE)!.label, "Nouvelle session");
  assert.equal(instanceActButton("library", FR_TONGUE)!.label, "Voir les mises à jour");
  assert.equal(instanceActButton("connectors", FR_TONGUE)!.label, "Voir les connecteurs");
  assert.equal(instanceActButton("", FR_TONGUE), null);
});

const upkeepAt = (state: Phase["state"], kind: Phase["kind"] = null, update: Updating | null = null): Upkeep => ({
  steward: null, speaker: null, sessions: [], defined: null, problem: "", changed: false, changes: [], paused: false, budget_held: false, budget_recomputed: false, pace_held: "", queue_held: "", closed: null, quota_queued: 0, ledger: 74, reads: 74,
  phase: { state, kind, asked_at: "a", done_at: null, why: "", debussy: "", target: "", stage: "", pin: "" }, attention: [], update,
});

const updating = (o: Partial<Updating> = {}): Updating => ({ step: "asked", target: "0.4.0", running: "0.3.0", asked_at: "2026-11-08T11:58:00Z", pr: "", url: "", others: 0, reason: "", why: "", held: false, ...o });

test("a restart is followed from the page: asked, going, down while nothing answers, then back once it is done", () => {
  assert.equal(nextInstanceTransition(null, upkeepAt("nothing")), null);
  assert.equal(nextInstanceTransition(null, null), null);
  assert.equal(nextInstanceTransition(null, upkeepAt("done", "restart")), null);
  const asked = nextInstanceTransition(null, upkeepAt("asked", "restart"));
  assert.deepEqual(asked, { kind: "restart", phase: "asked" });
  const going = nextInstanceTransition(asked, upkeepAt("going", "restart"));
  assert.deepEqual(going, { kind: "restart", phase: "going" });
  const down = nextInstanceTransition(going, null);
  assert.deepEqual(down, { kind: "restart", phase: "down" });
  assert.deepEqual(nextInstanceTransition(down, upkeepAt("going", "restart")), { kind: "restart", phase: "down" });
  const back = nextInstanceTransition(down, upkeepAt("done", "restart"));
  assert.deepEqual(back, { kind: "restart", phase: "back" });
  assert.deepEqual(nextInstanceTransition(back, null), back);
  assert.deepEqual(nextInstanceTransition(down, upkeepAt("failed", "restart")), { kind: "restart", phase: "back" });
});

test("an update is followed by its own field: asked at the click, going through its steps, down while nothing answers, back once it is done", () => {
  const at = (step: Updating["step"], o: Partial<Updating> = {}) => upkeepAt("nothing", null, updating({ step, ...o }));
  const asked = nextInstanceTransition(null, at("asked"));
  assert.deepEqual(asked, { kind: "update", phase: "asked" });
  let t: Transition | null = asked;
  for (const step of ["publishing", "aligning", "preparing", "ready"] as const) t = nextInstanceTransition(t, at(step));
  assert.deepEqual(t, { kind: "update", phase: "going" });
  t = nextInstanceTransition(t, null);
  assert.deepEqual(t, { kind: "update", phase: "down" });
  t = nextInstanceTransition(t, at("switching"));
  assert.deepEqual(t, { kind: "update", phase: "down" });
  assert.deepEqual(nextInstanceTransition(t, at("done")), { kind: "update", phase: "back" });
});

test("567:C6 after the click an old done cycle does not close the update: its field says asked, and the transition goes on", () => {
  const old = upkeepAt("done", "update", updating({ step: "asked" }));
  const t = nextInstanceTransition(null, old);
  assert.deepEqual(t, { kind: "update", phase: "asked" });   // the phase is a former `done`; the update is asked
  assert.deepEqual(nextInstanceTransition(t, old), { kind: "update", phase: "asked" });   // read again: never back
});

test("an update that waits for nothing to take it (held) is still followed; one that failed, or is done, is back", () => {
  const asked: Transition = { kind: "update", phase: "going" };
  assert.deepEqual(nextInstanceTransition(asked, upkeepAt("nothing", null, updating({ step: "publishing", held: true }))), asked);
  for (const reason of ["conflict", "failed", "align_refused", "cycle"] as const) {
    assert.deepEqual(nextInstanceTransition(asked, upkeepAt("nothing", null, updating({ step: "publishing", reason }))), { kind: "update", phase: "back" }, reason);
  }
  assert.deepEqual(nextInstanceTransition(asked, upkeepAt("done", "update", updating({ step: "done" }))), { kind: "update", phase: "back" });
});

test("an update finished or failed before the page opened is not followed; one under way is, and a retry follows again", () => {
  assert.equal(nextInstanceTransition(null, upkeepAt("done", "update", updating({ step: "done" }))), null);
  assert.equal(nextInstanceTransition(null, upkeepAt("nothing", null, updating({ step: "publishing", reason: "conflict" }))), null);
  assert.deepEqual(nextInstanceTransition(null, upkeepAt("going", "update", updating({ step: "ready" }))), { kind: "update", phase: "going" });
  const back: Transition = { kind: "update", phase: "back" };
  assert.deepEqual(nextInstanceTransition(back, upkeepAt("nothing", null, updating({ step: "publishing" }))), { kind: "update", phase: "going" });
});

test("an update with no field any more is over; a restart goes by its phase while an update is in the field", () => {
  assert.deepEqual(nextInstanceTransition({ kind: "update", phase: "asked" }, upkeepAt("nothing")), { kind: "update", phase: "back" });
  assert.deepEqual(nextInstanceTransition({ kind: "restart", phase: "asked" }, upkeepAt("nothing")), { kind: "restart", phase: "back" });
});

test("a restart or an update waits for its button while it is asked or going on, and for that kind alone", () => {
  assert.equal(instanceBusy(upkeepAt("asked", "restart"), "restart"), true);
  assert.equal(instanceBusy(upkeepAt("nothing", null, updating({ step: "preparing" })), "update"), true);
  assert.equal(instanceBusy(upkeepAt("nothing", null, updating({ step: "preparing", held: true })), "update"), false);
  assert.equal(instanceBusy(upkeepAt("going", "update", updating({ step: "ready" })), "restart"), false);
  assert.equal(instanceBusy(upkeepAt("done", "update", updating({ step: "done" })), "update"), false);
  assert.equal(instanceBusy(upkeepAt("nothing", null, updating({ step: "publishing", reason: "conflict" })), "update"), false);
  assert.equal(instanceBusy(upkeepAt("nothing"), "update"), false);
  assert.equal(instanceBusy(null, "update"), false);
});

test("the steps of a restart, and the titles", () => {
  const states = (t: Transition) => instanceTransitionSteps(t, null, FR_TONGUE).map((s) => s.state);
  assert.deepEqual(states({ kind: "restart", phase: "asked" }), ["now", "todo", "todo"]);
  assert.deepEqual(states({ kind: "restart", phase: "going" }), ["done", "now", "todo"]);
  assert.deepEqual(states({ kind: "restart", phase: "back" }), ["done", "done", "done"]);
  assert.equal(instanceTransitionTitle({ kind: "restart", phase: "asked" }, null, FR_TONGUE), "Redémarrage de Debussy");
  assert.equal(instanceTransitionTitle({ kind: "restart", phase: "back" }, null, FR_TONGUE), "Debussy est revenu");
});

test("an update's six steps follow its step; down is at the switch at least; done is all done", () => {
  const upd = (phase: Transition["phase"], o: Partial<Updating> | null) => instanceTransitionSteps({ kind: "update", phase }, o && updating(o), FR_TONGUE);
  assert.deepEqual(upd("going", { step: "publishing" }).map((s) => s.label),
    ["Publication", "Alignement", "Préparation : paquets, console à côté", "Prête", "Bascule sur le nouveau code", "Réussie"]);
  const states = (phase: Transition["phase"], o: Partial<Updating> | null) => upd(phase, o).map((s) => s.state);
  assert.deepEqual(states("asked", null), ["now", "todo", "todo", "todo", "todo", "todo"]);
  assert.deepEqual(states("asked", { step: "asked" }), ["now", "todo", "todo", "todo", "todo", "todo"]);
  assert.deepEqual(states("going", { step: "aligning" }), ["done", "now", "todo", "todo", "todo", "todo"]);
  assert.deepEqual(states("going", { step: "preparing" }), ["done", "done", "now", "todo", "todo", "todo"]);
  assert.deepEqual(states("going", { step: "ready" }), ["done", "done", "done", "now", "todo", "todo"]);
  assert.deepEqual(states("down", { step: "ready" }), ["done", "done", "done", "done", "now", "todo"]);
  assert.deepEqual(states("back", { step: "done" }), ["done", "done", "done", "done", "done", "done"]);
});

test("an update held keeps its step, marked held; a checkout's update has no publication or alignment", () => {
  const held = instanceTransitionSteps({ kind: "update", phase: "going" }, updating({ step: "aligning", held: true }), FR_TONGUE).map((s) => s.state);
  assert.deepEqual(held, ["done", "held", "todo", "todo", "todo", "todo"]);
  const checkout = instanceTransitionSteps({ kind: "update", phase: "going" }, updating({ step: "preparing", target: "" }), FR_TONGUE);
  assert.deepEqual(checkout.map((s) => [s.label, s.state]), [["Préparation : git pull, uv sync, console à côté", "now"], ["Prête", "todo"], ["Bascule sur le nouveau code", "todo"], ["Réussie", "todo"]]);
});

test("an update that did not get through marks the step its reason names, and the title says so", () => {
  const failed = (o: Partial<Updating>) => instanceTransitionSteps({ kind: "update", phase: "back" }, updating({ step: "publishing", ...o }), FR_TONGUE).map((s) => s.state);
  assert.deepEqual(failed({ reason: "conflict" }), ["bad", "todo", "todo", "todo", "todo", "todo"]);
  assert.deepEqual(failed({ reason: "failed" }), ["bad", "todo", "todo", "todo", "todo", "todo"]);
  assert.deepEqual(failed({ step: "aligning", reason: "align_refused" }), ["done", "bad", "todo", "todo", "todo", "todo"]);
  assert.deepEqual(failed({ step: "preparing", reason: "cycle" }), ["done", "done", "bad", "todo", "todo", "todo"]);
  const title = (o: Partial<Updating>, phase: Transition["phase"] = "back") => instanceTransitionTitle({ kind: "update", phase }, updating(o), FR_TONGUE);
  assert.equal(title({ reason: "conflict" }), "La mise à jour vers 0.4.0 n'a pas abouti : Debussy tourne toujours sur 0.3.0");
  assert.equal(title({ step: "done" }), "Debussy est revenu après sa mise à jour");
  assert.equal(title({ step: "preparing" }, "going"), "Mise à jour de Debussy vers 0.4.0");
  assert.equal(title({ step: "preparing", held: true }, "going"), "Mise à jour vers 0.4.0 suspendue");
  assert.equal(instanceTransitionTitle({ kind: "update", phase: "asked" }, null, FR_TONGUE), "Mise à jour de Debussy");
});

test("the instance's link says the version, the lag when behind", () => {
  assert.equal(instanceHint(about(), check({ behind: ["0.2.0", "0.3.0"], up_to_date: false }), FR_TONGUE), "2 versions de Debussy en retard");
  assert.equal(instanceHint(about(), check({}), FR_TONGUE), "Debussy 0.1.0");
  assert.equal(instanceHint(about({ checkout: "/c", commit: "h0" }), null, FR_TONGUE), "Debussy 0.1.0+h0");
  assert.equal(instanceHint(null, null, FR_TONGUE), "Debussy");
});

test("the Raccourcis page's fields say the instance's choice, and say it back: empty, the command's own keys; « aucun », none", () => {
  const chosen = { "go.instance": ["g d", "meta+i"], "go.account": [] };
  assert.deepEqual(instanceShortcutDraft(chosen), { "go.instance": "g d, meta+i", "go.account": "aucun" });
  assert.deepEqual(instanceShortcutChoice({ "go.instance": " g d ,meta+i ", "go.account": "Aucun", "go.sessions": "  ", palette: "meta+k,," }),
    { "go.instance": ["g d", "meta+i"], "go.account": [], palette: ["meta+k"] });
  assert.equal(instanceShortcutsChanged(instanceShortcutDraft(chosen), chosen), false);
  assert.equal(instanceShortcutsChanged({ ...instanceShortcutDraft(chosen), "go.sessions": "" }, chosen), false);
  assert.equal(instanceShortcutsChanged({ ...instanceShortcutDraft(chosen), "go.sessions": "g x" }, chosen), true);
  assert.equal(instanceShortcutsChanged({ "go.instance": "g d, meta+i" }, chosen), true);
  assert.deepEqual(instanceShortcutKept({ "go.sessions": "g x" }, {}, chosen), { "go.instance": "g d, meta+i", "go.account": "aucun", "go.sessions": "g x" },
    "typed while the keys were read again: it stays, and the others say what is chosen now, which a save writes with it");
  assert.deepEqual(instanceShortcutKept({ "go.instance": "", "go.account": "aucun" }, chosen, { ...chosen, "go.account": ["g m"] }), { "go.instance": "", "go.account": "g m" });
});

test("the console's commands are told a session of the instance by id, label, page and own keys; what it chooses is said in a line", () => {
  const entry = { id: "session.tree", label: "Arbre", icon: "i", group: "page" as const, page: "Session", own: ["a"], keys: ["t"], chosen: true };
  assert.deepEqual(instanceShortcutCommands([entry]), [{ id: "session.tree", label: "Arbre", page: "Session", keys: ["a"] }]);
  assert.equal(instanceShortcutsSaid(null, FR_TONGUE), "");
  assert.equal(instanceShortcutsSaid({ chosen: {}, problem: "" }, FR_TONGUE), "Les touches de la console : l'instance n'en choisit aucune");
  assert.equal(instanceShortcutsSaid({ chosen: { a: ["x"], b: [] }, problem: "" }, FR_TONGUE), "2 commandes aux touches choisies par l'instance");
  assert.match(instanceShortcutsSaid({ chosen: {}, problem: "bad" }, FR_TONGUE), /^Les tables \[shortcuts\] ne se lisent pas : la console garde ses touches\. bad$/);
});

test("the Instance Steward's entry goes to the instance's sessions, names its command and keys, and is never the current page (the Instance at the foot is)", () => {
  assert.equal(INSTANCE_STEWARD_NAV.to, "/instance#instance-sessions");
  assert.equal(INSTANCE_STEWARD_NAV.match, "/instance#instance-sessions");
  assert.equal(INSTANCE_STEWARD_NAV.command, "go.instance.steward");
  assert.deepEqual(INSTANCE_STEWARD_NAV.keys, ["g m"]);
  for (const path of ["/instance", "/instance/boards", "/instance/shortcuts"]) {
    assert.equal(isCurrent(INSTANCE_STEWARD_NAV, path), false, path);
    assert.equal(isCurrent({ match: "/instance" }, path), true, path);
  }
});

test("the steward is named by its persona then its role, and before any subject what is said is of it, never of the instance (UX 99)", () => {
  const satie = { id: "a1", name: "Satie", title: "Instance Steward" };
  assert.equal(stewardNamed(satie, FR_TONGUE), "Satie · Instance Steward");
  assert.equal(stewardNamed({ ...satie, title: "" }, FR_TONGUE), "Satie · Instance Steward");
  assert.equal(stewardNamed({ id: "instance-steward", name: "instance-steward", title: "" }, FR_TONGUE), "Instance Steward", "an id is no name");
  assert.equal(stewardNamed(null, FR_TONGUE), "Instance Steward");
  assert.equal(stewardText([], FR_TONGUE), "pas encore de conversation");
  assert.equal(stewardSaid(satie, [], FR_TONGUE), "Satie (Instance Steward) : pas encore de conversation");
  assert.equal(stewardSaid(null, [], FR_TONGUE), "Instance Steward : pas encore de conversation");
});

test("an extension's state is said, with a tone, and its cause when it is not loaded as declared", () => {
  assert.deepEqual(extensionState({ state: "loaded" }, FR_TONGUE), { label: "chargée", tone: "ok" });
  assert.deepEqual(["off", "absent", "failed"].map((state) => extensionState({ state: state as "off" }, FR_TONGUE).label), ["éteinte", "absente", "en faute"]);
  assert.equal(extensionWhy({ name: "a", state: "failed", why: "ne se charge pas : boom" }, FR_TONGUE), "ne se charge pas : boom");
  assert.match(extensionWhy({ name: "a", state: "off", why: "" }, FR_TONGUE), /enabled = false/);
  assert.equal(extensionWhy({ name: "a", state: "loaded", why: "" }, FR_TONGUE), "");
  assert.deepEqual(extensionSuggestions({ name: "a", state: "loaded", why: "" }, FR_TONGUE), ["Éteins-la", "Que fait-elle ?"]);
  assert.equal(extensionSuggestions({ name: "a", state: "off", why: "" }, FR_TONGUE)[0], "Active-la");
  assert.equal(extensionSuggestions({ name: "a", state: "absent", why: "x" }, FR_TONGUE)[0], "Pourquoi est-elle dans cet état ?");
  assert.equal(extensionSuggestions(null, FR_TONGUE)[1], "Installer une extension");
});

test("the extensions are counted in a line, and a restart is announced only when the file differs from what runs", () => {
  assert.equal(instanceExtensionsSaid(undefined, FR_TONGUE), "…", "not read yet");
  assert.equal(instanceExtensionsSaid([], FR_TONGUE), "aucune déclarée");
  assert.equal(instanceExtensionsSaid([{ name: "a", state: "loaded", why: "" }, { name: "b", state: "off", why: "" }], FR_TONGUE), "2 déclarées · 1 chargée");
  assert.equal(instanceExtensionsRestart(null, FR_TONGUE), "");
  assert.equal(instanceExtensionsRestart({ changed: false, changes: [] }, FR_TONGUE), "");
  assert.equal(instanceExtensionsRestart({ changed: true, changes: [{ field: "extensions", running: "a", defined: "a", running_off: [], defined_off: ["a"], reconfigured: false }] }, FR_TONGUE), "extensions : a → a (éteinte)");
  assert.equal(instanceExtensionsRestart({ changed: true, changes: [] }, FR_TONGUE), "les changements de debussy.toml");
});

test("the Extensions entry is the current page on its path, not the Instance's", () => {
  assert.equal(isCurrent(EXTENSIONS_NAV, "/extensions"), true);
  assert.equal(isCurrent(EXTENSIONS_NAV, "/instance"), false);
});

test("446:C3 the Extensions link of the foot carries the count of the extensions at fault as a warning, and nothing at none", () => {
  const e = (name: string, state: "loaded" | "failed" | "absent" | "off") => ({ name, state, why: "" });
  const none = extensionsAlert(EXTENSIONS_NAV, [e("a", "loaded"), e("b", "off"), e("c", "absent")], FR_TONGUE);
  assert.deepEqual([none.badge, none.badgeTone, none.badgeLabel], [undefined, undefined, undefined]);
  const two = extensionsAlert(EXTENSIONS_NAV, [e("a", "failed"), e("b", "loaded"), e("c", "failed")], FR_TONGUE);
  assert.deepEqual([two.badge, two.badgeTone, two.badgeLabel], [2, "warn", "2 extensions en faute"]);
  assert.equal(extensionsAlert(EXTENSIONS_NAV, [e("a", "failed")], FR_TONGUE).badgeLabel, "1 extension en faute");
});

test("567:C1 a dead start is the pill's alert before the ledger's, its command is copiable, and its tone is bad", () => {
  const base = { kind: "ledger_mismatch", tone: "bad", act: "", session: "", session_name: "", session_title: "", status: "", why: "", cycle: "", count: 0, by: "", latest: "", running: "", source: "", updatable: false, changes: [], unfilled: [], connectors: [], agents: [], names: [], window: "", until: "", ledger: 75, reads: 74, command: "" } as Attention;
  const taker: Attention = { ...base, kind: "no_taker", command: "debussy start" };
  assert.equal(instanceAlert({ attention: [taker, base] }), taker);
  assert.equal(instanceAlert({ attention: [base] }), base);
  assert.equal(instanceAlert({ attention: [] }), null);
  assert.equal(instanceAlert(null), null);
  assert.deepEqual(attentionCommands(taker), [{ id: "start", server: "", command: "debussy start" }]);
  assert.equal(instancePillTone("ok", instanceAlert({ attention: [taker] })), "bad");
});

test("567:C1 a NO_TAKER refusal is said by the console, per act, and any other error is left to the gateway's message", () => {
  const no = { data: { detail: "x", code: "NO_TAKER" } };
  assert.equal(instanceRefusal(no, "update", FR_TONGUE), "Mise à jour refusée : rien ne prend les demandes. La boucle de `debussy start` est arrêtée ; relancez-la dans un terminal, puis réessayez. Rien n'a été écrit.");
  assert.equal(instanceRefusal(no, "restart", FR_TONGUE), "Redémarrage refusé : rien ne prend les demandes. La boucle de `debussy start` est arrêtée ; relancez-la dans un terminal, puis réessayez. Rien n'a été écrit.");
  assert.equal(instanceRefusal(no, "publish", FR_TONGUE), "Publication refusée : rien ne prend les demandes. La boucle de `debussy start` est arrêtée ; relancez-la dans un terminal, puis réessayez. Le brouillon est gardé.");
  assert.equal(instanceRefusal({ data: { code: "EXISTS" } }, "update", FR_TONGUE), null);
  assert.equal(instanceRefusal(new Error("x"), "update", FR_TONGUE), null);
});
