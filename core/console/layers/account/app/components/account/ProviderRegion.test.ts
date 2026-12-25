import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { gateway, settle, startEach, tick } from "../../../../../test/composable.ts";
import Region from "./ProviderRegion.vue";
import Providers from "./ProvidersRegion.vue";

startEach(import.meta.url);

const click = async (el: Element | null) => { (el as HTMLElement).click(); await settle(); };
const type = async (el: Element | null, value: string) => { const i = el as HTMLInputElement; i.value = value; i.dispatchEvent(new Event("input")); await settle(); };
const NONE = { email: "", seen: "", seen_at: null, differs: false };
const OUT = { logged_in: false, method: "", provider: "", email: "", organization: "", plan: "", expires_at: "", login: null, expected: NONE, setup: false };
const IN = { ...OUT, logged_in: true, method: "claude.ai", provider: "firstParty", email: "marie@example.org", organization: "Atelier", plan: "max" };
const LOGIN = { url: "https://claude.example/oauth", started_at: "2026-12-07T10:00:00Z", wants: "code" };
const window5 = { kind: "five_hour", used: 0.12, resets_at: "", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown" };
const READ = { reading: { seen_at: "2026-12-07T10:00:00Z", windows: [window5], source: "probe", session_name: "" }, level: "ok", fresh: true, probed_at: "2026-12-07T10:00:00Z", problem: "" };
const NOT_READ = { reading: null, level: "neutral", fresh: false, probed_at: "2026-12-07T10:00:00Z", problem: "" };
const FAILED = { ...NOT_READ, problem: "Claude Code n'a pas dit le quota (délai dépassé)" };

const forced = () => gateway.to("POST /api/account/quota/probe").filter((c) => (c.body as { force: boolean }).force);
const quotaIs = (quota: object) => { gateway.on("GET /api/account/quota", quota); gateway.on("POST /api/account/quota/probe", quota); };
const shown = async (account: object, quota: object = READ) => {
  gateway.on("GET /api/account", account);
  quotaIs(quota);
  const m = await mount(Region, { harness: "claude" });
  await settle();
  return m;
};
const steps = (findAll: (s: string) => Element[]) => findAll("[data-test^=provider-step-]").map((s) => s.getAttribute("data-state"));
const pill = (find: (s: string) => Element | null) => find("[data-test=provider-state]")!.textContent!.trim();

/** The page's region while the CLI, a process, has not answered yet: `last`, what it said before; `answer`, what it says at last, a failure included. */
const unanswered = async (last: object | null) => {
  let say!: (account: object | Promise<object>) => void;
  gateway.on("GET /api/account/providers", [{ harness: "claude", name: "Claude Code", added: true, last }]);
  gateway.on("GET /api/account", () => new Promise((said) => { say = said; }));
  gateway.on("GET /api/account/found", OUT);
  quotaIs(READ);
  const m = await mount(Providers, {});
  await settle();
  return { ...m, answer: async (account: object | Error) => { say(account instanceof Error ? Promise.reject(account) : account); await settle(); } };
};

test("a provider is drawn at once on what its CLI last said of its account, which is asked again", async () => {
  const { find, answer } = await unanswered(IN);
  assert.equal(pill(find), "Connecté");
  assert.match(find("[data-test=provider-who]")!.textContent!, /marie@example\.org[\s\S]*Claude Max[\s\S]*Atelier/);
  assert.match(find("[data-test=quota-five_hour]")!.textContent!, /12 %/);
  assert.equal(gateway.to("GET /api/account").length, 1);
  assert.equal(gateway.to("GET /api/account/found").length, 0, "logged in, nothing is looked for on the machine");
  await answer(OUT);
  assert.equal(pill(find), "Non connecté");
  assert.equal(gateway.to("GET /api/account/found").length, 1);
});

test("a provider whose CLI never said anything is said unread, neither connected nor not, until it answers", async () => {
  const { find, answer } = await unanswered(null);
  assert.match(find("[data-test=provider-head]")!.textContent!, /Claude Code/);
  assert.equal(pill(find), "…");
  assert.deepEqual(["provider-steps", "provider-who", "provider-foot", "account-login-start"].filter((id) => find(`[data-test=${id}]`)), []);
  assert.equal(gateway.to("GET /api/account/found").length, 0);
  await answer(IN);
  assert.equal(pill(find), "Connecté");
  assert.equal(gateway.to("GET /api/account/found").length, 0);
});

test("a provider whose CLI does not answer says why, whatever it last said, and is neither connected nor not", async () => {
  const { find, answer } = await unanswered(IN);
  await answer(gateway.failure(502, "Claude Code n'a rien répondu"));
  assert.match(find("[data-test=provider-region] [role=alert]")!.textContent!, /Claude Code n'a rien répondu/);
  assert.equal(pill(find), "Compte non lu");
  assert.equal(find("[data-test=provider-who]"), null);
});

test("a provider its CLI now says connected, where it was not, was not connected here: nothing is verified for it", async () => {
  const { find, answer } = await unanswered(OUT);
  assert.equal(pill(find), "Non connecté");
  await answer(IN);
  assert.equal(pill(find), "Connecté");
  assert.equal(forced().length, 0);
  assert.doesNotMatch(find("[data-test=provider-who]")!.textContent!, /Connecté à l'instant/);
});

test("463:C6 a provider logged out has its head, its three steps to come, and no check or logout in its foot", async () => {
  const { find, findAll } = await shown(OUT);
  assert.match(find("[data-test=provider-head]")!.textContent!, /Claude Code/);
  assert.equal(pill(find), "Non connecté");
  assert.deepEqual(steps(findAll), ["wait", "wait", "wait"]);
  assert.ok(find("[data-test=account-login-start]"));
  assert.equal(find("[data-test=provider-check]"), null);
  assert.equal(find("[data-test=account-logout]"), null);
});

test("463:C7 « Se connecter » puts step 1 under way, with the address; the code gives step 2 done and « Vérification… », then Connecté", async () => {
  const { find, findAll } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/login", LOGIN);
  await click(find("[data-test=account-login-start]"));
  assert.equal(pill(find), "Connexion…");
  assert.deepEqual(steps(findAll), ["current", "wait", "wait"]);
  assert.equal(find("[data-test=account-login-url]")!.getAttribute("href"), LOGIN.url);

  let answer!: (q: object) => void;
  gateway.on("POST /api/account/login/code", IN);
  gateway.on("POST /api/account/quota/probe", () => new Promise((r) => { answer = r; }));
  await type(find("[data-test=account-login-code]"), " abc#123 ");
  await click(find("[data-test=account-login-send]"));
  assert.deepEqual(gateway.to("POST /api/account/login/code").map((c) => c.body), [{ code: "abc#123" }]);
  assert.equal(pill(find), "Vérification…");
  assert.deepEqual(steps(findAll), ["done", "done", "busy"]);
  assert.equal(forced().length, 1);

  answer(READ);
  await settle();
  assert.equal(pill(find), "Connecté");
  assert.deepEqual(steps(findAll), []);
  assert.match(find("[data-test=provider-who]")!.textContent!, /marie@example\.org[\s\S]*Claude Max[\s\S]*Atelier[\s\S]*Connecté à l'instant/);
  assert.match(find("[data-test=quota-five_hour]")!.textContent!, /12 %/);
  assert.equal(forced().length, 1);
});

test("463:C8 a refused code puts its notice under step 2, and « Recommencer » starts the login again", async () => {
  const { find, findAll } = await shown(OUT);
  gateway.on("POST /api/account/login", LOGIN);
  gateway.on("POST /api/account/login/code", () => { throw gateway.failure(422, "CODE: invalid_grant"); });
  await click(find("[data-test=account-login-start]"));
  await click(find("[data-test=account-login-send]"));
  assert.deepEqual(steps(findAll), ["done", "failed", "wait"]);
  assert.match(find("[data-test=provider-step-2] [role=alert]")!.textContent!, /Code refusé : .*invalid_grant/);
  await click(find("[data-test=account-login-again]"));
  assert.equal(gateway.to("POST /api/account/login").length, 2);
  assert.equal(find("[data-test=provider-step-2] [role=alert]"), null);
});

test("463:C7 the address that does not come puts its notice under step 1", async () => {
  const { find, findAll } = await shown(OUT);
  gateway.on("POST /api/account/login", () => { throw gateway.failure(502, "Claude Code n'a rien répondu"); });
  await click(find("[data-test=account-login-start]"));
  assert.deepEqual(steps(findAll), ["failed", "wait", "wait"]);
  assert.match(find("[data-test=provider-step-1] [role=alert]")!.textContent!, /L'adresse de connexion n'est pas arrivée/);
});

test("463:C9 « Se déconnecter » is in the section's foot, asks to confirm, then the section is logged out", async () => {
  const { find } = await shown(IN);
  assert.ok(find("[data-test=provider-foot] [data-test=account-logout]"));
  gateway.on("POST /api/account/logout", OUT);
  await click(find("[data-test=account-logout]"));
  assert.equal(gateway.to("POST /api/account/logout").length, 0);
  await click(find("[data-test=account-logout-confirm]"));
  assert.equal(gateway.to("POST /api/account/logout").length, 1);
  assert.equal(pill(find), "Non connecté");
});

test("463:C7 a probe that fails after the connection says « Connecté, non vérifié », and « Vérifier » under step 3 reads again", async () => {
  const { find, findAll } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/login", LOGIN);
  gateway.on("POST /api/account/login/code", IN);
  quotaIs(FAILED);
  await click(find("[data-test=account-login-start]"));
  await click(find("[data-test=account-login-send]"));
  assert.equal(pill(find), "Connecté, non vérifié");
  assert.deepEqual(steps(findAll), ["done", "done", "failed"]);
  assert.match(find("[data-test=provider-step-3] [role=alert]")!.textContent!, /Connecté, mais la vérification a échoué : .*délai dépassé/);
  quotaIs(READ);
  await click(find("[data-test=provider-recheck]"));
  assert.equal(forced().length, 2);
  assert.equal(pill(find), "Connecté");
});

test("463:C6 the foot's « Vérifier » tries the account, and says it is verified", async () => {
  const { find } = await shown(IN);
  gateway.on("POST /api/account/check", { account: "claude", ok: true, why: "", at: new Date().toISOString() });
  await click(find("[data-test=provider-check]"));
  assert.equal(gateway.to("POST /api/account/check").length, 1);
  assert.match(find("[data-test=provider-checked]")!.textContent!, /vérifiée/);
});

test("463:C7 an account that is not the expected one has the pill « Autre compte »", async () => {
  const { find } = await shown({ ...IN, expected: { email: "jean@example.org", seen: "marie@example.org", seen_at: null, differs: true } });
  assert.equal(pill(find), "Autre compte");
  assert.ok(find("[data-test=account-expect]"));
});

const VOUT = { ...OUT, harness: "vibe", hint: "", source: "" };
const VIN = { ...VOUT, logged_in: true, method: "api_key", provider: "mistral", hint: "abcd", source: ".env", plan: "chat" };
const VLOGIN = { url: "https://console.mistral.ai/api-keys", started_at: "2026-12-07T10:00:00Z", wants: "key" };
const month = { kind: "month", used: 0.42, resets_at: "2999-12-14T09:00:00Z", status: "allowed", reset: false, level: "ok", target: null, pace: "unknown", beyond: "refused" };
const MONTH = { reading: { seen_at: "2026-12-07T10:00:00Z", windows: [month], source: "provider", session_name: "", blank: "" }, level: "ok", fresh: true, probed_at: "2026-12-07T10:00:00Z", problem: "", pacing: null, closed: null };
const vshown = async (account: object, quota: object = MONTH) => {
  gateway.on("GET /api/account", account);
  quotaIs(quota);
  const m = await mount(Region, { harness: "vibe" });
  await settle();
  return m;
};
const TESTS = (find: (s: string) => Element | null) => ["provider-head", "provider-state", "provider-steps", "provider-step-1", "provider-step-2", "provider-step-3", "account-login-start"].map((id) => !!find(`[data-test=${id}]`));

test("463:C6 Mistral Vibe has the same head, steps and foot as Claude Code, its pill neutral when not connected", async () => {
  const claude = await shown(OUT);
  const vibe = await vshown(VOUT);
  assert.deepEqual(TESTS(vibe.find), TESTS(claude.find));
  assert.match(vibe.find("[data-test=provider-head]")!.textContent!, /Mistral Vibe/);
  assert.equal(pill(vibe.find), "Non connecté");
  assert.equal(vibe.find("[data-test=provider-state]")!.getAttribute("data-tone"), "neutral");
  assert.equal(claude.find("[data-test=provider-state]")!.getAttribute("data-tone"), "bad");
  assert.deepEqual(steps(vibe.findAll), ["wait", "wait", "wait"]);
  assert.equal(vibe.find("[data-test=provider-check]"), null);
  assert.equal(vibe.find("[data-test=account-logout]"), null);
  assert.deepEqual(vibe.findAll("button").map((b) => b.getAttribute("data-test")), ["account-login-start", "account-use-api", "provider-remove"], "« Se connecter », « Utiliser une clé API », and « Retirer » in the foot");
});

test("463:C6 connected, Mistral Vibe has the foot of Claude Code: « Vérifier » and « Se déconnecter »", async () => {
  const { find } = await vshown(VIN);
  assert.equal(pill(find), "Connecté");
  assert.ok(find("[data-test=provider-foot] [data-test=provider-check]"));
  assert.ok(find("[data-test=provider-foot] [data-test=account-logout]"));
  assert.equal(find("[data-test=account-expected]"), null, "Vibe does not say who: no account to expect");
});

test("with no key, the command that signs in stays under the steps, with no button of its own", async () => {
  const { find } = await vshown(VOUT);
  const terminal = find(".terminal")!;
  assert.match(terminal.textContent!, /debussy account login --harness vibe/);
  assert.ok(find("[data-test=provider-steps]")!.compareDocumentPosition(terminal) & 4, "the command comes after the steps");
});

test("463:C8 « Se connecter » opens the console, takes the key in a masked field, trimmed, sent once, then forgotten", async () => {
  const { find, findAll } = await vshown(VOUT, { ...MONTH, reading: null });
  gateway.on("POST /api/account/login", VLOGIN);
  await click(find("[data-test=account-login-start]"));
  assert.equal(gateway.to("POST /api/account/login")[0]!.query?.harness, "vibe");
  assert.deepEqual(steps(findAll), ["current", "wait", "wait"]);
  assert.equal(find("[data-test=account-login-url]")!.getAttribute("href"), VLOGIN.url);
  const field = find("[data-test=account-login-code]") as HTMLInputElement;
  assert.equal(field.type, "password");
  assert.equal(field.autocomplete, "off");
  gateway.on("POST /api/account/login/code", VIN);
  await type(field, "  sk-secret-1234 ");
  await click(find("[data-test=account-login-send]"));
  assert.deepEqual(gateway.to("POST /api/account/login/code").map((c) => c.body), [{ code: "sk-secret-1234" }]);
  assert.equal(field.value, "");
  assert.equal(pill(find), "Connecté");
  assert.equal(forced().length, 1, "the month is read once the key is kept");
});

test("463:C8 a refused key puts its notice under step 2, the page keeps no key, and « Recommencer » starts another login", async () => {
  const { find, findAll } = await vshown(VOUT);
  gateway.on("POST /api/account/login", VLOGIN);
  gateway.on("POST /api/account/login/code", () => { throw gateway.failure(422, "KEY_REFUSED: pas pris"); });
  await click(find("[data-test=account-login-start]"));
  await type(find("[data-test=account-login-code]"), "sk-refused-9999wxyz");
  await click(find("[data-test=account-login-send]"));
  assert.deepEqual(steps(findAll), ["done", "failed", "wait"]);
  assert.match(find("[data-test=provider-step-2] [role=alert]")!.textContent!, /Clé refusée par Mistral : .*KEY_REFUSED/);
  assert.doesNotMatch(find("[data-test=provider-region]")!.textContent!, /9999wxyz/);
  assert.doesNotMatch((find("[data-test=account-login-code]") as HTMLInputElement).value, /9999wxyz/);
  await click(find("[data-test=account-login-again]"));
  assert.equal(gateway.to("POST /api/account/login").length, 2);
});

test("463:C10 a key given is never drawn back: only its last four characters and where it is read from; the plan is said in words", async () => {
  const text = async (plan: string) => {
    const { find, unmount } = await vshown({ ...VIN, plan });
    assert.match(find("[data-test=provider-who]")!.textContent!, /…abcd/);
    await click(find(".disclosure__head"));
    const said = find("[data-test=provider-region]")!.textContent!;
    unmount();
    return said;
  };
  const chat = await text("chat");
  assert.match(chat, /…abcd/);
  assert.match(chat, /\.env/);
  assert.match(chat, /abonnement/);
  assert.match(await text("api"), /API/);
  assert.match(await text(""), /inconnue tant que Vibe n'a pas tourné/);
  assert.equal((await vshown(VIN)).find("input"), null, "no field once the key is in place");
});

test("463:C10 connected, the month is the gauge of the body, and logging out says the key is not revoked at Mistral", async () => {
  const { find } = await vshown(VIN);
  assert.match(find("[data-test=quota-month]")!.textContent!, /42 %/);
  assert.match(find("[data-test=provider-foot]")!.textContent!, /pas révoquée chez Mistral/);
});

test("463:C10 « Vérifier » tries the key, and says it is verified, or why not; « Se déconnecter » logs out", async () => {
  const { find } = await vshown(VIN);
  gateway.on("POST /api/account/check", { account: VIN, ok: true, why: "", at: new Date().toISOString() });
  await click(find("[data-test=provider-check]"));
  assert.equal(gateway.to("POST /api/account/check")[0]!.query?.harness, "vibe");
  assert.match(find("[data-test=provider-checked]")!.textContent!, /vérifiée/);
  gateway.on("POST /api/account/check", { account: VIN, ok: false, why: "Error: Invalid API key", at: new Date().toISOString() });
  await click(find("[data-test=provider-check]"));
  assert.match(find("[data-test=provider-checked]")!.textContent!, /Invalid API key/);
  gateway.on("POST /api/account/logout", VOUT);
  await click(find("[data-test=account-logout]"));
  await click(find("[data-test=account-logout-confirm]"));
  assert.equal(gateway.to("POST /api/account/logout")[0]!.query?.harness, "vibe");
  assert.equal(pill(find), "Non connecté");
});

test("463:C10 a failure of the month's reading after the key is kept says « Connecté, non vérifié »", async () => {
  const { find, findAll } = await vshown(VOUT, { ...MONTH, reading: null });
  gateway.on("POST /api/account/login", VLOGIN);
  gateway.on("POST /api/account/login/code", VIN);
  quotaIs({ ...MONTH, reading: null, problem: "Mistral n'a pas répondu" });
  await click(find("[data-test=account-login-start]"));
  await click(find("[data-test=account-login-send]"));
  assert.equal(pill(find), "Connecté, non vérifié");
  assert.deepEqual(steps(findAll), ["done", "done", "failed"]);
});

const FOUND = { ...IN, email: "jc@example.org" };
const VFOUND = { ...VOUT, logged_in: true, method: "api_key", provider: "mistral", plan: "chat", hint: "abcd", source: "~/.vibe/.env" };

test("463:C13 a section not connected says what this machine has, and says nothing to click when it has nothing", async () => {
  gateway.on("GET /api/account/found", FOUND);
  const { find } = await shown(OUT);
  assert.match(find("[data-test=provider-found]")!.textContent!, /Connexion trouvée : jc@example\.org/);
  assert.ok(find("[data-test=provider-use-found]"));
  gateway.on("GET /api/account/found", OUT);
  const none = await shown(OUT);
  assert.match(none.find("[data-test=provider-found]")!.textContent!, /Rien sur cette machine/);
  assert.equal(none.find("[data-test=provider-use-found]"), null);
});

test("463:C13 « Utiliser cette connexion » adopts, reads the account every 3 s until it is connected, and checks it", async () => {
  gateway.on("GET /api/account/found", FOUND);
  const { find } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/adopt", { ...OUT, login: LOGIN });
  gateway.on("GET /api/account", { ...OUT, login: LOGIN });
  await click(find("[data-test=provider-use-found]"));
  assert.equal(gateway.to("POST /api/account/adopt").length, 1);
  assert.equal(gateway.to("POST /api/account/adopt")[0]!.query?.harness, "claude");
  gateway.on("GET /api/account", IN);
  await tick(3_000);
  assert.equal(pill(find), "Connecté");
  assert.equal(forced().length, 1);
});

test("463:C13 an adoption waiting for the sign-in reads nothing while the tab is hidden, and reads at once when it is shown", async (t) => {
  t.after(() => { delete (document as { hidden?: boolean }).hidden; });
  gateway.on("GET /api/account/found", FOUND);
  const { find } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/adopt", { ...OUT, login: LOGIN });
  gateway.on("GET /api/account", { ...OUT, login: LOGIN });
  await click(find("[data-test=provider-use-found]"));
  Object.defineProperty(document, "hidden", { configurable: true, get: () => true });
  const before = gateway.to("GET /api/account").length;
  await tick(30_000);
  assert.equal(gateway.to("GET /api/account").length, before, "a hidden tab reads nothing");
  gateway.on("GET /api/account", IN);
  Object.defineProperty(document, "hidden", { configurable: true, get: () => false });
  document.dispatchEvent(new Event("visibilitychange"));
  await tick(0);
  assert.equal(pill(find), "Connecté");
});

test("463:C13 an adoption that never concludes stops after 2 minutes and says so, leaving the paste", async () => {
  gateway.on("GET /api/account/found", FOUND);
  const { find } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/adopt", { ...OUT, login: LOGIN });
  gateway.on("GET /api/account", { ...OUT, login: LOGIN });
  await click(find("[data-test=provider-use-found]"));
  for (let i = 0; i < 40; i++) await tick(3_000);
  const reads = gateway.to("GET /api/account").length;
  await tick(30_000);
  assert.equal(gateway.to("GET /api/account").length, reads);
  assert.match(find("[data-test=provider-found] [role=alert]")!.textContent!, /rien n'est arrivé en 2 minutes/);
  assert.ok(find("[data-test=account-login-code]"));
});

test("an adoption is waited for until its login has ended, not only until the account is logged in", async () => {
  gateway.on("GET /api/account/found", FOUND);
  const { find } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/adopt", { ...IN, login: LOGIN });   // the credential is written, `claude auth login` has not exited
  gateway.on("GET /api/account", { ...IN, login: LOGIN });
  await click(find("[data-test=provider-use-found]"));
  const reads = () => gateway.to("GET /api/account").length;
  const before = reads();
  await tick(3_000);
  assert.equal(reads(), before + 1);
  assert.equal(forced().length, 0, "no probe yet: the provider is not added until the login has ended");
  gateway.on("GET /api/account", IN);
  await tick(3_000);
  assert.equal(reads(), before + 2, "the read that sees the login ended is the one that makes it a connection");
  assert.equal(forced().length, 1);
  await tick(30_000);
  assert.equal(reads(), before + 2);
});

test("an adoption whose login never ends, the account logged in, stops after 2 minutes and says so, never « Connecté » unverified", async () => {
  gateway.on("GET /api/account/found", FOUND);
  const { find } = await shown(OUT, NOT_READ);
  gateway.on("POST /api/account/adopt", { ...IN, login: LOGIN });
  gateway.on("GET /api/account", { ...IN, login: LOGIN });
  await click(find("[data-test=provider-use-found]"));
  for (let i = 0; i < 40; i++) await tick(3_000);
  assert.notEqual(pill(find), "Connecté");
  assert.match(find("[data-test=provider-found] [role=alert]")!.textContent!, /rien n'est arrivé en 2 minutes/);
  assert.equal(forced().length, 0);
  gateway.on("POST /api/account/login/code", IN);   // the code pasted ends the login: the connection, then its check
  await click(find("[data-test=account-login-send]"));
  assert.equal(forced().length, 1);
  assert.ok(find("[data-test=provider-who]"));
});

test("463:C13 a Mistral key found says its end, never the key; a key refused shows under the button", async () => {
  gateway.on("GET /api/account", VOUT);
  gateway.on("GET /api/account/found", VFOUND);
  quotaIs(NOT_READ);
  const { find } = await mount(Region, { harness: "vibe" });
  await settle();
  assert.match(find("[data-test=provider-found]")!.textContent!, /Forfait trouvé : clé …abcd · ~\/\.vibe\/\.env · chat/);
  gateway.on("POST /api/account/adopt", () => { throw gateway.failure(422, "KEY_REFUSED: Mistral n'a pas pris la clé"); });
  assert.equal(find("[data-test=provider-use-found]")!.textContent!.trim(), "Utiliser cette clé");
  await click(find("[data-test=provider-use-found]"));
  assert.match(find("[data-test=provider-found] [role=alert]")!.textContent!, /n'a pas pris la clé/);
});

test("463:C14 Mistral not connected speaks of the plan; « Utiliser une clé API » and « Revenir au forfait » only change the words", async () => {
  const { find, findAll } = await vshown(VOUT);
  const text = () => find("[data-test=provider-region]")!.textContent!;
  assert.match(find(".connect__title")!.textContent!, /^Connecter votre forfait Mistral$/);
  assert.match(find("[data-test=provider-step-1]")!.textContent!, /Ouvrir la console Mistral/);
  assert.match(find("[data-test=provider-step-3]")!.textContent!, /Vérification automatique/);
  const before = steps(findAll);
  await click(find("[data-test=account-use-api]"));
  assert.match(find(".connect__title")!.textContent!, /^Connecter une clé API Mistral$/);
  assert.match(text(), /facturée à l'usage|pas de quota/i);
  assert.equal(find("[data-test=account-use-api]"), null);
  assert.deepEqual(steps(findAll), before, "only the words change");
  assert.equal(gateway.to("POST /api/account/login").length, 0, "nothing is asked of the gateway");
  await click(find("[data-test=account-use-plan]"));
  assert.match(find(".connect__title")!.textContent!, /^Connecter votre forfait Mistral$/);
  assert.ok(find("[data-test=account-use-api]"));
});

test("463:C14 the title of a connected Mistral comes from the type Vibe read: forfait, clé API, or the other type as said", async () => {
  const who = async (plan: string) => {
    const { find, unmount } = await vshown({ ...VIN, plan });
    const name = find("[data-test=provider-who] .who__name")!.textContent!.trim();
    unmount();
    return name;
  };
  assert.equal(await who("chat"), "Forfait Mistral");
  assert.equal(await who("api"), "Clé API Mistral");
  assert.equal(await who("team"), "team");
});

test("463:C14 an API key connected says « Clé API : pas de quota », with no gauge, no « Relire », no reading and no probe", async () => {
  const { find } = await vshown({ ...VOUT, ...VIN, plan: "api" }, { ...MONTH, reading: { ...MONTH.reading, windows: [], blank: "billed" } });
  assert.equal(pill(find), "Connecté");
  assert.match(find("[data-test=quota-api]")!.textContent!, /Clé API : pas de quota/);
  assert.equal(find("[data-test=quota-measure]"), null);
  assert.equal(find("[data-test=quota-seen]"), null);
  assert.equal(find("[role=status]"), null);
  assert.equal(forced().length, 0, "no forced probe: nothing to read");
});

test("463:C14 an API key just given is connected at once, the probe is not asked; « Vérifier » is its only check", async () => {
  const { find } = await vshown(VOUT, { ...MONTH, reading: null });
  gateway.on("POST /api/account/login", VLOGIN);
  gateway.on("POST /api/account/login/code", { ...VIN, plan: "api" });
  await click(find("[data-test=account-login-start]"));
  await click(find("[data-test=account-login-send]"));
  assert.equal(pill(find), "Connecté");
  assert.equal(forced().length, 0, "no forced probe: nothing to read");
  assert.ok(find("[data-test=provider-foot] [data-test=provider-check]"));
});
