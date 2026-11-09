import { test } from "node:test";
import assert from "node:assert/strict";
import {
  debussyVersion, instanceActButton, instanceBrand, instanceDefinitionFacts, displayName, instanceEngine, instanceFaviconUrl, instanceIconUrl, instanceInitial, instanceTag,
  instanceHint, instanceLastRestart, instanceShortcutsText, instanceTitle,
  nextInstanceTransition, instanceProductUrl, instanceTransitionSteps, instanceTransitionTitle, updateLag, updatePill, updateVerdict, instanceVersionTrack,
  type About, type Instance, type Restarted, type UpdateCheck, type Upkeep,
} from "./instance.ts";

const check = (o: Partial<UpdateCheck>): UpdateCheck =>
  ({ by: "tag", running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "u", checked_at: "t", ...o });
const commits = (behind: string[]): UpdateCheck =>
  check({ by: "commit", running: "h0", latest: behind.at(-1) ?? "h0", behind, up_to_date: !behind.length, source: "origin/v5" });
const demo: Instance = { folder: "/m", id: "demo", name: "Démo", version: "0.3.0", icon: null, product: "acme/demo", dev: false };
const about = (o: Partial<About> = {}): About => ({ debussy: "0.1.0", checkout: null, instance: demo, runtime: "/s", updatable: false, ...o });

test("the verdict of a check: nothing published, up to date, or behind", () => {
  assert.equal(updateVerdict(check({ latest: null })).tone, "neutral");
  assert.deepEqual(updateVerdict(check({})), { tone: "ok", text: "À jour (dernière version : 0.1.0)." });
  assert.deepEqual(updateVerdict(check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false })), { tone: "warn", text: "2 versions en retard : 0.2.0, 0.3.0." });
  assert.equal(updateVerdict(check({ latest: "0.2.0", behind: ["0.2.0"], up_to_date: false })).text, "1 version en retard : 0.2.0.");
});

test("a dev instance is behind by the commits of its checkout's branch", () => {
  assert.deepEqual(updateVerdict(commits([])), { tone: "ok", text: "À jour avec origin/v5 (h0)." });
  assert.deepEqual(updateVerdict(commits(["a1", "b2"])), { tone: "warn", text: "2 commits en retard sur origin/v5 (dernier : b2)." });
  assert.equal(updateLag(commits(["a1"])), "1 commit");
  assert.equal(updatePill(commits(["a1", "b2"])), "2 commits à tirer");
  assert.equal(updatePill(commits([])), null);
});

test("the header's pill says a lag only when Debussy lags", () => {
  assert.equal(updatePill(null), null);
  assert.equal(updatePill(check({})), null);
  assert.equal(updatePill(check({ latest: null })), null);
  assert.equal(updatePill(check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false })), "Debussy 0.3.0 disponible");
});

test("the version of Debussy that runs: its package's, and from a checkout its commit", () => {
  assert.equal(debussyVersion(about()), "0.1.0");
  assert.equal(debussyVersion(about({ checkout: "/src/debussy", commit: "4853a38" })), "0.1.0+4853a38");
});

test("the track of versions: the running one, then those above, the middle ones counted past three", () => {
  assert.deepEqual(instanceVersionTrack(check({})), [{ label: "0.1.0", at: "running" }]);
  assert.deepEqual(instanceVersionTrack(check({ behind: ["0.2.0", "0.3.0"] })).map((s) => s.label), ["0.1.0", "0.2.0", "0.3.0"]);
  assert.deepEqual(instanceVersionTrack(commits(["a", "b", "c", "d", "e"])), [
    { label: "h0", at: "running" }, { label: "a", at: "behind" }, { label: "+3", at: "skipped" }, { label: "e", at: "behind" },
  ]);
});

