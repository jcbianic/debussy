// Le contrôle d'accès de la console : décision de la passerelle, cache court, fail closed, boucle locale.
import assert from "node:assert/strict";
import { test } from "node:test";
import { createGuard, isLoopback, refusalPage } from "./guard.ts";

const answer = (body: unknown) => new Response(JSON.stringify(body), { status: 200 });
function core(handler: (url: URL) => Response | Promise<Response>) {
  const urls: URL[] = [];
  const fetch = (async (u: string) => { const url = new URL(u); urls.push(url); return handler(url); }) as unknown as typeof globalThis.fetch;
  return { fetch, urls };
}

test("accès : l'IP du socket et le Host partent à la passerelle, la décision est reprise telle quelle", async () => {
  const c = core((u) => u.searchParams.get("ip") === "192.168.1.42" ? answer({ allow: true, remote: false }) : answer({ allow: false, status: 403, reason: "unknown", message: "Appareil non autorisé (192.168.27.99)" }));
  const guard = createGuard("http://127.0.0.1:8911/", { fetch: c.fetch });
  assert.deepEqual(await guard.check("192.168.1.42", "nas.local:3150"), { allow: true });
  assert.deepEqual(await guard.check("192.168.27.99", "nas.local:3150"), { allow: false, status: 403, message: "Appareil non autorisé (192.168.27.99)" });
  assert.equal(c.urls[0]!.pathname, "/api/access");
  assert.equal(c.urls[0]!.searchParams.get("host"), "nas.local:3150");
});

test("accès : une décision est gardée quelques secondes, puis redemandée (un appareil révoqué est coupé)", async () => {
  let t = 1000;
  let allow = true;
  const c = core(() => answer({ allow, message: "refusé" }));
  const guard = createGuard("http://x", { fetch: c.fetch, ttlMs: 5000, now: () => t });
  for (let i = 0; i < 10; i++) await guard.check("192.168.1.5", "h:3150");
  assert.equal(c.urls.length, 1, "un seul appel pour dix requêtes");
  allow = false; t += 5001;
  assert.equal((await guard.check("192.168.1.5", "h:3150")).allow, false);
  assert.equal(c.urls.length, 2);
});

test("accès : passerelle injoignable, en panne ou illisible -> refus, sauf la boucle locale", async () => {
  for (const handler of [() => { throw new Error("ECONNREFUSED"); }, () => new Response("pas du json", { status: 502 }), () => answer({ oups: 1 })] as (() => Response)[]) {
    const guard = createGuard("http://x", { fetch: core(handler).fetch });
    const remote = await guard.check("192.168.27.99", "h:3150");
    assert.equal(remote.allow, false);
    assert.match((remote as { message: string }).message, /ne répond pas/);
    assert.deepEqual(await guard.check("127.0.0.1", "localhost:3150"), { allow: true });
    assert.deepEqual(await guard.check("::ffff:127.0.0.1", "localhost:3150"), { allow: true });
  }
});

test("accès : la boucle locale est refusée si la passerelle le dit (nom d'hôte étranger)", async () => {
  const guard = createGuard("http://x", { fetch: core(() => answer({ allow: false, message: "Nom d'hôte non admis" })).fetch });
  assert.equal((await guard.check("127.0.0.1", "evil.example:3150")).allow, false);
});

test("accès : pas d'IP de socket -> refus ; la page de refus échappe le message", async () => {
  const guard = createGuard("http://x", { fetch: core(() => answer({ allow: false, message: "<b>x</b>" })).fetch });
  assert.equal((await guard.check(undefined, "h")).allow, false);
  assert.equal(isLoopback(undefined), false);
  assert.ok(!refusalPage("<script>").includes("<script>") && refusalPage("a").includes('lang="fr"'));
});
