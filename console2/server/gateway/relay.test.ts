import { test } from "node:test";
import assert from "node:assert/strict";
import { createHttpGateway } from "./http-gateway.ts";
import { relayArtifact } from "./artifact.ts";
import { relaySettingsHistory } from "./relay.ts";
import { relaySwitches } from "./relay-switches.ts";

const answer = (status: number, body: unknown): typeof fetch => (async () => new Response(JSON.stringify(body), { status })) as typeof fetch;

test("une route que le cœur ne connaît pas : 501 net, jamais le 502 « le cœur ne répond pas »", async () => {
  const gw = createHttpGateway("http://127.0.0.1:1", { fetch: answer(404, { detail: "Not Found" }) });
  const artifact = await relayArtifact(gw, "t", "a.png");
  assert.equal(artifact.status, 501);
  assert.match((artifact as { message: string }).message, /ne sert pas/);
  const history = await relaySettingsHistory(createHttpGateway("http://127.0.0.1:1", { fetch: answer(404, { detail: "Not Found" }) }), "10");
  assert.equal(history.status, 404);
  assert.match((history as { message: string }).message, /historique/);
  const refused = await relaySettingsHistory(createHttpGateway("http://127.0.0.1:1", { fetch: answer(405, {}) }), "10");
  assert.equal(refused.status, 501);
});

test("un artefact inconnu sur une route servie reste un 404 d'artefact ; une vraie panne reste 502", async () => {
  const unknown = createHttpGateway("http://127.0.0.1:1", { fetch: answer(404, { ok: false, error: { code: "invalid", message: "inconnu" } }) });
  assert.deepEqual(await relayArtifact(unknown, "t", "a.png"), { status: 404, message: "Artefact introuvable" });
  const down = createHttpGateway("http://127.0.0.1:1", { fetch: answer(500, {}) });
  assert.equal((await relayArtifact(down, "t", "a.png")).status, 502);
});

test("un relais par URL dit aussi 501 quand la route est refusée (405, 501)", async () => {
  assert.equal((await relaySwitches("http://x", answer(405, {}))).status, 501);
  assert.equal((await relaySwitches("http://x", answer(501, {}))).status, 501);
});
