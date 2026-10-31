import test from "node:test";
import assert from "node:assert/strict";
import type { ReleasePullDetailView } from "../../contract-guildery/releases.ts";
import { pullAgo, pullDayhm, demoName, pullDur, issueUrl, mediaUrl, pullSections, pullUrl, reasonText, stageLabel } from "./pullView.ts";

const NOW = Date.parse("2026-10-31T12:00:00Z");   // 13:00 à Paris, samedi 31
const min = (m: number) => new Date(NOW - m * 60000).toISOString();

const base = (over: Partial<ReleasePullDetailView> = {}): ReleasePullDetailView => ({
  rev: "r", at: min(0), release: "1.6.0", pull: { n: 7, title: "Une PR", state: "open", stage: "ready", url: "https://github.com/o/r/pull/7" },
  reasonKey: "review_ok", reasonArgs: { at: min(5) }, sessions: [], unavailable: [], ...over,
});

test("durées et dates relatives, comme la v1", () => {
  assert.equal(pullDur(min(12), NOW), "12 min");
  assert.equal(pullDur(min(125), NOW), "2 h 05");
  assert.equal(pullAgo(min(0), NOW), "à l'instant");
  assert.equal(pullAgo(min(5), NOW), "il y a 5 min");
  assert.equal(pullAgo(min(180), NOW), "il y a 3 h");
  assert.equal(pullAgo(min(3 * 1440), NOW), "il y a 3 j");
  assert.equal(pullDayhm(min(60), NOW), "12:00");                 // le même jour (Paris) : l'heure seule
  assert.match(pullDayhm(min(3 * 1440), NOW), /^\S+ 28 \d\d:\d\d$/);   // un autre jour : « mer. 28 13:00 »
  assert.equal(pullDur("pas une date", NOW), "");
  assert.equal(pullAgo(undefined, NOW), "");
});

test("chaque raison de prStage a son libellé français", () => {
  const r = (k: string, a: Record<string, unknown> = {}) => reasonText(k, a, NOW);
  assert.equal(r("merged", { at: min(60) }), "intégrée 12:00");
  assert.equal(r("worker_running", { since: min(30) }), "musicien au travail depuis 30 min");
  assert.equal(r("review_running", { since: min(65) }), "revue en cours depuis 1 h 05");
  assert.equal(r("draft"), "brouillon");
  assert.equal(r("approved", { at: min(60) }), "approuvée le 12:00 : attend ci-fast vert puis le merge");
  assert.equal(r("director_feedback", { at: min(60) }), "tes retours du 12:00");
  assert.equal(r("never_reviewed"), "jamais revue par la Guildery");
  assert.equal(r("commits_unreviewed", { at: min(10) }), "commits poussés il y a 10 min, pas encore revus");
  assert.equal(r("base_blocked", { wait: "#12" }), "bloquée par la base, attend #12");
  assert.equal(r("base_blocked"), "bloquée par la base, attend un correctif");
  assert.equal(r("fixes_requested", { at: min(60) }), "revue du 12:00 : corrections demandées");
  assert.equal(r("demo_running", { since: min(3) }), "démo en cours depuis 3 min");
  assert.equal(r("demo_due"), "revue OK, démo à faire");
  assert.equal(r("review_ok", { at: min(5) }), "revue OK il y a 5 min");
  assert.equal(r("clé_future"), "clé_future");
  assert.equal(reasonText("draft", undefined, NOW), "brouillon");
});

test("étapes : libellés de la v1", () => {
  assert.equal(stageLabel("ready"), "Pour toi");
  assert.equal(stageLabel("mergeq"), "File de merge");
  assert.equal(stageLabel("review"), "Revue Guildery");
  assert.equal(stageLabel("inconnue"), "inconnue");
});

test("un lien de démo seulement pour un chemin de la liste blanche", () => {
  assert.equal(mediaUrl("bridge/review/pr-7.png"), "/api/review/media?path=bridge%2Freview%2Fpr-7.png");
  for (const bad of ["../x.png", "bridge/review/../../x.png", "https://evil/x.png", "javascript:alert(1)", "bridge/review/x.html", "/etc/passwd", "bridge/review/.x.png"]) assert.equal(mediaUrl(bad), undefined, bad);
  assert.equal(demoName("bridge/review/promo/pr-7.mp4"), "pr-7.mp4");
});

test("liens GitHub : seulement https://github.com/", () => {
  assert.equal(issueUrl("https://github.com/o/r/pull/7", 12), "https://github.com/o/r/issues/12");
  assert.equal(pullUrl("https://github.com/o/r/pull/7", 3), "https://github.com/o/r/pull/3");
  assert.equal(issueUrl("https://evil.example/o/r/pull/7", 12), undefined);
  assert.equal(issueUrl(undefined, 12), undefined);
});

test("sections : l'ordre, la présence selon ce que la passerelle a, et la lecture seule selon unavailable", () => {
  const min1 = pullSections(base());
  assert.deepEqual(min1.sections, ["head", "tldr", "diff"]);
  assert.equal(min1.readOnly, false);
  const full = pullSections(base({
    ci: "ok", stackedOn: 3, tldr: "x", review: { verdict: "OK" }, verdict: { kind: "approve", at: min(1), handled: false },
    sessions: [{ id: "s", role: "build", status: "running" }], demos: [{ path: "bridge/review/pr-7.png", kind: "image" }], whyIssues: [{ n: 1, title: "t", reason: [] }],
    pull: { n: 7, title: "T", state: "open", stage: "ready", issues: [1] }, unavailable: ["budget", "commands"],
  }));
  assert.deepEqual(full.sections, ["head", "ci", "stack", "issues", "why", "tldr", "review", "verdict", "sessions", "demos", "diff"]);
  assert.equal(full.readOnly, true);
  // une démo dont le chemin ne passe pas la liste blanche n'ouvre pas la section
  assert.equal(pullSections(base({ demos: [{ path: "../../etc/passwd.png", kind: "image" }] })).sections.includes("demos"), false);
});
