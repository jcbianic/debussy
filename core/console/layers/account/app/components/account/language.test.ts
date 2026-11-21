// The account's presenters in English: the words are the catalogue's, the data (emails, plans, the probe's problem) stays as it is.
import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Expected from "./Expected.vue";
import Link from "./Link.vue";
import Login from "./Login.vue";
import Logout from "./Logout.vue";
import Quota from "./Quota.vue";
import QuotaCard from "./QuotaCard.vue";

const NONE = { email: "", seen: "jean@example.org", seen_at: "2026-11-09T09:00:00Z", differs: false };
const OTHER = { email: "jean@example.org", seen: "marie@example.org", seen_at: "2026-11-09T09:00:00Z", differs: true };
const win = { kind: "seven_day", used: 0.77, resets_at: "", status: "allowed_warning", reset: false, level: "warn", target: 0.5, pace: "above" };
const quota = (expected = NONE) => ({ reading: { seen_at: "2026-11-09T09:00:00Z", windows: [win], source: "run", session_name: "alpha" }, level: "warn", fresh: true, probed_at: null, problem: "boom", expected });
const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();

test("the expected account, the login and the logout say their words in English", async () => {
  await inLanguage("en", async () => {
    const props = { email: "jean@example.org", expected: NONE, busy: false, failure: "" };
    assert.match(text((await mount(Expected, props)).find("[data-test=account-expected]")), /^The instance's accountThis instance expects no account/);
    assert.equal(text((await mount(Expected, props)).find("[data-test=account-expect]")), "Expect this account for this instance");
    assert.match(text((await mount(Expected, { ...props, expected: OTHER })).find("[data-test=account-expected]")), /Claude Code is connected to marie@example.org, but this instance expects jean@example.org.*Reconnect Claude Code to jean@example.org/);
    assert.equal(text((await mount(Expected, { ...props, expected: { ...NONE, email: "jean@example.org" } })).find("[data-test=account-expect-none]")), "Stop expecting an account");
    const idle = await mount(Login, { login: null, starting: false, sending: false, failure: "" });
    assert.equal(text(idle.find("h2")), "Connect Claude Code");
    assert.equal(text(idle.find("[data-test=account-login-start]")), "Log in");
    const underway = await mount(Login, { login: { url: "https://claude.example/oauth", started_at: "" }, starting: false, sending: false, failure: "" });
    assert.equal(text(underway.find("[data-test=account-login-url]")), "open the login page");
    assert.equal(text(underway.find("[data-test=account-login-send]")), "Confirm");
    assert.equal((underway.find("[data-test=account-login-code]") as HTMLInputElement).placeholder, "Login code");
    assert.equal(text((await mount(Logout, { busy: false })).find("[data-test=account-logout]")), "Log out");
    assert.equal((await mount(Link, { current: false, collapsed: false })).find("[data-test=account-link]")!.getAttribute("aria-label"), "Claude Code account");
  });
});

test("the quota, its card and its popover say their words in English", async () => {
  await inLanguage("en", async () => {
    const full = await mount(Quota, { quota: quota(), busy: false, failure: "" });
    assert.match(text(full.find("[data-test=quota-seven_day]")), /77 %.*7 days/);
    assert.equal(text(full.find("[data-test=quota-pace-seven_day]")), "above target (target 50 %)");
    assert.match(text(full.find("[data-test=quota-seen]")), /^read .* by session alpha$/);
    assert.equal(text(full.find("[data-test=quota-measure]")), "Measure now");
    assert.match(text(full.find("[data-test=account-quota]")), /The probe failed: boom/);
    assert.equal(text((await mount(Quota, { quota: null, busy: false, failure: "" })).find("[data-test=quota-seen]")), "The quota cannot be read: the gateway is not answering.");
    const card = await mount(QuotaCard, { quota: quota(OTHER), account: null, leaving: false, failure: "" });
    assert.equal(text(card.find("[data-test=quota-card-other]")), "other account");
    assert.match(card.find("[data-test=quota-card]")!.getAttribute("title")!, /Claude Code is connected to marie@example.org/);
    assert.equal(text(card.find("[data-test=quota-card] small")), "7 d");
  });
});