test("the brand is tagged dev for a dev instance only", () => {
  assert.equal(instanceTag(about({ instance: { ...demo, dev: true } })), "dev");
  assert.equal(instanceTag(about()), undefined);
  assert.equal(instanceTag(about({ instance: null })), undefined);
  assert.equal(instanceTag(null), undefined);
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
  assert.deepEqual(instanceBrand(about()), { name: "Démo", logo: null, by: "Debussy" });   // no icon: Debussy's logo stands for it
  assert.deepEqual(instanceBrand(about({ instance: null })), { name: "Debussy", logo: null, by: "console" });
  assert.deepEqual(instanceBrand(null), { name: "Debussy", logo: null, by: "console" });
});

test("the tab's title is the page's then the instance's, tagged for a dev instance", () => {
  assert.equal(instanceTitle("Sessions", about()), "Sessions · Démo");
  assert.equal(instanceTitle(undefined, about()), "Démo");
  assert.equal(instanceTitle("Démo", about()), "Démo");   // a page named as the instance is not named twice
  assert.equal(instanceTitle("Sessions", about({ instance: { ...demo, dev: true } })), "[dev] Sessions · Démo");
  assert.equal(instanceTitle("Sessions", null), "Sessions · Debussy");
});

test("where Debussy runs from, in a word, and the Product's page", () => {
  assert.equal(instanceEngine(about()), "installé");
  assert.equal(instanceEngine(about({ checkout: "/src/debussy" })), "checkout");
  assert.equal(instanceEngine(about({ checkout: "/src/debussy", instance: { ...demo, dev: true } })), "instance de dev");
  assert.equal(instanceProductUrl("acme/demo"), "https://github.com/acme/demo");
});

test("the definition's facts mark the fields a restart would change", () => {
  const facts = instanceDefinitionFacts({ ...demo, name: "Démo II" }, [{ field: "name", running: "Démo", defined: "Démo II" }]);
  assert.deepEqual(facts.map((f) => f.label), ["Nom", "Id", "Version", "Product", "Icône", "Instance de dev", "Raccourcis"]);
  assert.deepEqual(facts.filter((f) => f.changed).map((f) => f.value), ["Démo II"]);
  assert.equal(facts[4]!.value, "");   // no icon: BaseFacts shows « — »
  assert.equal(instanceDefinitionFacts({ ...demo, dev: true })[5]!.value, "oui");
});

test("the shortcuts the instance chooses are said by command, none when it chooses none, and marked when a restart would change them", () => {
  assert.equal(instanceShortcutsText(demo), "");
  const chosen = { ...demo, shortcuts: { "go.sessions": ["g s"], palette: ["meta+k", "?"], "go.account": [] } };
  assert.equal(instanceShortcutsText(chosen), "go.sessions g s · palette meta+k | ? · go.account aucun");
  const [shortcuts] = instanceDefinitionFacts(chosen, [{ field: "shortcuts", running: null, defined: "…" }]).slice(-1);
  assert.deepEqual(shortcuts, { label: "Raccourcis", value: "go.sessions g s · palette meta+k | ? · go.account aucun", mono: true, changed: true });
});

test("the last restart or update, in a line", () => {
  const ago = (iso: string) => `(${iso})`;
  const r = (o: Partial<Restarted>): Restarted => ({ kind: "restart", asked_at: "a", done_at: "d", ok: true, why: "", debussy: "0.2.0", ...o });
  assert.equal(instanceLastRestart(null, ago), null);
  assert.deepEqual(instanceLastRestart(r({}), ago), { tone: "ok", text: "Redémarré (d)" });
  assert.deepEqual(instanceLastRestart(r({ kind: "update" }), ago), { tone: "ok", text: "Mis à jour (d), Debussy 0.2.0" });
  assert.deepEqual(instanceLastRestart(r({ kind: "update", ok: false, why: "not a fast-forward" }), ago), { tone: "bad", text: "Mise à jour échouée (d) : not a fast-forward" });
  assert.deepEqual(instanceLastRestart(r({ ok: false }), ago), { tone: "bad", text: "Redémarrage échoué (d)" });
  assert.deepEqual(instanceLastRestart(r({ done_at: null, ok: null }), ago), { tone: "active", text: "Redémarrage en cours, demandé (a)" });
  assert.equal(instanceLastRestart(r({ kind: "update", done_at: null }), ago)!.text, "Mise à jour en cours, demandée (a)");
});

