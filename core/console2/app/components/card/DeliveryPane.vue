<script setup lang="ts">
// La livraison d'une carte, telle que le cœur la journalise : itérations de build (tests), review, atterrissage, arrêt,
// et le délai de livraison contre la cible. Rien ici n'est simulé.
import type { BuildIterationView, LandingAttemptView } from "@contract";
import type { Card, CardDetail } from "~/data/types";
import { failedTests } from "~/utils/cardView";

const props = defineProps<{ card: Card; detail: CardDetail }>();
const delivery = computed(() => props.detail.core?.delivery);
const gw = useCapabilities();
const snapshot = gw.snapshot;
// « Relancer » n'existe que si le cœur offre la commande `retry` : le texte dit la vérité des deux cas.
const canRetry = computed(() => gw.can("retry"));
const clock = useState("card-clock", () => Date.now());

const targetMin = computed(() => (snapshot.value?.stats ? snapshot.value.stats.targetDeliveryMs / 60_000 : undefined));
const goMs = computed(() => (delivery.value?.goAt ? Date.parse(delivery.value.goAt) : undefined));
const doneMin = computed(() => props.detail.core?.deliveryMin);
// Livrée : le délai fini. Sinon, le temps écoulé depuis le go (cadré à zéro).
const elapsedMin = computed(() => doneMin.value ?? (goMs.value === undefined ? undefined : Math.max(0, (clock.value - goMs.value) / 60_000)));
const late = computed(() => elapsedMin.value !== undefined && targetMin.value !== undefined && elapsedMin.value > targetMin.value);
const scale = computed(() => Math.max(elapsedMin.value ?? 0, targetMin.value ?? 0, 1));
const fill = computed(() => Math.min(100, ((elapsedMin.value ?? 0) / scale.value) * 100));
const mark = computed(() => Math.min(100, ((targetMin.value ?? 0) / scale.value) * 100));
const minutes = (m: number) => fmtDuration(m);

const CAUSE: Record<string, string> = {
  "tests-failed": "tests rouges à l'itération précédente", "review-rejected": "review rejetée", "landing-refused": "atterrissage refusé",
  "no-commit": "aucun commit produit", dirty: "copie de travail non propre", "rebase-conflict": "conflit au rebase", "test-count-dropped": "nombre de tests en baisse",
};
const time = (iso: string) => new Date(iso).toLocaleTimeString("fr-FR", { hour: "2-digit", minute: "2-digit" });

type Row = { at: string; key: string } & ({ kind: "iteration"; it: BuildIterationView } | { kind: "landing"; l: LandingAttemptView } | { kind: "stop"; reason: string });
const rows = computed<Row[]>(() => {
  const d = delivery.value;
  if (!d) return [];
  const list: Row[] = [
    ...d.iterations.map((it): Row => ({ at: it.startedAt, key: `it-${it.iteration}`, kind: "iteration", it })),
    ...d.landings.map((l, i): Row => ({ at: l.at, key: `l-${i}`, kind: "landing", l })),
    ...(d.stopped ? [{ at: d.stopped.at, key: "stop", kind: "stop", reason: d.stopped.reason } as Row] : []),
  ];
  return list.sort((a, b) => Date.parse(a.at) - Date.parse(b.at));
});
const stopped = computed(() => delivery.value?.stopped);
const dstatus = computed(() => cardDeliveryStatus(props.card, delivery.value, clock.value));
// Une carte à plusieurs centaines d'itérations : les plus récentes d'abord, le reste à la demande.
const SHOWN = 12;
const all = ref(false);
const visibleRows = computed(() => (all.value || rows.value.length <= SHOWN + 4 ? rows.value : rows.value.slice(-SHOWN)));
const hidden = computed(() => rows.value.length - visibleRows.value.length);

const testsLine = (it: BuildIterationView) => {
  const t = it.tests;
  if (!t && it.testState === "timed-out") return { tone: "bad", text: "Tests : test dépassé" };
  if (!t && it.testState === "queued") return { tone: "run", text: "Tests : en attente de la file de tests" };
  if (!t) return { tone: "run", text: stopped.value ? "Tests non lancés" : "Tests à venir" };
  if (t.passed) return { tone: "ok", text: t.count == null ? "Tests verts" : `Tests verts : ${t.count}` };
  const names = failedTests(t.signature);
  return { tone: "bad", text: names.length ? `Tests rouges : ${names.length} ${names.length > 1 ? "échecs" : "échec"}` : "Tests rouges", names, raw: names.length ? undefined : t.signature };
};
const reviewLine = (it: BuildIterationView) => {
  const r = it.review;
  if (!r) return null;
  if (r.status === "running") return { tone: "run", text: "Review en cours", reasons: undefined };
  if (r.status === "approved") return { tone: "ok", text: "Review approuvée", reasons: undefined };
  return { tone: "bad", text: "Review rejetée", reasons: r.reasons };
};
const landingText = (l: LandingAttemptView) =>
  l.outcome === "succeeded" ? { tone: "ok", title: "Atterrissage réussi", detail: [l.tests == null ? "" : `${l.tests} tests`, l.from && l.to ? `${l.from.slice(0, 7)} → ${l.to.slice(0, 7)}` : ""].filter(Boolean).join(" · ") }
  : l.outcome === "refused" ? { tone: "bad", title: "Atterrissage refusé", detail: [l.reason ?? "", l.before == null ? "" : `tests avant : ${l.before}, après : ${l.after}`].filter(Boolean).join(" · ") }
  : { tone: "bad", title: "Atterrissage annulé", detail: ["tests rouges après coup, commit de revert posé", l.revert ? `revert ${l.revert.slice(0, 7)}` : ""].filter(Boolean).join(" · ") };
