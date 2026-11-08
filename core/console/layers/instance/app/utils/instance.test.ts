import { test } from "node:test";
import assert from "node:assert/strict";
import { aboutFacts, displayName, updateVerdict, type UpdateCheck } from "./instance.ts";

const check = (o: Partial<UpdateCheck>): UpdateCheck =>
  ({ running: "0.1.0", latest: "0.1.0", behind: [], up_to_date: true, source: "u", checked_at: "t", ...o });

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

test("the name shown is the instance's, else Debussy", () => {
  assert.equal(displayName(null), "Debussy");
  assert.equal(displayName({ debussy: "0", instance: null }), "Debussy");
  assert.equal(displayName({ debussy: "0", instance: { folder: "/", id: "m", name: "Mauricio", version: "0.0.0", icon: null, product: null } }), "Mauricio");
});
