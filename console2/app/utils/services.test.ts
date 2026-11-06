import { test } from "node:test";
import assert from "node:assert/strict";
import { SERVICE_UNITS, parseReleaseCommand } from "../../contract-guildery/releases.ts";
import { healthProbe, landingBlock, servicesCommand, waitBack } from "./services.ts";

test("la commande de redémarrage d'une unité est valide pour le contrat", () => {
  assert.deepEqual(servicesCommand("gateway"), { kind: "services-restart", units: ["gateway"] });
  assert.deepEqual(servicesCommand("console2"), { kind: "services-restart", units: ["console2"] });
  for (const u of SERVICE_UNITS) assert.deepEqual(parseReleaseCommand(servicesCommand(u)), servicesCommand(u));
});

test("les deux unités montrées sont celles de la passerelle, la console d'abord", () => {
  assert.deepEqual([...SERVICE_UNITS], ["console2", "gateway"]);
});

test("un atterrissage en cours explique le bouton désactivé, une file d'attente non", () => {
  assert.equal(landingBlock([]), null);
  assert.equal(landingBlock([{ task: "t1", title: "Une carte" }]), null);
  assert.equal(landingBlock([{ task: "t1", title: "Une carte", landing: { phase: "queued" } }]), null);   // le 409 de la passerelle protège ; ici on explique seulement
  const reason = landingBlock([{ task: "t0", title: "Autre" }, { task: "t1", title: "Une carte", landing: { phase: "running" } }]);
  assert.ok(reason !== null && reason.includes("Une carte"), String(reason));
  assert.ok(landingBlock([{ task: "t2", landing: { phase: "running" } }])?.includes("t2"));   // sans titre : l'identifiant
});

const probeOf = (script: boolean[]) => {
  const calls = { probe: 0, sleep: 0 };
  return {
    calls,
    probe: async () => { const ok = script[Math.min(calls.probe++, script.length - 1)]; if (!ok) throw new Error("down"); return "ok"; },
    sleep: async () => { calls.sleep++; },
  };
};

test("waitBack : vrai quand la sonde a échoué puis répond de nouveau", async () => {
  const p = probeOf([false, false, true]);
  assert.equal(await waitBack(p.probe, p.sleep, 10), true);
  assert.deepEqual(p.calls, { probe: 3, sleep: 2 });
});

test("waitBack : faux après `tries` échecs, sans attente de trop", async () => {
  const p = probeOf([false]);
  assert.equal(await waitBack(p.probe, p.sleep, 4), false);
  assert.equal(p.calls.probe, 4);
});

test("waitBack : une sonde qui répond encore (la relance n'a pas commencé) n'est pas un retour", async () => {
  const p = probeOf([true, true, false, true]);
  assert.equal(await waitBack(p.probe, p.sleep, 10), true);
  assert.equal(p.calls.probe, 4);
  const never = probeOf([true]);
  assert.equal(await waitBack(never.probe, never.sleep, 3), false);
});

test("healthProbe : /api/health qui répond 200 avec ok:false (la passerelle est tombée) est un échec, ok:true une réponse", async () => {
  await assert.rejects(healthProbe(async () => ({ ok: false, core: false, reason: "le cœur ne répond pas en 3 s" }))(), /le cœur ne répond pas/);
  await assert.rejects(healthProbe(async () => ({ ok: false }))());
  await assert.rejects(healthProbe(async () => null)());
  assert.deepEqual(await healthProbe(async () => ({ ok: true, core: true }))(), { ok: true, core: true });
});

test("waitBack avec healthProbe : la passerelle seule redémarre, /api/health répond ok:false puis ok:true, la page se recharge", async () => {
  const answers = [{ ok: true }, { ok: false }, { ok: false }, { ok: true }];
  let i = 0;
  assert.equal(await waitBack(healthProbe(async () => answers[Math.min(i++, answers.length - 1)]), async () => {}, 10), true);
  assert.equal(i, 4);
});