</script>

<template>
  <section class="dl" aria-label="Livraison">
    <template v-if="delivery">
      <div v-if="dstatus.kind === 'stopped' || dstatus.kind === 'resumed'" class="stopbox" :data-kind="dstatus.kind" :role="dstatus.kind === 'stopped' ? 'alert' : 'status'">
        <UIcon :name="dstatus.kind === 'stopped' ? 'i-lucide-triangle-alert' : 'i-lucide-rotate-cw'" class="size-5 sic" aria-hidden="true" />
        <div v-if="dstatus.kind === 'stopped'">
          <p class="s1">Livraison arrêtée<template v-if="dstatus.sinceMin !== undefined"> depuis {{ minutes(dstatus.sinceMin) }}</template> : {{ dstatus.cause }}.</p>
          <p v-if="canRetry" class="s2">Le cœur ne la relance pas seul : « Relancer » (dans la barre du bas, ou sur la tuile du board) redonne un go à la livraison, et le plafond d'itérations repart de zéro.</p>
          <p v-else class="s2">Le cœur ne la relance pas seul, et ce cœur n'offre pas la commande « Relancer ».</p>
        </div>
        <div v-else>
          <p class="s1">Une livraison arrêtée a repris.</p>
          <p class="s2">Arrêt passé : {{ dstatus.cause }}. Des itérations ont suivi.</p>
        </div>
      </div>
      <div class="delay">
        <template v-if="elapsedMin !== undefined">
          <p class="line num"><b>{{ minutes(elapsedMin) }}</b>
            {{ doneMin !== undefined ? "du go à l'atterrissage" : "depuis le go, en cours" }}<template v-if="targetMin !== undefined"> · cible {{ minutes(targetMin) }}<span v-if="late" class="over"> (dépassée)</span></template></p>
          <span v-if="targetMin !== undefined" class="track" role="img" :aria-label="`Délai de livraison ${minutes(elapsedMin)} pour une cible de ${minutes(targetMin)}`"><span class="fill" :data-late="late || undefined" :style="{ width: fill + '%' }" /><span class="mark" :style="{ left: mark + '%' }" /></span>
        </template>
        <p v-else class="line">Pas de go enregistré : le délai de livraison court à partir du go.</p>
      </div>

      <p v-if="hidden > 0" class="older"><button type="button" class="linkbtn" @click="all = true">Afficher les {{ hidden }} plus anciennes</button> (itérations et tentatives)</p>
      <ol v-if="rows.length" class="tl">
        <li v-for="r in visibleRows" :key="r.key" :data-kind="r.kind">
          <template v-if="r.kind === 'iteration'">
            <h3><span class="n num">Itération {{ r.it.iteration }}</span><span v-if="r.it.branch" class="mono br">{{ r.it.branch }}</span><time :datetime="r.at" class="num when">{{ time(r.at) }}</time></h3>
            <p v-if="r.it.cause" class="cause">Reprise : {{ CAUSE[r.it.cause] ?? r.it.cause }}</p>
            <p class="st" :data-tone="testsLine(r.it).tone"><UIcon :name="{ ok: 'i-lucide-circle-check', bad: 'i-lucide-circle-x', run: 'i-lucide-loader-circle' }[testsLine(r.it).tone]" class="size-4 ic" />{{ testsLine(r.it).text }}</p>
            <ul v-if="testsLine(r.it).names?.length" class="names mono"><li v-for="n in testsLine(r.it).names" :key="n">{{ n }}</li></ul>
            <p v-else-if="testsLine(r.it).raw" class="raw mono">{{ testsLine(r.it).raw }}</p>
            <template v-if="reviewLine(r.it)">
              <p class="st" :data-tone="reviewLine(r.it)!.tone"><UIcon :name="{ ok: 'i-lucide-circle-check', bad: 'i-lucide-circle-x', run: 'i-lucide-loader-circle' }[reviewLine(r.it)!.tone]" class="size-4 ic" />{{ reviewLine(r.it)!.text }}<time v-if="r.it.review?.at" :datetime="r.it.review.at" class="num when">{{ time(r.it.review.at) }}</time></p>
              <p v-if="reviewLine(r.it)!.reasons" class="reasons">{{ reviewLine(r.it)!.reasons }}</p>
            </template>
          </template>
          <template v-else-if="r.kind === 'landing'">
            <h3><span class="n">{{ landingText(r.l).title }}</span><span v-if="r.l.branch" class="mono br">{{ r.l.branch }}</span><time :datetime="r.at" class="num when">{{ time(r.at) }}</time></h3>
            <p class="st" :data-tone="landingText(r.l).tone"><UIcon :name="landingText(r.l).tone === 'ok' ? 'i-lucide-rocket' : 'i-lucide-undo-2'" class="size-4 ic" />{{ landingText(r.l).detail || "Aucun détail journalisé" }}</p>
          </template>
          <template v-else>
            <h3><span class="n">Livraison arrêtée</span><time :datetime="r.at" class="num when">{{ time(r.at) }}</time></h3>
            <p class="st" data-tone="bad"><UIcon name="i-lucide-octagon-x" class="size-4 ic" />{{ stopCause(r.reason) }}</p>
          </template>
        </li>
      </ol>
      <p v-else class="empty-line">Le go est donné, la première itération de build n'a pas encore démarré.</p>
      <p v-if="all && rows.length > SHOWN + 4" class="older"><button type="button" class="linkbtn" @click="all = false">Ne garder que les plus récentes</button></p>
      <p class="note">Le commit atteint par chaque itération n'est pas encore journalisé.</p>
    </template>
    <div v-else class="empty">
      <UIcon name="i-lucide-rocket" class="size-6" />
      <p><b>Pas encore de livraison</b></p>
      <p>Elle commence au go : itérations de build et leurs tests, review, puis atterrissage.</p>
    </div>
  </section>
