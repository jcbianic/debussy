import { test } from "node:test";
import assert from "node:assert/strict";
import { accountFacts, accountVerdict, type Account } from "./account.ts";

const account = (o: Partial<Account>): Account =>
  ({ logged_in: true, method: "claude.ai", provider: "firstParty", email: "", organization: "", plan: "", expires_at: "", login: null, ...o });

test("the verdict says who is logged in, or that no one is", () => {
  assert.deepEqual(accountVerdict(account({ email: "jean@example.org" })), { tone: "ok", text: "Connecté : jean@example.org" });
  assert.deepEqual(accountVerdict(account({})), { tone: "ok", text: "Connecté" });
  assert.equal(accountVerdict(account({ logged_in: false })).tone, "bad");
});

test("the facts name the plan and the provider, and leave out what Claude Code does not say", () => {
  const facts = accountFacts(account({ email: "jean@example.org", plan: "max", organization: "Atelier" }));
  assert.deepEqual(facts.map((f) => [f.label, f.value]), [
    ["Email", "jean@example.org"], ["Organisation", "Atelier"], ["Offre", "Claude Max"], ["Fournisseur", "Anthropic"], ["Méthode", "claude.ai"],
  ]);
  const raw = accountFacts(account({ plan: "galactic", provider: "elsewhere", method: "", expires_at: "2027-01-01" }));
  assert.deepEqual(raw.map((f) => f.value), ["galactic", "elsewhere", "2027-01-01"]);
});
