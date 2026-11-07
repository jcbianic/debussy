<script setup lang="ts">
import type { CardDetail, Metric } from "~/data/types";

const props = defineProps<{ detail: CardDetail }>();
const metrics = computed(() => props.detail.metrics);
const NONE = { l: "sans repère", i: "i-lucide-minus", r: 0 } as const;
const meta = {
  ok: { l: "dans la norme", i: "i-lucide-circle-check", r: 0 },
  warn: { l: "à surveiller", i: "i-lucide-triangle-alert", r: 1 },
  bad: { l: "hors norme", i: "i-lucide-circle-x", r: 2 },
} as const;
// Tri par gravité décroissante, puis ordre d'origine.
const rows = computed(() => (metrics.value ?? []).map((m, i) => ({ m, i })).sort((a, b) => meta[b.m.state].r - meta[a.m.state].r || a.i - b.i).map((x) => x.m));
const nf = new Intl.NumberFormat("fr-FR", { maximumFractionDigits: 2 });
const val = (n: number) => nf.format(n);
const hasRef = computed(() => (metrics.value ?? []).some((m) => m.reference !== undefined));
const allRef = computed(() => (metrics.value ?? []).every((m) => m.reference !== undefined));
const label = (m: Metric) => (m.reference === undefined ? NONE : meta[m.state]);
const gap = (m: Metric) => {
  if (!m.reference) return "—";
  const p = Math.round(((m.value - m.reference) / m.reference) * 100);
  return `${p > 0 ? "+" : p < 0 ? "−" : ""}${Math.abs(p)} %`;
};
const gauge = (m: Metric) => (m.reference ? Math.min(2, m.value / m.reference) / 2 * 100 : 0);
const summary = computed(() => {
  const l = metrics.value ?? [];
  const bad = l.filter((m) => m.state === "bad"), warn = l.filter((m) => m.state === "warn");
  const n = `${l.length} mesure${l.length > 1 ? "s" : ""}`;
  if (!l.some((m) => m.reference !== undefined)) return `${n}, sans repère pour l'instant : il faut au moins 5 cartes livrées mesurées.`;
  if (!bad.length && !warn.length) return `${n}, toutes dans la norme.`;
  const part = (a: Metric[], w: string, pw = w) => a.length ? `${a.length} ${a.length > 1 ? pw : w} : ${a.map((m) => m.label.toLowerCase()).join(", ")}` : "";
  return `${n}, ${[part(bad, "hors norme"), part(warn, "à surveiller")].filter(Boolean).join(" ; ")}`;
});
</script>

<template>
  <div class="pane">
    <div v-if="metrics?.length" class="metrics">
      <p class="sum">{{ summary }}</p>
      <table>
        <caption class="sr">Mesures de la carte, comparées aux 20 dernières cartes livrées</caption>
        <thead>
          <tr><th scope="col">Mesure</th><th scope="col" class="r">Valeur</th><th scope="col" class="r">Repère</th><th scope="col" class="r">Écart</th><th scope="col" class="g"><span class="sr">Comparaison</span></th><th scope="col">État</th></tr>
        </thead>
        <tbody>
          <tr v-for="m in rows" :key="m.id" :data-s="m.state">
            <th scope="row"><span class="lb">{{ m.label }}</span><span v-if="m.note" class="note">{{ m.note }}</span></th>
            <td class="r num"><b>{{ val(m.value) }}</b><span v-if="m.unit" class="u">{{ m.unit }}</span></td>
            <td class="r num ref"><template v-if="m.reference !== undefined">{{ val(m.reference) }}<span v-if="m.unit" class="u">{{ m.unit }}</span></template><template v-else>—</template></td>
            <td class="r num" :data-s="m.state">{{ gap(m) }}</td>
            <td class="g" aria-hidden="true"><span class="gauge"><i :style="{ width: gauge(m) + '%' }" :data-s="m.state" /><u /></span></td>
            <td><span class="st" :data-s="m.reference === undefined ? 'none' : m.state"><UIcon :name="label(m).i" class="ic" />{{ label(m).l }}</span></td>
          </tr>
        </tbody>
      </table>
      <p v-if="hasRef" class="foot">Repère : médiane des 20 dernières cartes livrées<template v-if="!allRef"> (« — » : pas assez de cartes mesurées pour cette mesure)</template>. Mesures calculées par le cœur, sans avis d'agent. Le trait de la jauge marque le repère ; la barre s'arrête à deux fois sa valeur.</p>
      <p v-else class="foot">Pas encore de repère : il apparaît quand au moins 5 cartes livrées ont été mesurées. Mesures calculées par le cœur, sans avis d'agent.</p>
    </div>
    <div v-else class="empty">
      <UIcon name="i-lucide-ruler" class="big" />
      <p class="t">Les métriques se calculent à partir du diff : elles arrivent avec la construction.</p>
    </div>
  </div>
</template>

<style scoped>
.metrics { display: flex; flex-direction: column; gap: 16px; }
.sum { margin: 0; font-size: 14px; color: var(--sk-ink2); max-width: 70ch; }
.sr { position: absolute; width: 1px; height: 1px; overflow: hidden; clip-path: inset(50%); }
table { width: 100%; border-collapse: collapse; font-size: 13.5px; }
thead th { text-align: left; font-weight: 500; font-size: 12px; color: var(--sk-ink3); padding: 6px 12px 6px 0; border-bottom: 1px solid var(--sk-line2); white-space: nowrap; }
tbody th, tbody td { padding: 10px 12px 10px 0; border-bottom: 1px solid var(--sk-line); vertical-align: top; text-align: left; font-weight: 400; }
.r { text-align: right !important; } thead .r { padding-right: 14px; } td.r { padding-right: 14px; }
.lb { display: block; color: var(--sk-ink); }
.note { display: block; margin-top: 2px; font-size: 12.5px; color: var(--sk-ink3); max-width: 46ch; }
.u { color: var(--sk-ink3); font-size: 12px; margin-left: 4px; } b { font-weight: 600; }
.ref { color: var(--sk-ink3); }
td[data-s="warn"] { color: var(--sk-warn); } td[data-s="bad"] { color: var(--sk-bad); }
.g { width: 110px; }
.gauge { position: relative; display: block; height: 4px; margin-top: 8px; background: var(--sk-sunk); border-radius: 2px; }
.gauge i { display: block; height: 100%; border-radius: 2px; background: var(--sk-ink3); }
.gauge i[data-s="warn"] { background: var(--sk-warn); } .gauge i[data-s="bad"] { background: var(--sk-bad); }
.gauge u { position: absolute; left: 50%; top: -3px; bottom: -3px; width: 1px; background: var(--sk-ink2); }
.st { display: inline-flex; align-items: center; gap: 6px; white-space: nowrap; font-size: 13px; color: var(--sk-ink2); }
.ic { width: 15px; height: 15px; }
.st[data-s="none"] { color: var(--sk-ink3); }
.st[data-s="ok"] .ic { color: var(--sk-ok); } .st[data-s="warn"] { color: var(--sk-warn); } .st[data-s="bad"] { color: var(--sk-bad); font-weight: 600; }
.foot { margin: 0; font-size: 12.5px; color: var(--sk-ink3); max-width: 70ch; }
.empty { display: flex; flex-direction: column; gap: 6px; padding: 36px 4px; max-width: 56ch; }
.big { width: 28px; height: 28px; color: var(--sk-ink3); } .empty .t { margin: 0; font-size: 15px; font-weight: 500; }
@media (max-width: 760px) { .g { display: none; } thead th:nth-child(3), tbody td:nth-child(3) { display: none; } }
</style>