</template>

<style scoped>
.dl { display: flex; flex-direction: column; gap: 22px; max-width: 820px; }
.stopbox { display: flex; gap: 12px; align-items: flex-start; padding: 12px 14px; border: 2px dashed var(--sk-bad); border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-bad) 8%, var(--sk-raised)); }
.stopbox[data-kind="resumed"] { border: 1px solid var(--sk-line2); background: var(--sk-sunk); }
.stopbox p { margin: 0; } .stopbox .sic { flex: none; margin-top: 1px; color: var(--sk-bad); } .stopbox[data-kind="resumed"] .sic { color: var(--sk-ink2); }
.s1 { font-size: 14.5px; font-weight: 700; color: var(--sk-ink); } .s2 { margin-top: 2px; font-size: 13px; color: var(--sk-ink2); }
.older { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.linkbtn { border: 0; background: none; padding: 0; font: inherit; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; cursor: pointer; }
.delay { display: flex; flex-direction: column; gap: 8px; max-width: 460px; }
.line { margin: 0; font-size: 14px; color: var(--sk-ink2); } .line b { color: var(--sk-ink); font-size: 18px; font-weight: 600; margin-right: 4px; }
.over { color: var(--sk-warn); font-weight: 600; }
.track { position: relative; height: 6px; border-radius: 3px; background: var(--sk-sunk); border: 1px solid var(--sk-line2); }
.fill { position: absolute; inset: 0 auto 0 0; background: var(--sk-ok); border-radius: 3px; } .fill[data-late] { background: var(--sk-warn); }
.mark { position: absolute; top: -4px; bottom: -4px; width: 2px; background: var(--sk-ink); }
.tl { margin: 0; padding: 0; list-style: none; border-top: 1px solid var(--sk-line); }
.tl > li { padding: 14px 0 14px; border-bottom: 1px solid var(--sk-line); display: flex; flex-direction: column; gap: 6px; }
h3 { margin: 0; display: flex; align-items: baseline; flex-wrap: wrap; gap: 4px 12px; font-size: 14px; font-weight: 600; color: var(--sk-ink); }
.br { font-size: 12px; font-weight: 400; color: var(--sk-ink3); }
.when { margin-left: auto; font-size: 12px; font-weight: 400; color: var(--sk-ink3); }
.st .when { margin-left: 10px; }
.cause { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.st { margin: 0; display: flex; align-items: center; gap: 8px; font-size: 14px; color: var(--sk-ink); }
.ic { flex: none; color: var(--sk-ink3); }
.st[data-tone="ok"] .ic { color: var(--sk-ok); } .st[data-tone="bad"] .ic { color: var(--sk-bad); } .st[data-tone="run"] .ic { color: var(--sk-accent); }
.names { margin: 0 0 0 26px; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 2px; font-size: 12.5px; color: var(--sk-ink2); }
.raw { margin: 0 0 0 26px; font-size: 12px; color: var(--sk-ink3); overflow-wrap: anywhere; }
.reasons { margin: 0 0 0 26px; font-size: 13.5px; line-height: 1.5; color: var(--sk-ink2); max-width: 62ch; text-wrap: pretty; }
.note, .empty-line { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.empty { display: flex; flex-direction: column; gap: 6px; padding: 24px 0; color: var(--sk-ink3); max-width: 60ch; } .empty p { margin: 0; font-size: 13.5px; } .empty b { color: var(--sk-ink2); }
</style>
