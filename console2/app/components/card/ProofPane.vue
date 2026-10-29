<script setup lang="ts">
import type { CardDetail } from "~/data/types";

const props = defineProps<{ detail: CardDetail }>();
const ev = computed(() => props.detail.evidence);
const results = computed(() => ev.value.captures.filter((c) => c.kind === "result"));
const empty = computed(() => !ev.value.tests.length && !results.value.length);

const meta = {
  pass: { l: "vert", i: "i-lucide-circle-check", c: "ok" }, fail: { l: "rouge", i: "i-lucide-circle-x", c: "bad" },
  pending: { l: "en attente", i: "i-lucide-clock", c: "warn" }, skipped: { l: "ignoré", i: "i-lucide-circle-slash", c: "mute" },
} as const;
const summary = computed(() => {
  const n = (s: string) => ev.value.tests.filter((t) => t.status === s).length;
  const parts: string[] = [];
  const pass = n("pass"), fail = n("fail"), pend = n("pending"), skip = n("skipped");
  if (pass) parts.push(`${pass} ${pass > 1 ? "verts" : "vert"}`);
  if (fail) parts.push(`${fail} ${fail > 1 ? "rouges" : "rouge"}`);
  if (pend) parts.push(`${pend} en attente`);
  if (skip) parts.push(`${skip} ${skip > 1 ? "ignorés" : "ignoré"}`);
  return parts.join(" · ");
});
const suites = computed(() => {
  const m = new Map<string, typeof ev.value.tests>();
  for (const t of ev.value.tests) (m.get(t.suite) ?? m.set(t.suite, []).get(t.suite)!).push(t);
  return [...m.entries()];
});
const dur = (ms?: number) => (ms == null ? "" : ms < 1000 ? `${ms} ms` : `${(ms / 1000).toFixed(1).replace(".", ",")} s`);

</script>

<template>
  <div class="pane">
    <div v-if="!empty" class="proof">
      <p class="lead">Qualité de l'implémentation : ce que la construction a produit, vérifié par les tests et par des sorties réelles.</p>
      <section v-if="ev.tests.length" aria-labelledby="pf-t">
        <div class="sh"><h3 id="pf-t">Tests</h3><span class="sum" :data-bad="summary.includes('rouge')">{{ summary }}</span></div>
        <div v-for="[suite, list] in suites" :key="suite" class="suite">
          <div class="sn mono">{{ suite }}</div>
          <ul>
            <li v-for="t in list" :key="t.id" :data-s="t.status">
              <div class="tr">
                <UIcon :name="meta[t.status].i" class="ic" :data-c="meta[t.status].c" />
                <span class="ti">{{ t.title }}</span>
                <span class="st" :data-c="meta[t.status].c">{{ meta[t.status].l }}</span>
                <span class="du num mono">{{ dur(t.durationMs) }}</span>
              </div>
              <pre v-if="t.status === 'fail' && t.detail" class="fail mono">{{ t.detail }}</pre>
              <p v-else-if="t.detail" class="note">{{ t.detail }}</p>
            </li>
          </ul>
        </div>
      </section>

      <section v-if="results.length" aria-labelledby="pf-c">
        <div class="sh"><h3 id="pf-c">Captures du résultat</h3></div>
        <div class="caps"><CardCapture v-for="c in results" :key="c.id" :capture="c" /></div>
      </section>
    </div>

    <div v-else class="empty">
      <UIcon name="i-lucide-flask-conical" class="big" />
      <p class="t">Pas encore de preuve de qualité.</p>
      <p class="s">Les résultats de tests et les captures du résultat arrivent pendant la construction, puis sont revus à l'étape Review. Les preuves du problème, elles, sont dans le cadrage.</p>
    </div>

  </div>
</template>

<style scoped>
.proof { display: flex; flex-direction: column; gap: 36px; }
.sh { display: flex; align-items: baseline; gap: 14px; margin-bottom: 8px; }
h3 { margin: 0; font: 600 15px/1.2 var(--sk-font-ui); }
html[data-skin="partition"] h3 { font: italic 500 19px/1.1 var(--sk-font-display); }
.sum { font-size: 12.5px; color: var(--sk-ink3); }
.sum[data-bad="true"] { color: var(--sk-bad); }
.suite + .suite { margin-top: 14px; }
.sn { font-size: 12px; color: var(--sk-ink3); padding: 4px 0; }
ul { margin: 0; padding: 0; list-style: none; }
.suite li { border-top: 1px solid var(--sk-line); padding: 7px 0; }
.suite li:last-child { border-bottom: 1px solid var(--sk-line); }
.tr { display: grid; grid-template-columns: 16px minmax(0, 1fr) auto 64px; gap: 10px; align-items: baseline; font-size: 13.5px; }
.ic { width: 15px; height: 15px; align-self: center; }
.ic[data-c="ok"] { color: var(--sk-ok); } .ic[data-c="bad"] { color: var(--sk-bad); } .ic[data-c="warn"] { color: var(--sk-warn); } .ic[data-c="mute"] { color: var(--sk-ink3); }
.st { font-size: 12px; color: var(--sk-ink2); }
.st[data-c="bad"] { color: var(--sk-bad); font-weight: 600; } .st[data-c="warn"] { color: var(--sk-warn); }
.du { text-align: right; font-size: 12px; color: var(--sk-ink3); }
.fail { margin: 8px 0 2px 26px; padding: 10px 12px; font-size: 12px; line-height: 1.5; white-space: pre-wrap; overflow-wrap: anywhere; background: color-mix(in oklab, var(--sk-bad) 10%, var(--sk-sunk)); border-radius: var(--sk-radius); color: var(--sk-ink); }
.note { margin: 4px 0 0 26px; font-size: 12.5px; color: var(--sk-ink3); }
.caps { display: grid; grid-template-columns: repeat(auto-fill, minmax(340px, 1fr)); gap: 22px; }
.lead { margin: 0; font-size: 13.5px; color: var(--sk-ink2); max-width: 65ch; }
@media (max-width: 640px) { .tr { grid-template-columns: 16px minmax(0, 1fr) auto; } .du { display: none; } }
.empty { display: flex; flex-direction: column; gap: 8px; padding: 36px 4px; max-width: 56ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); margin-bottom: 4px; }
.empty .t { margin: 0; font-size: 15px; font-weight: 500; } .empty .s { margin: 0; color: var(--sk-ink3); font-size: 13.5px; line-height: 1.55; }
</style>
