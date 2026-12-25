import { test } from "node:test";
import assert from "node:assert/strict";
import { mount } from "../../../../../test/mount.ts";
import { inLanguage } from "../../../../../test/i18n.ts";
import Attention from "./Attention.vue";
import Boards from "./Boards.vue";
import DebussyPanel from "./DebussyPanel.vue";
import DefinitionPanel from "./DefinitionPanel.vue";
import DirectorAvatar from "./DirectorAvatar.vue";
import Restart from "./Restart.vue";
import Transition from "./Transition.vue";
import UpdateActs from "./UpdateActs.vue";

const text = (el: Element | null) => el!.textContent!.replace(/\s+/g, " ").trim();
const NOW = Date.parse("2026-11-08T12:00:00Z");
const instance = { folder: "/src/demo", id: "demo", name: "Demo", version: "0.3.0", icon: null, language: "en", product: "acme/demo", ports: { gateway: 3151, console: 3150 } };
const update = { by: "tag", channel: "stable", running: "0.2.0", latest: "0.2.2", behind: ["0.2.1", "0.2.2"], up_to_date: false, source: "pypi", checked_at: "2026-11-08T11:55:00Z" } as never;

test("the attention and the boards say their words in English", async () => {
  await inLanguage("en", async () => {
    const items = [{ kind: "paused", tone: "warn", act: "restart", changes: [], unfilled: [], connectors: [], agents: [] }] as never;
    const a = await mount(Attention, { items, busy: "", clock: () => 0 });
    assert.equal(text(a.find("h2")), "Needs your attention");
    assert.equal(text(a.find("[data-test=attention-act-restart]")), "Restart to apply it");
    await a.find("[data-test=attention-act-restart]")!.dispatchEvent(new Event("click"));
    assert.equal(text(a.find("[data-test=attention-act-restart]")), "Confirm the restart");
    assert.equal(text(a.find("[data-test=attention-cancel]")), "Cancel");
    assert.equal(text((await mount(Attention, { items: [], busy: "", clock: () => 0 })).find("[data-test=attention-none]")), "Nothing is waiting for you.");
    const boards = await mount(Boards);
    assert.match(text(boards.find("[data-test=instance-boards]")), /^BoardsWhat gives the cards' states their meaning.*\(boards\/<id>\.toml\)\. Each board defined has its entry in the sidebar\./);
    assert.equal(text(boards.find("[data-test=instance-boards-link]")), "The instance's boards");
  });
});

test("the definition, the Director and the restart say their words in English", async () => {
  await inLanguage("en", async () => {
    const d = await mount(DefinitionPanel, { running: instance, defined: null, changes: [], problem: "", busy: false, restarting: false, sending: false });
    assert.equal(text(d.find("h2")), "Definition");
    assert.equal(text(d.find("[data-test=definition-state]")), "applied");
    assert.match(text(d.find(".facts")), /^NameDemoIddemoVersion0\.3\.0Productacme\/demoIcon—Ports \(debussy\.toml\)gateway 3151 · console 3150/);
    assert.equal(text(d.find("[data-test=instance-icon-change]")), "Change the icon");
    const moved = await mount(DefinitionPanel, { running: instance, defined: { ...instance, version: "0.4.0" }, changes: [{ field: "version", running: "0.3.0", defined: "0.4.0" }], problem: "", busy: false, restarting: false, sending: false });
    assert.equal(moved.find("dd[data-changed]")!.getAttribute("data-mark"), "changed");
    assert.equal(text(d.find("[data-test=instance-restart]")), "Restart");
    const bad = await mount(DefinitionPanel, { running: instance, defined: null, changes: [], problem: "x", busy: false, restarting: false, sending: false });
    assert.equal(text(bad.find("[data-test=definition-state]")), "unreadable");
    const r = await mount(Restart, { busy: false, restarting: false });
    await r.find("[data-test=instance-restart]")!.dispatchEvent(new Event("click"));
    assert.equal(text(r.find("[data-test=instance-restart-confirm]")), "Confirm the restart");
    const av = await mount(DirectorAvatar, { persona: { key: "director:jean", name: "Jean", avatar: "jean-1" }, sending: false, removing: false, failure: "" });
    assert.equal(text(av.find("h2")), "Director");
    assert.equal(text(av.find("[data-test=director-avatar-change]")), "Change the image");
    assert.equal(text(av.find("[data-test=director-avatar-remove]")), "Remove the image");
  });
});

test("the Debussy panel, its acts and its transition say their words in English", async () => {
  await inLanguage("en", async () => {
    const panel = await mount(DebussyPanel, { update, checking: false, checkError: "", phase: null, clock: () => NOW, updatable: true, applying: false, updating: false, applyError: "", versions: ["0.2.1", "0.2.2"] });
    assert.equal(text(panel.find(".instance-panel__head")), "Debussybehind");
    assert.equal(text(panel.find("[data-test=verdict]")), "2 versions behind: 0.2.1, 0.2.2.");
    assert.equal(text(panel.find(".instance-panel__hint")), "Checked 5 min ago (what it follows: in the rail)");
    const acts = await mount(UpdateActs, { checking: false, updatable: true, applying: false, updating: false, versions: ["0.2.1", "0.2.2"] });
    assert.equal(text(acts.find("[data-test=check]")), "Check now");
    await acts.find("[data-test=apply]")!.dispatchEvent(new Event("click"));
    assert.equal(text(acts.find("[data-test=apply-confirm]")), "Confirm: go to 0.2.2 and restart");
    assert.equal(text(acts.find("[data-test=apply-cancel]")), "Cancel");
    const t = await mount(Transition, { transition: { kind: "restart", phase: "down" }, phase: null, clock: () => NOW });
    assert.equal(text(t.find("b")), "Restarting Debussy");
    assert.match(text(t.find(".instance-panel__hint")), /^The gateway and the console do not answer meanwhile/);
    const upd = { step: "publishing", target: "0.4.0", running: "0.3.0", asked_at: "2026-11-08T11:58:00Z", pr: "42", url: "", others: 2, reason: "", why: "", held: false };
    const going = await mount(Transition, { transition: { kind: "update", phase: "going" }, phase: null, update: upd, clock: () => NOW });
    assert.equal(text(going.find("b")), "Updating Debussy to 0.4.0");
    assert.deepEqual(going.findAll(".instance-steps li").map(text), ["Publication", "Alignment", "Preparation: packages, console alongside", "Ready", "Switching to the new code", "Done"]);
    assert.equal(text(going.find("[data-test=transition-line]")), "Publishing the pin, then merging. It also carries 2 other gestures of the draft.");
    assert.match(text(going.find("[data-test=transition-route]")), /^0\.3\.0 → 0\.4\.0 · asked 2 min ago$/);
    const held = await mount(Transition, { transition: { kind: "update", phase: "going" }, phase: null, update: { ...upd, held: true }, clock: () => NOW });
    assert.equal(text(held.find("b")), "Update to 0.4.0 suspended");
    const conflict = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update: { ...upd, reason: "conflict" }, clock: () => NOW });
    assert.equal(text(conflict.find("b")), "The update to 0.4.0 did not get through: Debussy still runs 0.3.0");
    assert.equal(text(conflict.find("[data-test=transition-draft]")), "See the draft");
    assert.match(text(conflict.find("[data-test=transition-outcome]")), /^Conflict on publication.*the pin stays in the draft, with 2 other gestures\. The Instance Steward resolves the conflict and tells you when to publish again\.$/);
    const alone = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update: { ...upd, reason: "conflict", why: "Pause." }, clock: () => NOW });
    assert.match(text(alone.find("[data-test=transition-outcome]")), /with 2 other gestures\. Pause\. Publishing again calls it again\.$/);
    const failed = await mount(Transition, { transition: { kind: "update", phase: "back" }, phase: null, update: { ...upd, reason: "failed", why: "rate limited" }, clock: () => NOW });
    assert.equal(text(failed.find("[data-test=transition-retry]")), "Try again");
    assert.equal(text(failed.find("[data-test=transition-outcome]")), "The publication failed: rate limited. The pin stays in the draft.");
  });
});
