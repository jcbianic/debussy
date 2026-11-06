import { test } from "node:test";
import assert from "node:assert/strict";
import { createHttpGateway } from "./http-gateway.ts";
import { relayArtifact } from "./artifact.ts";
import { relayBoardFile, relayBoardFiles, relayBoardFlow, relaySettingsHistory } from "./relay.ts";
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

// Les fichiers du board « self » (extension Guildery, passerelle GET /api/board/{kind}/files et /file?path=).
const spyFetch = (status = 200, body: unknown = { files: [] }) => {
  const urls: string[] = [];
  const doFetch = (async (u: string) => { urls.push(u); return new Response(JSON.stringify(body), { status }); }) as unknown as typeof fetch;
  return { urls, doFetch };
};

test("board : un autre board ou un chemin hors liste, 400 sans aucun appel au cœur", async () => {
  const { urls, doFetch } = spyFetch();
  for (const kind of ["production", "", "SELF", "self/..", "self?x=1"]) {
    assert.equal((await relayBoardFiles("http://x", kind, doFetch)).status, 400, kind);
    assert.equal((await relayBoardFile("http://x", kind, "operating/pipeline.json", doFetch)).status, 400, kind);
  }
  const hostile = ["", "operating/", "../outside.json", "operating/../guildery.conf", "/etc/passwd", "guildery.conf", "operating/Pipeline.json", "operating/pipeline.txt",
    "operating/-x.json", "operating/a/b.json", "operating//a.json", "operating\\a.json", "operating/a.json\n", "operating/a.json\u0000", "operating/%2e%2e.json", "operating/a.json?x=1"];
  for (const path of hostile) assert.equal((await relayBoardFile("http://x", "self", path, doFetch)).status, 400, path);
  assert.deepEqual(urls, []);
});

test("board : sans cœur (démo), 404 : rien n'est simulé", async () => {
  const { urls, doFetch } = spyFetch();
  assert.equal((await relayBoardFiles("", "self", doFetch)).status, 404);
  assert.equal((await relayBoardFile("", "self", "operating/pipeline.json", doFetch)).status, 404);
  assert.deepEqual(urls, []);
});

test("board : la liste et le fichier sont relayés tels quels, le chemin encodé", async () => {
  const list = spyFetch(200, { kind: "self", files: [] });
  assert.deepEqual(await relayBoardFiles("http://127.0.0.1:8911/", "self", list.doFetch), { status: 200, body: { kind: "self", files: [] } });
  assert.deepEqual(list.urls, ["http://127.0.0.1:8911/api/board/self/files"]);
  const file = spyFetch(200, { kind: "self", text: "{}" });
  assert.equal((await relayBoardFile("http://127.0.0.1:8911", "self", "operating/pipeline.json", file.doFetch)).status, 200);
  assert.deepEqual(file.urls, ["http://127.0.0.1:8911/api/board/self/file?path=operating%2Fpipeline.json"]);
  for (const ok of ["operating/a.yml", "operating/a-b.yaml", "operating/0.md"]) assert.equal((await relayBoardFile("http://x", "self", ok, file.doFetch)).status, 200, ok);
});

test("board : 404 du cœur relayé, panne en 502", async () => {
  assert.equal((await relayBoardFiles("http://x", "self", spyFetch(404).doFetch)).status, 404);
  assert.equal((await relayBoardFile("http://x", "self", "operating/pipeline.json", spyFetch(404).doFetch)).status, 404);
  assert.equal((await relayBoardFiles("http://x", "self", spyFetch(500).doFetch)).status, 502);
  assert.equal((await relayBoardFile("http://x", "self", "operating/pipeline.json", spyFetch(500).doFetch)).status, 502);
});

// Le board décrit (étapes, colonnes, conditions) : passerelle GET /api/board/{kind}/flow, relayée comme les fichiers.
test("board flow : un autre board, 400 sans aucun appel au cœur", async () => {
  const { urls, doFetch } = spyFetch();
  for (const kind of ["production", "", "SELF", "self/..", "self?x=1"]) assert.equal((await relayBoardFlow("http://x", kind, doFetch)).status, 400, kind);
  assert.deepEqual(urls, []);
});

test("board flow : sans cœur (démo), 404 sans aucun appel", async () => {
  const { urls, doFetch } = spyFetch();
  assert.equal((await relayBoardFlow("", "self", doFetch)).status, 404);
  assert.deepEqual(urls, []);
});

test("board flow : relayé tel quel depuis exactement /api/board/self/flow", async () => {
  const flow = { kind: "self", mode: "kanban", columns: [], steps: [] };
  const { urls, doFetch } = spyFetch(200, flow);
  assert.deepEqual(await relayBoardFlow("http://127.0.0.1:8911/", "self", doFetch), { status: 200, body: flow });
  assert.deepEqual(urls, ["http://127.0.0.1:8911/api/board/self/flow"]);
});

test("board flow : 404 du cœur relayé, panne en 502", async () => {
  assert.equal((await relayBoardFlow("http://x", "self", spyFetch(404).doFetch)).status, 404);
  assert.equal((await relayBoardFlow("http://x", "self", spyFetch(500).doFetch)).status, 502);
});
