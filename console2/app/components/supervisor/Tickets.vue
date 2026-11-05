<script setup lang="ts">
// L'onglet Tickets d'un task-master (SUP-16, P1) : ses places, les finies d'abord (leur issue), puis les vivantes (classe et âge, épisode
// ouvert, dernière note signée au journal de la carte), puis les places libres. Au téléphone, chaque place passe sur plusieurs lignes.
import type { SupervisionInstanceView } from "../../../contract-guildery/supervision";
import { ticketsOf } from "~/utils/supervisionBoard";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ instance: SupervisionInstanceView; now: number }>();
const rows = computed(() => ticketsOf(props.instance, props.now, hhmmLocal));
const TOPIC: Record<string, string> = { diagnosis: "diagnostic", escalated: "escaladé", flag: "signal", act: "geste" };
</script>

<template>
  <div class="tickets" role="table" aria-label="Ses places">
    <div class="tr th" role="row">
      <span role="columnheader">#</span><span role="columnheader">Carte</span><span role="columnheader">Garde</span>
      <span role="columnheader">Classe / issue</span><span role="columnheader">Épisode</span><span role="columnheader">Dernière note</span>
    </div>
    <template v-for="r in rows" :key="r.n">
      <div v-if="r.kind === 'slot'" class="tr" role="row" :data-attention="r.state?.attention || undefined">
        <span class="n num" role="cell">{{ r.n }}</span>
        <span role="cell"><NuxtLink class="card mono" :to="`/board/tasks/${r.card}`">{{ r.card }}</NuxtLink></span>
        <span class="num" role="cell">{{ r.guard }}</span>
        <span role="cell"><span v-if="r.state" class="st" :data-kind="r.state.kind" :data-attention="r.state.attention || undefined">{{ r.state.text }}</span><span v-else class="muted">—</span></span>
        <span role="cell" :class="r.episode ? 'ep' : 'muted'"><UIcon v-if="r.episode" name="i-lucide-siren" class="size-3.5" />{{ r.episode ?? "—" }}</span>
        <span role="cell" class="note"><template v-if="r.note"><span class="topic" :data-topic="r.note.topic">{{ TOPIC[r.note.topic] ?? r.note.topic }}</span> <span class="num">{{ r.note.at }}</span> · {{ r.note.text }}</template><span v-else class="muted">aucune note</span></span>
      </div>
      <div v-else class="tr free" role="row"><span class="n num" role="cell">{{ r.n }}</span><span role="cell" class="ft">{{ r.text }}</span></div>
    </template>
  </div>
</template>

<style scoped>
.tickets { display: flex; flex-direction: column; font-size: 13px; }
.tr { display: grid; grid-template-columns: 34px minmax(150px, 1.3fr) 90px minmax(130px, 1fr) minmax(150px, 1.3fr) minmax(200px, 2fr); gap: 10px; align-items: start; padding: 8px 6px; border-bottom: 1px solid var(--sk-line); }
.th { padding-top: 0; font: 600 11px var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink3); border-bottom-color: var(--sk-line2); }
.tr[data-attention] { background: color-mix(in oklab, var(--sk-warn) 8%, transparent); }
.n { color: var(--sk-ink3); }
.card { color: var(--sk-ink); text-decoration: underline dotted var(--sk-ink3); text-underline-offset: 3px; font-size: 12.5px; }
.st { display: inline-block; padding: 1px 8px; border-radius: 99px; border: 1px solid var(--sk-line2); color: var(--sk-ink2); font-size: 12px; }
.st[data-kind="class"] { border-radius: 3px; border: 0; border-left: 3px solid var(--sk-line2); background: var(--sk-sunk); color: var(--sk-ink); }
.st[data-attention] { border-left-color: var(--sk-warn); background: color-mix(in oklab, var(--sk-warn) 16%, transparent); font-weight: 600; }
.ep { display: flex; gap: 5px; color: var(--sk-warn); font-weight: 600; } .ep > :first-child { flex: none; margin-top: 2px; }
.note { color: var(--sk-ink); overflow-wrap: anywhere; }
.topic { display: inline-block; padding: 0 6px; border-radius: 3px; background: color-mix(in oklab, var(--sk-accent) 14%, transparent); color: var(--sk-accent); font: 600 10.5px var(--sk-font-mono); letter-spacing: .06em; text-transform: uppercase; }
.topic[data-topic="escalated"] { background: color-mix(in oklab, var(--sk-bad) 14%, transparent); color: var(--sk-bad); }
.muted { color: var(--sk-ink3); }
.free { grid-template-columns: 34px 1fr; } .ft { font-style: italic; color: var(--sk-ink2); }
@media (max-width: 760px) {
  .th { display: none; }
  .tr { grid-template-columns: 26px 1fr auto; gap: 4px 8px; }
  .tr > :nth-child(4) { grid-column: 2 / -1; }
  .tr > :nth-child(5), .tr > :nth-child(6) { grid-column: 2 / -1; }
  .tr > .muted:nth-child(5) { display: none; }
  .free { grid-template-columns: 26px 1fr; }
}
</style>
