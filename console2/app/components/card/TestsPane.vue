<script setup lang="ts">
import type { CardDetail, TestRun, TestFailure } from "~/data/types";

const props = defineProps<{ detail: CardDetail }>();
const cd = useCardDetail(props.detail.task) as ReturnType<typeof useCardDetail> & { rerun?: (id: string) => void };
const runs = computed(() => props.detail.runs ?? []);
const results = computed(() => (props.detail.evidence?.captures ?? []).filter((c) => c.kind === "result"));
const running = computed(() => runs.value.filter((r) => r.state === "running"));
const rerun = (id: string) => cd.rerun?.(id);
// Détail réel du cœur : un résumé par itération de build (pas de commit, de fichier ni de trace), sans relance possible.
const real = computed(() => !!props.detail.core);
const gateway = useCapabilities();   // dans setup() : un `useCapabilities()` dans un computed s'exécute hors composant (avertissement inject())
const summaryOnly = computed(() => !gateway.has("card-runs"));

const plural = (n: number, s: string, p = s + "s") => `${n} ${n > 1 ? p : s}`;
const reds = (n: number) => (n === 0 ? "0 rouge" : plural(n, "rouge"));
const summary = computed(() => {
  if (!runs.value.length) return "Aucun test n'a encore tourné pour cette tâche. Ils démarrent à la construction.";
  const parts: string[] = [];
  if (running.value.length) parts.push(`${plural(running.value.length, "run en cours", "runs en cours")}`);
  const last = runs.value.find((r) => r.state !== "running");
  if (last) parts.push(last.state === "pass" ? `${running.value.length ? "dernier" : "Dernier"} run : tout vert (${last.total} tests)` : `${running.value.length ? "dernier" : "Dernier"} run : ${plural(last.failed, "rouge")}${last.total ? ` sur ${last.total}` : ""}`);
  return parts.join(" · ");
});

