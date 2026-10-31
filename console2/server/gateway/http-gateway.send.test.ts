import assert from "node:assert/strict";
import { test } from "node:test";
import { CLIENT_IP_HEADER, SESSION_HEADER, SessionRequired, createHttpGateway } from "./http-gateway.ts";

const verdict = { kind: "verdict", task: "2026-10-29-a1", verdict: "validate" } as const;

// J3 : l'adaptateur http transmet l'IP du navigateur au cœur (qui ne voit que la console) et rend le reçu, refus compris.
test("send : l'IP du navigateur part dans X-Guildery-Client-Ip, le reçu revient tel quel", async () => {
  const seen: { url: string; headers: Record<string, string>; body: string }[] = [];
  const fetch = (async (url: string, init: RequestInit) => {
    seen.push({ url, headers: init.headers as Record<string, string>, body: String(init.body) });
    return new Response(JSON.stringify({ ok: true, task: verdict.task, rev: 7 }), { status: 200 });
  }) as unknown as typeof globalThis.fetch;
  const gateway = createHttpGateway("http://127.0.0.1:8911/", { fetch });
  assert.deepEqual(await gateway.send(verdict, { clientIp: "192.168.1.42" }), { ok: true, task: verdict.task, rev: 7 });
  assert.equal(seen[0]!.url, "http://127.0.0.1:8911/api/command");
  assert.equal(seen[0]!.headers[CLIENT_IP_HEADER], "192.168.1.42");
  assert.deepEqual(JSON.parse(seen[0]!.body), verdict);
  await gateway.send(verdict);
  assert.equal(CLIENT_IP_HEADER in seen[1]!.headers, false, "sans IP, pas d'en-tête");
});

test("send : un refus 403 porte un reçu, ce n'est pas une panne", async () => {
  const fetch = (async () => new Response(JSON.stringify({ ok: false, error: { code: "conflict", message: "Appareil non autorisé" } }), { status: 403 })) as unknown as typeof globalThis.fetch;
  const receipt = await createHttpGateway("http://127.0.0.1:8911", { fetch }).send(verdict, { clientIp: "203.0.113.9" });
  assert.equal(receipt.ok, false);
});

test("send : la session part dans X-Guildery-Session ; un 401 du cœur lève SessionRequired", async () => {
  const seen: Record<string, string>[] = [];
  let status = 200;
  const fetch = (async (_url: string, init: RequestInit) => {
    seen.push(init.headers as Record<string, string>);
    return new Response(JSON.stringify(status === 200 ? { ok: true, task: verdict.task, rev: 1 } : { ok: false, error: { code: "conflict", message: "x" } }), { status });
  }) as unknown as typeof globalThis.fetch;
  const gateway = createHttpGateway("http://127.0.0.1:8911", { fetch });
  await gateway.send(verdict, { session: "director.1.abc" });
  assert.equal(seen[0]![SESSION_HEADER], "director.1.abc");
  await gateway.send(verdict);
  assert.equal(SESSION_HEADER in seen[1]!, false);
  status = 401;
  await assert.rejects(gateway.send(verdict, { session: "old" }), SessionRequired);
});