test("each act has its button, and those that restart everything want a confirmation", () => {
  assert.equal(instanceActButton("restart")!.confirm, "Confirmer le redémarrage");
  assert.match(instanceActButton("update")!.confirm!, /tirer le dépôt/);
  for (const act of ["start", "open", "check"] as const) assert.ok(instanceActButton(act)!.label && !instanceActButton(act)!.confirm);
  assert.equal(instanceActButton("start")!.label, "Nouvelle session");
  assert.equal(instanceActButton(""), null);
});

test("a restart is followed from the page: asked, down while nothing answers, then back", () => {
  const u = (o: Partial<Upkeep>): Upkeep => ({ restarting: false, updating: false, attention: [], ...o });
  assert.equal(nextInstanceTransition(null, u({})), null);
  assert.equal(nextInstanceTransition(null, null), null);   // a read that fails, nothing asked: nothing to follow
  const asked = nextInstanceTransition(null, u({ restarting: true }));
  assert.deepEqual(asked, { kind: "restart", phase: "asked" });
  const down = nextInstanceTransition(asked, null);
  assert.deepEqual(down, { kind: "restart", phase: "down" });
  assert.deepEqual(nextInstanceTransition(down, u({ restarting: true })), { kind: "restart", phase: "down" });   // up, the file not yet removed
  const back = nextInstanceTransition(down, u({}));
  assert.deepEqual(back, { kind: "restart", phase: "back" });
  assert.deepEqual(nextInstanceTransition(back, null), back);   // back stays back
  assert.deepEqual(nextInstanceTransition(null, u({ updating: true, restarting: true })), { kind: "update", phase: "asked" });
});

test("the steps of a transition, and its title", () => {
  assert.deepEqual(instanceTransitionSteps({ kind: "restart", phase: "asked" }).map((s) => s.state), ["now", "todo", "todo"]);
  assert.deepEqual(instanceTransitionSteps({ kind: "update", phase: "down" }).map((s) => s.state), ["done", "now", "todo"]);
  assert.deepEqual(instanceTransitionSteps({ kind: "update", phase: "back" }).map((s) => s.state), ["done", "done", "done"]);
  assert.match(instanceTransitionSteps({ kind: "update", phase: "asked" })[0]!.label, /git pull/);   // prepared while Debussy runs
  assert.equal(instanceTransitionSteps({ kind: "update", phase: "down" })[1]!.label, "Bascule sur le nouveau code");
  assert.equal(instanceTransitionTitle({ kind: "restart", phase: "asked" }), "Redémarrage de Debussy");
  assert.equal(instanceTransitionTitle({ kind: "update", phase: "back" }), "Debussy est revenu après sa mise à jour");
  assert.equal(instanceTransitionTitle({ kind: "restart", phase: "back" }), "Debussy est revenu");
});

test("the instance's link says the commit of a dev instance, the version of the others, the lag when behind", () => {
  const dev = about({ instance: { ...demo, dev: true }, checkout: "/c", commit: "h0" });
  assert.equal(instanceHint(dev, commits([])), "h0");
  assert.equal(instanceHint(dev, null), "h0");   // the commit that runs is known before any check
  assert.equal(instanceHint({ ...dev, commit: null }, null), "");   // git did not answer: no made-up number
  assert.equal(instanceHint(dev, commits(["a1", "b2"])), "2 commits de Debussy en retard");
  assert.equal(instanceHint(about(), check({})), "Debussy 0.1.0");
  assert.equal(instanceHint(about({ checkout: "/c", commit: "h0" }), null), "Debussy 0.1.0+h0");
  assert.equal(instanceHint(null, null), "Debussy");
});