const meta = {
  running: { l: "en cours", i: "i-lucide-loader-circle", c: "info" },
  pass: { l: "réussi", i: "i-lucide-circle-check", c: "ok" },
  fail: { l: "échoué", i: "i-lucide-circle-x", c: "bad" },
} as const;
const trig = { push: "push", manuel: "lancé à la main", review: "review" } as const;
const pct = (n: number, t: number) => (t ? Math.min(100, Math.round((n / t) * 100)) : 0);
const dur = (s?: number) => (s == null ? "" : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${String(Math.round(s % 60)).padStart(2, "0")} s`);

// Ouverture : le plus récent ouvert par défaut, le reste à la demande.
const open = ref<Record<string, boolean>>({});
const isOpen = (r: TestRun) => open.value[r.id] ?? r.id === runs.value[0]?.id;
const toggle = (r: TestRun) => { open.value = { ...open.value, [r.id]: !isOpen(r) }; };
const traceOpen = ref<Record<string, boolean>>({});
const toggleTrace = (id: string) => { traceOpen.value = { ...traceOpen.value, [id]: !traceOpen.value[id] }; };

// Delta avec le run terminé précédent.
const delta = (r: TestRun) => {
  const i = runs.value.findIndex((x) => x.id === r.id);
  const prev = runs.value.slice(i + 1).find((x) => x.state !== "running");
  if (!prev || r.state === "running" || prev.failed === r.failed) return "";
  return `${reds(prev.failed)} → ${r.failed}`;
};
const deltaTone = (r: TestRun) => {
  const i = runs.value.findIndex((x) => x.id === r.id);
  const prev = runs.value.slice(i + 1).find((x) => x.state !== "running");
  return prev && r.failed < prev.failed ? "ok" : "bad";
};

// Attendu / obtenu : on surligne les lignes qui diffèrent.
const sideBySide = (f: TestFailure) => {
  const e = (f.expected ?? "").split("\n"), a = (f.actual ?? "").split("\n");
  const n = Math.max(e.length, a.length);
  return Array.from({ length: n }, (_, i) => ({ e: e[i] ?? "", a: a[i] ?? "", diff: (e[i] ?? "") !== (a[i] ?? "") }));
};

const copied = ref("");
async function copy(text: string) {
  try { await navigator.clipboard.writeText(text); copied.value = text; setTimeout(() => { if (copied.value === text) copied.value = ""; }, 1500); } catch { /* presse-papiers indisponible */ }
}

// Annonce : changements d'état et fins de run seulement, pas chaque tick.
const live = ref("");
watch(() => runs.value.map((r) => `${r.id}:${r.state}`).join("|"), (now, old) => {
  const before = new Map((old ?? "").split("|").filter(Boolean).map((s) => s.split(":") as [string, string]));
  for (const r of runs.value) {
    const b = before.get(r.id);
    if (b === r.state) continue;
    live.value = r.state === "running" ? `Run ${r.label} démarré.` : r.state === "pass" ? `Run ${r.label} terminé : tout vert.` : `Run ${r.label} terminé : ${plural(r.failed, "échec")}.`;
  }
});
const tail = (r: TestRun) => (r.log ?? []).slice(-6);
const sortedSuites = (r: TestRun) => r.suites;
</script>

<template>
  <div class="pane">
    <div class="tests">
      <header class="top">
        <p class="sum" :data-bad="runs[0]?.state === 'fail'">{{ summary }}</p>
        <UButton v-if="runs.length && !real" size="sm" color="neutral" variant="outline" icon="i-lucide-rotate-cw" label="Tout relancer" :disabled="!runs.some((r) => r.state !== 'running')" @click="runs.filter((r) => r.state !== 'running').slice(0, 1).forEach((r) => rerun(r.id))" />
      </header>
      <p v-if="summaryOnly && runs.length" class="sum note">Résumé : le détail des échecs (fichier, message, trace) n'est pas encore produit.</p>
      <p class="sr" aria-live="polite" role="status">{{ live }}</p>

      <ol v-if="runs.length" class="runs">
        <li v-for="r in runs" :key="r.id" :data-state="r.state">
          <h3 class="rh">
            <button type="button" class="rbtn" :aria-expanded="isOpen(r)" :aria-controls="`run-${r.id}`" @click="toggle(r)">
              <UIcon :name="meta[r.state].i" class="si" :data-c="meta[r.state].c" :class="{ spin: r.state === 'running' }" />
              <span class="lab">{{ r.label }}</span>
              <span class="stt" :data-c="meta[r.state].c">{{ meta[r.state].l }}</span>
              <span v-if="r.commit" class="mono cm">{{ r.commit.slice(0, 7) }}</span>
              <span class="meta">{{ trig[r.trigger] }} · {{ ago(r.startedMin) }}<template v-if="r.durationSec != null"> · <span class="num">{{ dur(r.durationSec) }}</span></template></span>
              <span v-if="delta(r)" class="delta num" :data-c="deltaTone(r)">{{ delta(r) }}</span>
              <UIcon name="i-lucide-chevron-down" class="chev" :class="{ up: isOpen(r) }" />
            </button>
            <UButton v-if="!real && r.state !== 'running'" size="xs" color="neutral" variant="ghost" icon="i-lucide-rotate-cw" label="Relancer" :aria-label="`Relancer le run ${r.label}`" @click="rerun(r.id)" />
          </h3>

          <div v-show="isOpen(r)" :id="`run-${r.id}`" class="body">
            <template v-if="r.state === 'running'">
              <div class="prog">
                <div class="bar" role="progressbar" :aria-valuenow="r.done" :aria-valuemin="0" :aria-valuemax="r.total" :aria-label="`Progression du run ${r.label}`"><i :style="{ width: pct(r.done, r.total) + '%' }" /></div>
                <span class="num cnt">{{ r.done }} / {{ r.total }}</span><span class="num pc">{{ pct(r.done, r.total) }} %</span>
                <span class="fl num" :data-bad="r.failed > 0">{{ r.failed ? plural(r.failed, "échec vu", "échecs vus") : "aucun échec pour l'instant" }}</span>
              </div>
              <ul class="suites">
                <li v-for="s in sortedSuites(r)" :key="s.name">
                  <span class="sn mono">{{ s.name }}</span>
                  <span class="mini"><i :style="{ width: pct(s.done, s.total) + '%' }" :data-bad="s.failed > 0" /></span>
                  <span class="num sc">{{ s.done }}/{{ s.total }}</span>
                  <span class="num sf" :data-bad="s.failed > 0">{{ s.failed ? plural(s.failed, "échec") : "" }}</span>
                </li>
              </ul>
              <pre v-if="tail(r).length" class="log mono" aria-hidden="true">{{ tail(r).join("\n") }}</pre>
            </template>
            <p v-else-if="real && !r.total" class="done"><span class="num" :class="{ bad: r.failed }">{{ r.failed }}</span> {{ r.failed > 1 ? "rouges" : "rouge" }} · nombre total de tests non journalisé</p>
            <p v-else class="done">
              <span class="num">{{ r.passed }}</span> {{ r.passed > 1 ? "verts" : "vert" }}<template v-if="r.failed"> · <span class="num bad">{{ r.failed }}</span> {{ r.failed > 1 ? "rouges" : "rouge" }}</template><template v-if="r.skipped"> · <span class="num">{{ r.skipped }}</span> {{ r.skipped > 1 ? "ignorés" : "ignoré" }}</template> sur <span class="num">{{ r.total }}</span>
            </p>

            <ul v-if="r.failures.length" class="fails">
              <li v-for="f in r.failures" :key="f.id">
                <div class="ft">
                  <UIcon name="i-lucide-circle-x" class="fi" />
                  <div class="fm">
                    <p class="fn">{{ f.test }}</p>
                    <p v-if="f.file || f.suite" class="fs"><span>{{ f.suite }}</span> <button v-if="f.file" type="button" class="loc mono" :aria-label="`Copier ${f.file}:${f.line}`" @click="copy(`${f.file}:${f.line}`)">{{ f.file }}:{{ f.line }}<UIcon :name="copied === `${f.file}:${f.line}` ? 'i-lucide-check' : 'i-lucide-copy'" class="cp" /></button><span v-if="copied === `${f.file}:${f.line}`" class="ok-t" role="status">copié</span></p>
                    <p v-if="f.message" class="msg mono">{{ f.message }}</p>
                  </div>
                </div>
                <div v-if="f.expected != null || f.actual != null" class="cmp">
                  <div class="col"><div class="ch">Attendu</div><div v-for="(l, i) in sideBySide(f)" :key="'e' + i" class="ln mono" :data-d="l.diff" data-k="e">{{ l.e || " " }}</div></div>
                  <div class="col"><div class="ch">Obtenu</div><div v-for="(l, i) in sideBySide(f)" :key="'a' + i" class="ln mono" :data-d="l.diff" data-k="a">{{ l.a || " " }}</div></div>
                </div>
                <button v-if="f.stack.length" type="button" class="tr" :aria-expanded="!!traceOpen[f.id]" @click="toggleTrace(f.id)">
                  <UIcon name="i-lucide-chevron-right" class="chev" :class="{ down: traceOpen[f.id] }" />{{ traceOpen[f.id] ? "Masquer la trace" : "Afficher la trace" }} · {{ plural(f.stack.length, "ligne") }}
                </button>
                <pre v-if="traceOpen[f.id]" class="stack mono">{{ f.stack.join("\n") }}</pre>
              </li>
            </ul>
          </div>
        </li>
      </ol>

      <section v-if="results.length" aria-labelledby="tp-c" class="caps-s">
        <h3 id="tp-c" class="sh">Sorties de terminal</h3>
        <div class="caps"><CardCapture v-for="c in results" :key="c.id" :capture="c" /></div>
      </section>

    </div>
  </div>
</template>

<style scoped>
.tests { display: flex; flex-direction: column; gap: 28px; }
.top { display: flex; align-items: center; justify-content: space-between; gap: 16px; }
.sum { margin: 0; font-size: 14px; color: var(--sk-ink2); max-width: 70ch; }
.sum.note { font-size: 12.5px; color: var(--sk-ink3); }
.sum[data-bad="true"] { color: var(--sk-ink); }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); margin: 0; }
.runs { margin: 0; padding: 0; list-style: none; border-top: 1px solid var(--sk-line); }
.runs > li { border-bottom: 1px solid var(--sk-line); }
.rh { margin: 0; display: flex; align-items: center; gap: 8px; font: inherit; }
.rbtn { flex: 1; min-width: 0; display: flex; align-items: center; gap: 10px; padding: 10px 4px; background: none; border: 0; color: var(--sk-ink); font-size: 13.5px; text-align: left; cursor: pointer; border-radius: var(--sk-radius); }
.rbtn:hover { background: var(--sk-sunk); }
.rbtn:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: -2px; }
.si { width: 16px; height: 16px; flex: none; }
.si[data-c="ok"] { color: var(--sk-ok); } .si[data-c="bad"] { color: var(--sk-bad); } .si[data-c="info"] { color: var(--sk-info); }
.spin { animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
@media (prefers-reduced-motion: reduce) { .spin { animation: none; } }
.lab { font-weight: 600; }
.stt { font-size: 12.5px; color: var(--sk-ink2); }
.stt[data-c="bad"] { color: var(--sk-bad); font-weight: 600; }
.cm { font-size: 12px; color: var(--sk-ink3); }
.meta { margin-left: auto; font-size: 12.5px; color: var(--sk-ink3); white-space: nowrap; }
.delta { font-size: 12px; white-space: nowrap; } .delta[data-c="ok"] { color: var(--sk-ok); } .delta[data-c="bad"] { color: var(--sk-bad); }
.chev { width: 14px; height: 14px; color: var(--sk-ink3); flex: none; transition: transform .16s cubic-bezier(.16, 1, .3, 1); }
.chev.up { transform: rotate(180deg); } .chev.down { transform: rotate(90deg); }
.body { padding: 4px 4px 18px 30px; display: flex; flex-direction: column; gap: 14px; }
.prog { display: flex; align-items: center; gap: 12px; flex-wrap: wrap; font-size: 12.5px; }
.bar { flex: 1 1 200px; height: 4px; border-radius: 2px; background: var(--sk-sunk); overflow: hidden; }
.bar i, .mini i { display: block; height: 100%; background: var(--sk-info); transition: width .5s cubic-bezier(.16, 1, .3, 1); }
.cnt { color: var(--sk-ink); } .pc { color: var(--sk-ink3); }
.fl { color: var(--sk-ink3); } .fl[data-bad="true"], .sf[data-bad="true"] { color: var(--sk-bad); }
.suites { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 5px; max-width: 640px; }
.suites li { display: grid; grid-template-columns: minmax(120px, 1fr) 120px 48px 70px; gap: 12px; align-items: center; font-size: 12.5px; }
.sn { color: var(--sk-ink2); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.mini { height: 3px; border-radius: 2px; background: var(--sk-sunk); overflow: hidden; }
.mini i[data-bad="true"] { background: var(--sk-bad); }
.sc { color: var(--sk-ink3); text-align: right; }
.log { margin: 0; padding: 10px 12px; font-size: 11.5px; line-height: 1.55; color: var(--sk-ink3); background: var(--sk-sunk); border-radius: var(--sk-radius); max-height: 7.2em; overflow: hidden; white-space: pre; }
.done { margin: 0; font-size: 13px; color: var(--sk-ink2); } .done .bad { color: var(--sk-bad); }
.fails { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 22px; }
.fails li { display: flex; flex-direction: column; gap: 10px; }
.ft { display: flex; gap: 10px; }
.fi { width: 16px; height: 16px; color: var(--sk-bad); margin-top: 2px; flex: none; }
.fm { min-width: 0; display: flex; flex-direction: column; gap: 3px; }
.fm p { margin: 0; }
.fn { font-size: 13.5px; font-weight: 600; }
.fs { font-size: 12.5px; color: var(--sk-ink3); display: flex; gap: 8px; align-items: center; flex-wrap: wrap; }
.loc { display: inline-flex; align-items: center; gap: 5px; padding: 1px 4px; background: none; border: 0; border-radius: 3px; font-size: 12px; color: var(--sk-ink2); cursor: pointer; }
.loc:hover { background: var(--sk-sunk); color: var(--sk-ink); } .loc:focus-visible { outline: 2px solid var(--sk-accent); }
.cp { width: 12px; height: 12px; } .ok-t { color: var(--sk-ok); font-size: 12px; }
.msg { font-size: 12.5px; color: var(--sk-ink); overflow-wrap: anywhere; }
.cmp { display: grid; grid-template-columns: 1fr 1fr; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); overflow: hidden; margin-left: 26px; }
.col { min-width: 0; } .col + .col { border-left: 1px solid var(--sk-line); }
.ch { padding: 4px 10px; font-size: 11.5px; color: var(--sk-ink3); background: var(--sk-surface); border-bottom: 1px solid var(--sk-line); }
.ln { padding: 1px 10px; font-size: 12px; line-height: 1.55; white-space: pre-wrap; overflow-wrap: anywhere; background: var(--sk-sunk); }
.ln[data-d="true"][data-k="e"] { background: color-mix(in oklab, var(--sk-ok) 14%, var(--sk-sunk)); }
.ln[data-d="true"][data-k="a"] { background: color-mix(in oklab, var(--sk-bad) 14%, var(--sk-sunk)); }
.tr { align-self: flex-start; margin-left: 26px; display: inline-flex; align-items: center; gap: 4px; padding: 2px 4px; background: none; border: 0; font-size: 12.5px; color: var(--sk-ink2); cursor: pointer; border-radius: 3px; }
.tr:hover { color: var(--sk-ink); background: var(--sk-sunk); } .tr:focus-visible { outline: 2px solid var(--sk-accent); }
.stack { margin: 0 0 0 26px; padding: 10px 12px; font-size: 11.5px; line-height: 1.55; color: var(--sk-ink2); background: var(--sk-sunk); border-radius: var(--sk-radius); overflow-x: auto; }
.sh { margin: 0 0 10px; font: 600 15px/1.2 var(--sk-font-ui); }
html[data-skin="partition"] .sh { font: italic 500 19px/1.1 var(--sk-font-display); }
.caps { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 22px; }
.caps-s { margin-top: 8px; }
.empty { display: flex; flex-direction: column; gap: 6px; padding: 36px 4px; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); }
.empty .t { margin: 0; font-size: 15px; font-weight: 500; } .empty .s { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
@media (max-width: 700px) { .meta { display: none; } .suites li { grid-template-columns: 1fr 70px 44px; } .sf { display: none; } .cmp { grid-template-columns: 1fr; } .col + .col { border-left: 0; border-top: 1px solid var(--sk-line); } }
</style>
