import { test } from "node:test";
import assert from "node:assert/strict";
import { aboutFacts, displayName, instanceSessionPath, instanceTag, updateLag, updatePill, updateVerdict, upkeepNotice, type UpdateCheck } from "./instance.ts";

const check = (o: Partial<UpdateCheck>): UpdateCheck =>
  ({ by: "tag", running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "u", checked_at: "t", ...o });
const commits = (behind: string[]): UpdateCheck =>
  check({ by: "commit", running: "h0", latest: behind.at(-1) ?? "h0", behind, up_to_date: !behind.length, source: "origin/v5" });

test("the facts say which instance runs, its version and Debussy's", () => {
  const i = { folder: "/m", id: "mauricio", name: "Mauricio", version: "0.2.0", icon: null, product: "libon/Libon-Tempo" };
  assert.deepEqual(aboutFacts({ debussy: "0.1.0", instance: i }).map((f) => f.value), ["Mauricio", "mauricio", "libon/Libon-Tempo", "0.2.0", "0.1.0", "/m"]);
  const dev = aboutFacts({ debussy: "0.1.0", checkout: "/src/debussy", instance: i });
  assert.deepEqual(dev.map((f) => f.label).slice(4, 6), ["Debussy", "Checkout de Debussy"]);   // a dev instance says where Debussy runs from
  assert.equal(dev[5]!.value, "/src/debussy");
  const bare = aboutFacts({ debussy: "0.1.0", instance: null });
  assert.match(bare[0]!.value, /tourne nu/);
  assert.equal(bare[1]!.value, "0.1.0");
});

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

test("the brand is tagged dev for a dev instance only", () => {
  const i = { folder: "/", id: "d", name: "Dev", version: "0.0.0", icon: null, product: null };
  assert.equal(instanceTag({ debussy: "0", instance: { ...i, dev: true } }), "dev");
  assert.equal(instanceTag({ debussy: "0", instance: i }), undefined);
  assert.equal(instanceTag({ debussy: "0", instance: null }), undefined);
  assert.equal(instanceTag(null), undefined);
});

test("the name shown is the instance's, else Debussy", () => {
  assert.equal(displayName(null), "Debussy");
  assert.equal(displayName({ debussy: "0", instance: null }), "Debussy");
  assert.equal(displayName({ debussy: "0", instance: { folder: "/", id: "m", name: "Mauricio", version: "0.0.0", icon: null, product: null } }), "Mauricio");
});

test("the upkeep notice: nothing when the file says what runs, else the restart, a file that does not read, or a change", () => {
  const u = { session: null, defined: null, problem: "", changed: false, restarting: false, updating: false };
  assert.match(upkeepNotice({ ...u, updating: true, restarting: true })!.text, /Mise à jour demandée.*pendant qu'il tourne.*une seconde/);   // the update says more than the restart
  assert.equal(upkeepNotice(null), null);
  assert.equal(upkeepNotice(u), null);
  assert.equal(upkeepNotice({ ...u, changed: true })!.tone, "info");
  assert.match(upkeepNotice({ ...u, changed: true })!.text, /redémarrez/);
  assert.deepEqual(upkeepNotice({ ...u, problem: "BAD_INSTANCE: x" }), { tone: "bad", text: "debussy.toml ne se lit pas : BAD_INSTANCE: x" });
  assert.match(upkeepNotice({ ...u, problem: "x", restarting: true })!.text, /Redémarrage demandé/);
});

test("the instance's session is reached by its page", () => {
  assert.equal(instanceSessionPath("instance"), "/sessions/instance");
  assert.equal(instanceSessionPath("a b"), "/sessions/a%20b");
});

test("the header's pill speaks only when Debussy lags", () => {
  assert.equal(updatePill(null), null);
  assert.equal(updatePill(check({})), null);
  assert.equal(updatePill(check({ latest: null })), null);
  assert.equal(updatePill(check({ latest: "0.3.0", behind: ["0.2.0", "0.3.0"], up_to_date: false })), "Debussy 0.3.0 disponible");
});
