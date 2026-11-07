import { test } from "node:test";
import assert from "node:assert/strict";
import { SERVICE_UNITS, parseReleaseCommand } from "../../contract-guildery/releases.ts";
import { WAIT_BACK_BUILD_TRIES, WAIT_BACK_TRIES, canRebuild, consoleBuild, consoleQuery, healthProbe, lag, landingBlock, relationText, remoteText, serviceRows, servicesCommand, waitBack, waitTries } from "./services.ts";
import { L } from "./labels.ts";
import type { ServicesVersions } from "./services.ts";

test("la commande de redémarrage d'une unité est valide pour le contrat", () => {
  assert.deepEqual(servicesCommand("gateway"), { kind: "services-restart", units: ["gateway"] });
  assert.deepEqual(servicesCommand("console2"), { kind: "services-restart", units: ["console2"] });
  for (const u of SERVICE_UNITS) assert.deepEqual(parseReleaseCommand(servicesCommand(u)), servicesCommand(u));
});

test("la commande de reconstruction : la console seule, build:true, valide pour le contrat", () => {
  assert.deepEqual(servicesCommand("console2", true), { kind: "services-restart", units: ["console2"], build: true });
  assert.deepEqual(parseReleaseCommand(servicesCommand("console2", true)), servicesCommand("console2", true));
  assert.deepEqual(servicesCommand("console2", false), servicesCommand("console2"));   // pas de build:false : la passerelle le refuse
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

// ── ce sur quoi chaque pièce tourne, face à la pointe de origin/main ──
const same = { kind: "same" } as const;
const view = {
  remote: { sha: "aaaaaaa", source: "live" },
  gateway: { sha: "bbbbbbb", relation: { kind: "behind", count: 2 } },
  core: { sha: "ccccccc", relation: { kind: "ahead", count: 9 } },
  console: { sha: "aaaaaaa", relation: same },
} as const;

test("la relation avec la pointe se dit en français simple", () => {
  assert.equal(relationText({ kind: "same" }), "à jour");
  assert.equal(relationText({ kind: "ahead", count: 9 }), "en avance de 9");
  assert.equal(relationText({ kind: "behind", count: 2 }), "en retard de 2");
  assert.equal(relationText({ kind: "unknown" }), "écart inconnu");
});

test("la pointe distante : le SHA, marquée « dernier fetch » quand ce n'est pas le direct, « inconnu » sans rien", () => {
  assert.equal(remoteText({ sha: "aaaaaaa", source: "live" }), "aaaaaaa");
  assert.equal(remoteText({ sha: "aaaaaaa", source: "fetched" }), "aaaaaaa (dernier fetch)");
  assert.equal(remoteText({ source: "none" }), "inconnu");
  assert.equal(remoteText(null), "inconnu");
});

test("trois lignes : console, passerelle, cœur et tick ; seules les deux premières se redémarrent", () => {
  const rows = serviceRows(view, "aaaaaaa");
  assert.deepEqual(rows.map((r) => r.key), ["console2", "gateway", "core"]);
  assert.deepEqual(rows.map((r) => r.unit), ["console2", "gateway", undefined]);
  assert.deepEqual(rows.map((r) => [r.commit, r.relation]), [["aaaaaaa", "à jour"], ["bbbbbbb", "en retard de 2"], ["ccccccc", "en avance de 9"]]);
});

test("la console non construite se dit « dev », sans relation ; sans vue, la console garde son commit et les autres le disent", () => {
  assert.deepEqual(serviceRows({ ...view, console: undefined }, "dev")[0], { key: "console2", unit: "console2", commit: "dev", relation: null });
  const rows = serviceRows(null, "abc1234def");
  assert.deepEqual(rows[0], { key: "console2", unit: "console2", commit: "abc1234", relation: null });
  assert.deepEqual(rows.slice(1).map((r) => [r.commit, r.relation]), [[null, null], [null, null]]);
  assert.equal(serviceRows(null, "")[0]!.commit, "inconnu");
});

test("le commit de la console envoyé à la passerelle : un SHA seulement", () => {
  assert.equal(consoleBuild("abc1234def"), "abc1234def");
  assert.equal(consoleBuild("dev"), undefined);
  assert.equal(consoleBuild(undefined), undefined);
});

// ── reconstruire : seulement quand le code a changé depuis le build, et que ce build est un SHA ──
test("canRebuild : vrai seulement avec console.stale === true et un build SHA", () => {
  const stale = (v: boolean | undefined) => ({ ...view, console: { sha: "aaaaaaa", relation: same, ...(v === undefined ? {} : { stale: v }) } });
  assert.equal(canRebuild(stale(true), "abc1234def"), true);
  assert.equal(canRebuild(stale(true), "dev"), false);
  assert.equal(canRebuild(stale(true), "shots"), false);
  assert.equal(canRebuild(stale(true), undefined), false);
  assert.equal(canRebuild(stale(false), "abc1234def"), false);
  assert.equal(canRebuild(stale(undefined), "abc1234def"), false);   // inconnu : pas de bouton
  assert.equal(canRebuild({ ...view, console: undefined }, "abc1234def"), false);
  assert.equal(canRebuild(null, "abc1234def"), false);
});

test("waitTries : 60 sondes sans reconstruction, 900 avec", () => {
  assert.equal(WAIT_BACK_BUILD_TRIES, 900);
  assert.equal(waitTries(false), WAIT_BACK_TRIES);
  assert.equal(waitTries(true), WAIT_BACK_BUILD_TRIES);
  assert.equal(waitTries(undefined), 60);
});

test("waitBack : `failed` vrai au 3e essai arrête l'attente avec \"failed\", après 3 sondes", async () => {
  const p = probeOf([true]);   // la console n'est jamais tombée : la reconstruction a échoué, rien n'a redémarré
  let asked = 0;
  assert.equal(await waitBack(p.probe, p.sleep, 900, () => ++asked >= 3), "failed");
  assert.deepEqual(p.calls, { probe: 3, sleep: 2 });
});

test("waitBack : un retour après chute reste « revenu » même avec `failed`, et `failed` faux ne change rien", async () => {
  const p = probeOf([true, false, true]);
  assert.equal(await waitBack(p.probe, p.sleep, 10, () => false), true);
  assert.equal(p.calls.probe, 3);
  const never = probeOf([true]);
  assert.equal(await waitBack(never.probe, never.sleep, 3, () => false), false);
});

test("la requête /api/services porte le build de la console ; sans SHA (dev, démo), aucune requête", () => {
  assert.deepEqual(consoleQuery("abc1234def"), { console: "abc1234def" });
  assert.equal(consoleQuery("dev"), undefined);
  assert.equal(consoleQuery(undefined), undefined);
});

const viewOf = (o: { source?: "live" | "fetched" | "none"; local?: boolean; console?: number; gateway?: number; core?: number; sha?: boolean }): ServicesVersions => {
  const piece = (missing: number | undefined) => ({ sha: o.sha === false ? undefined : "abc1234", relation: same, missing });
  return {
    remote: { sha: "def5678", source: o.source ?? "live", local: o.local ?? true },
    gateway: piece(o.gateway), core: piece(o.core),
    ...(o.console === undefined ? {} : { console: piece(o.console) }),
  };
};

test("lag : sans vue, hors ligne, à jour ou en avance, la pastille reste éteinte", () => {
  assert.equal(lag(null), null);
  assert.equal(lag(viewOf({ source: "fetched", console: 1, gateway: 3, core: 0 })), null);
  assert.equal(lag(viewOf({ source: "none", gateway: 3 })), null);
  assert.equal(lag(viewOf({ console: 0, gateway: 0, core: 0 })), null);
  const ahead = viewOf({ console: 0, gateway: 0, core: 0 });
  ahead.core = { sha: "abc1234", relation: { kind: "ahead", count: 4 }, missing: 0 };
  assert.equal(lag(ahead), null);
});

test("lag : le retard est le plus grand des trois, même sans la console", () => {
  assert.deepEqual(lag(viewOf({ console: 1, gateway: 3, core: 0 })), { count: 3 });
  assert.deepEqual(lag(viewOf({ gateway: 2, core: 5 })), { count: 5 });
});

test("lag : la pointe absente en local se dit « en retard » sans nombre, sinon rien", () => {
  assert.deepEqual(lag(viewOf({ local: false })), { count: null });
  assert.equal(lag(viewOf({ local: true })), null);
  assert.equal(lag(viewOf({ local: false, sha: false })), null);
});

test("lag : les libellés de la pastille", () => {
  assert.equal(L.services.lag(3), "3 commits de retard");
  assert.equal(L.services.lag(1), "1 commit de retard");
  assert.equal(L.services.lag(null), "En retard");
  assert.ok(L.services.lagAria(3).includes("origin/main") && L.services.lagAria(3).includes("Machine"));
});
