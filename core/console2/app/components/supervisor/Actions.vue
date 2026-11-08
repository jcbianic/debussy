<script setup lang="ts">
// L'onglet Actions d'un superviseur (SUP-16, P1) : ses gestes (verbe, carte, run, épisode, coût, résultat ; un refus dit pourquoi), ses
// notes, ses questions de côté, ses réveils (et leur raison) ; la dépense du jour contre le plafond de sa famille. Lu de
// GET /api/supervision/instances/{id} seulement tant que cet onglet est ouvert (useSupervisorDetail).
import type { SupervisionView } from "../../../contract-guildery/supervision";
import { actionRows, spendLine, type ActionKind } from "~/utils/supervisionBoard";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView; id: string }>();
const emit = defineEmits<{ count: [n: number] }>();
const { detail, error } = useSupervisorDetail(toRef(props, "id"));
watch(detail, (d) => { if (d) emit("count", d.actions.length); });
const kind = ref<ActionKind>("gestes");
const KINDS: { id: ActionKind; label: string; n: (d: NonNullable<typeof detail.value>) => number }[] = [
  { id: "gestes", label: "Gestes", n: (d) => d.actions.length }, { id: "notes", label: "Notes", n: (d) => d.notes.length },
  { id: "asides", label: "Questions de côté", n: (d) => d.asides.length }, { id: "wakes", label: "Réveils", n: (d) => d.wakes.length },
];
const table = computed(() => (detail.value ? actionRows(detail.value, kind.value, hhmmLocal) : null));
const board = computed(() => props.view.instances.find((i) => i.id === props.id)?.board ?? "self");
const cost = computed(() => { const c = props.view.costs.find((x) => x.family === (props.id === "boardmaster" ? "boardmaster" : `tm-${board.value}`)); return c ? costLine(c) : null; });
</script>

<template>
  <div class="actab">
    <div class="top">
      <div class="seg" role="group" aria-label="Ce qu'il a fait">
        <button v-for="k in KINDS" :key="k.id" type="button" :aria-pressed="kind === k.id" @click="kind = k.id">{{ k.label }}<span v-if="detail" class="n num">{{ k.n(detail) }}</span></button>
      </div>
      <p v-if="detail" class="spend">{{ spendLine(detail) }}<template v-if="cost"><span class="bar" :data-over="cost.over || undefined"><span :style="{ width: `${cost.pct}%` }" /></span><b class="mono">{{ cost.text }}</b></template></p>
    </div>
    <p v-if="error" class="err" role="alert">{{ error }}</p>
    <p v-else-if="!detail" class="muted">Lecture…</p>
    <div v-else-if="table" class="table" role="table" :aria-label="KINDS.find((k) => k.id === kind)?.label">
      <div class="tr th" role="row" :data-kind="kind"><span v-for="c in table.cols" :key="c" role="columnheader">{{ c }}</span></div>
      <div v-for="r in table.rows" :key="r.key" class="tr" role="row" :data-kind="kind" :data-tone="r.tone">
        <span v-for="(c, k) in r.cells" :key="k" role="cell" :class="{ mono: kind === 'gestes' && k >= 1 && k <= 4, res: kind === 'gestes' && k === 6 }">
          <template v-if="kind === 'gestes' && k === 6"><span class="tag" :data-tone="r.tone">{{ c }}</span><span v-if="r.why" class="why">{{ r.why }}</span></template>
          <template v-else>{{ c }}</template>
        </span>
      </div>
      <p v-if="!table.rows.length" class="muted empty">Rien sur les 7 derniers jours.</p>
    </div>
  </div>
</template>

<style scoped>
.actab { display: flex; flex-direction: column; gap: 10px; font-size: 13px; }
.top { display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px; justify-content: space-between; }
.seg { display: inline-flex; flex-wrap: wrap; padding: 2px; border-radius: var(--sk-radius); background: var(--sk-sunk); }
.seg button { padding: 4px 10px; border: 0; border-radius: calc(var(--sk-radius) - 1px); background: none; color: var(--sk-ink2); font: 500 13px var(--sk-font-ui); cursor: pointer; white-space: nowrap; }
.seg button[aria-pressed="true"] { background: var(--sk-raised); color: var(--sk-ink); font-weight: 600; box-shadow: 0 1px 2px rgb(0 0 0 / .15); }
.seg .n { margin-left: 5px; }
.spend { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; margin: 0; color: var(--sk-ink2); }
.bar { width: 80px; height: 5px; border-radius: 99px; background: var(--sk-sunk); overflow: hidden; } .bar span { display: block; height: 100%; background: var(--sk-accent); }
.bar[data-over] span { background: var(--sk-bad); }
.err { margin: 0; color: var(--sk-bad); } .muted { color: var(--sk-ink3); margin: 0; } .empty { margin: 8px 6px; }
.table { display: flex; flex-direction: column; overflow-x: auto; }
.tr { display: grid; gap: 10px; align-items: start; padding: 7px 6px; border-bottom: 1px solid var(--sk-line); min-width: 0; }
.tr[data-kind="gestes"] { grid-template-columns: 60px 90px minmax(130px, 1.2fr) 70px minmax(150px, 1.5fr) 70px minmax(160px, 2fr); }
.tr[data-kind="notes"] { grid-template-columns: 60px minmax(130px, 1fr) 90px minmax(200px, 4fr); }
.tr[data-kind="asides"] { grid-template-columns: 60px minmax(130px, 1fr) minmax(160px, 2fr) minmax(160px, 2fr) 70px; }
.tr[data-kind="wakes"] { grid-template-columns: 60px 60px 80px 70px minmax(200px, 4fr); }
.th { font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink3); border-bottom-color: var(--sk-line2); }
.tr[data-tone="refused"] { background: color-mix(in oklab, var(--sk-warn) 8%, transparent); }
.tr > span { overflow-wrap: anywhere; min-width: 0; }
.mono { font-size: 12.5px; }
.tag { display: inline-block; padding: 0 6px; border-radius: 3px; background: color-mix(in oklab, var(--sk-ok) 15%, transparent); color: var(--sk-ok); font: 600 11.5px var(--sk-font-mono); }
.tag[data-tone="refused"] { background: color-mix(in oklab, var(--sk-warn) 18%, transparent); color: var(--sk-warn); }
.tag[data-tone="failed"] { background: color-mix(in oklab, var(--sk-bad) 15%, transparent); color: var(--sk-bad); }
.tag[data-tone="pending"] { background: var(--sk-sunk); color: var(--sk-ink2); }
.why { display: block; margin-top: 3px; color: var(--sk-ink2); font-size: 12.5px; }
@media (max-width: 760px) {
  .tr[data-kind="gestes"] { grid-template-columns: 44px 70px minmax(0, 1fr) minmax(0, 1fr); }
  .tr[data-kind="gestes"] > :nth-child(4), .tr[data-kind="gestes"] > :nth-child(5), .tr[data-kind="gestes"] > :nth-child(6) { display: none; }
  .tr[data-kind="notes"], .tr[data-kind="asides"], .tr[data-kind="wakes"] { grid-template-columns: 44px minmax(0, 1fr); }
  .tr[data-kind="notes"] > :nth-child(n+2), .tr[data-kind="asides"] > :nth-child(n+2), .tr[data-kind="wakes"] > :nth-child(n+2) { grid-column: 2; }
  .th[data-kind="notes"], .th[data-kind="asides"], .th[data-kind="wakes"] { display: none; }
}
</style>
