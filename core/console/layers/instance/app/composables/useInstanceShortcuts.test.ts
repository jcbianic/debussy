import { test } from "node:test";
import assert from "node:assert/strict";
import { gateway, ledOnceGone, mountComposable, nuxt, settle, startEach } from "../../../../test/composable.ts";
import { useInstanceShortcuts } from "./useInstanceShortcuts.ts";

startEach(import.meta.url);

const chosen = (c: Record<string, string[]>) => ({ chosen: c, problem: "" });

test("the instance's shortcuts are read, and read again on each navigation when the layout follows them", async () => {
  gateway.on("GET /api/instance/shortcuts", chosen({}));
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts({ follow: true }));
  assert.deepEqual(result.shortcuts.value, chosen({}));
  gateway.on("GET /api/instance/shortcuts", chosen({ "go.instance": ["g d"] }));
  nuxt.route.path = "/sessions";
  await settle();
  assert.deepEqual(result.shortcuts.value, chosen({ "go.instance": ["g d"] }));
  assert.equal(gateway.to("GET /api/instance/shortcuts").length, 2);
  await unmount();
});

test("a page left while the first read goes does not drop it for another", async () => {
  let answer: (v: unknown) => void = () => {};
  gateway.on("GET /api/instance/shortcuts", () => new Promise((r) => { answer = r; }));
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts({ follow: true }));
  nuxt.route.path = "/sessions";
  await settle();
  answer(chosen({ "go.instance": ["g d"] }));
  await settle();
  assert.deepEqual(result.shortcuts.value, chosen({ "go.instance": ["g d"] }));
  assert.equal(gateway.to("GET /api/instance/shortcuts").length, 1);
  await unmount();
});

test("the Director's choice is written, and what the file says then is shown; a refusal says why", async () => {
  gateway.on("GET /api/instance/shortcuts", chosen({}));   // still: the choice waits in the instance's draft
  gateway.on("PUT /api/instance/shortcuts", (c: { body?: unknown }) => chosen((c.body as { chosen: Record<string, string[]> }).chosen));
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts());
  assert.equal(await result.save({ palette: ["meta+p"] }), true);
  assert.deepEqual(gateway.to("PUT /api/instance/shortcuts")[0]!.body, { chosen: { palette: ["meta+p"] } });
  assert.deepEqual(result.shortcuts.value, chosen({ palette: ["meta+p"] }));
  gateway.on("PUT /api/instance/shortcuts", () => { throw gateway.failure(422, "« g s » est donné à a et à b"); });
  assert.equal(await result.save({ a: ["g s"], b: ["g s"] }), false);
  assert.equal(result.saveFailure.value, "« g s » est donné à a et à b");
  assert.deepEqual(result.shortcuts.value, chosen({ palette: ["meta+p"] }));
  await unmount();
});

test("the keys just saved are not put back by a read that was under way: it is asked again", async () => {
  let file = chosen({});
  const answers: (() => void)[] = [];
  gateway.on("GET /api/instance/shortcuts", () => { const was = file; return new Promise((ok) => { answers.push(() => ok(was)); }); });
  gateway.on("PUT /api/instance/shortcuts", (c: { body?: unknown }) => (file = chosen((c.body as { chosen: Record<string, string[]> }).chosen)));
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts());
  const saved = result.save({ palette: ["meta+p"] });
  await settle();
  for (const answer of answers) answer();
  assert.equal(await saved, true);
  await settle();
  assert.deepEqual(result.shortcuts.value, chosen({ palette: ["meta+p"] }));
  await unmount();
});

test("a session of the instance on its shortcuts is told the console's commands, then opened; the draft is cleared", async () => {
  gateway.on("GET /api/instance/shortcuts", chosen({}));
  gateway.on("POST /api/instance/shortcuts/sessions", { session: "s 9" });
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts());
  result.draft.value = "g p pour le produit";
  const commands = [{ id: "go.sessions", label: "Sessions", page: "", keys: ["g s"] }];
  assert.equal(await result.ask(commands), true);
  assert.deepEqual(gateway.to("POST /api/instance/shortcuts/sessions")[0]!.body, { text: "g p pour le produit", commands });
  assert.equal(result.draft.value, "");
  assert.deepEqual(nuxt.navigations, ["/observability/sessions/s%209"]);
  await unmount();
});

test("who left while the session on the shortcuts was being opened stays where they went", async () => {
  gateway.on("GET /api/instance/shortcuts", chosen({}));
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts());
  assert.deepEqual(await ledOnceGone("POST /api/instance/shortcuts/sessions", { session: "s 9" }, () => result.ask([])), []);
  await unmount();
});

test("the files of a session on the shortcuts go with the text and the commands, and are forgotten", async () => {
  gateway.on("GET /api/instance/shortcuts", chosen({}));
  gateway.on("POST /api/instance/shortcuts/sessions", { session: "s 9" });
  const { result, unmount } = await mountComposable(() => useInstanceShortcuts());
  result.files.value = [new File(["bonjour"], "n.txt")];
  assert.equal(await result.ask([]), true);
  assert.deepEqual(gateway.to("POST /api/instance/shortcuts/sessions")[0]!.body, { text: "", commands: [], files: [{ name: "n.txt", data: "Ym9uam91cg==" }] });
  assert.deepEqual(result.files.value, []);
  await unmount();
});
