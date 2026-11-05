<script setup lang="ts">
// Le bandeau Supervision du board (SUP-16, prototype A) : une puce par superviseur sous l'en-tête du board (ses cartes, ce qui est à
// juger, son réveil, ses messages), le Board Master en pointillé tant qu'il n'est pas en service, les retirés des 2 derniers jours. Un
// clic sur une puce filtre le kanban sur sa garde et ouvre sa fiche (`select`) ; la puce choisie relâchée, le board redevient complet.
// Au téléphone, les puces défilent à l'horizontale.
import type { SupervisionView } from "../../contract-guildery/supervision";
import { chipsOf } from "~/utils/supervisionBoard";
import { hhmmLocal } from "~/utils/cards";

const props = defineProps<{ view: SupervisionView | null; waits: Set<string>; now: number; selected: string | null }>();
defineEmits<{ select: [id: string] }>();
const banner = computed(() => chipsOf(props.view, props.waits, props.now, hhmmLocal));
const tm = computed(() => props.view?.costs.find((c) => c.family.startsWith("tm-")));
</script>

<template>
  <section v-if="view" class="sups" aria-label="Supervision" data-testid="board-supervisors">
    <div class="lead">
      <p class="cap"><UIcon name="i-lucide-shield" class="size-4" />Supervision</p>
      <p v-if="banner.note" class="note"><UIcon name="i-lucide-alarm-clock-off" class="size-4" />{{ banner.note }}</p>
    </div>
    <ul class="chips" role="list">
      <li v-for="c in banner.chips" :key="c.id">
        <button type="button" class="chip" :data-tone="c.tone" :aria-pressed="selected === c.id" :title="c.kind === 'bm' ? 'Le Board Master tient tout le board : sa fiche, sans filtre' : `Les cartes de ${c.id} sur le board, et sa fiche`" @click="$emit('select', c.id)">
          <span class="t"><UIcon :name="c.kind === 'bm' ? 'i-lucide-crown' : 'i-lucide-user-cog'" class="size-4" /><b>{{ c.title }}</b><span v-if="c.badge && c.tone === 'down'" class="badge">{{ c.badge }}</span></span>
          <span v-if="c.badge && c.tone !== 'down'" class="badge">{{ c.badge }}</span>
          <span class="l">{{ c.lines.slice(0, 2).join(" · ") }}</span>
          <span v-if="c.lines.length > 2" class="l">{{ c.lines.slice(2).join(" · ") }}</span>
        </button>
      </li>
    </ul>
    <div class="cost">
      <span v-if="tm" class="num">Task-masters <b>{{ costLine(tm).text }}</b></span>
      <NuxtLink class="lnk" to="/control/supervision">Panneau de contrôle<UIcon name="i-lucide-arrow-right" class="size-3.5" /></NuxtLink>
    </div>
  </section>
</template>

<style scoped>
.sups { display: flex; align-items: stretch; gap: 12px; padding: 8px 12px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); min-width: 0; }
.lead { flex: none; display: flex; flex-direction: column; justify-content: center; gap: 4px; padding-right: 12px; border-right: 1px solid var(--sk-line); }
.cap { display: flex; align-items: center; gap: 6px; margin: 0; font: 600 11.5px var(--sk-font-mono); letter-spacing: .1em; text-transform: uppercase; color: var(--sk-ink2); }
.note { display: flex; align-items: flex-start; gap: 6px; margin: 0; max-width: 170px; font-size: 12.5px; font-weight: 600; color: var(--sk-warn); }
.note > :first-child { flex: none; margin-top: 1px; }
.chips { flex: 1 1 auto; display: flex; gap: 8px; margin: 0; padding: 0; list-style: none; overflow-x: auto; min-width: 0; scrollbar-width: thin; }
.chips li { flex: none; }
.chip { display: flex; flex-direction: column; align-items: flex-start; gap: 1px; height: 100%; min-width: 150px; max-width: 250px; padding: 5px 10px; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-surface, var(--sk-raised)); color: var(--sk-ink); text-align: left; cursor: pointer; font: 12px/1.35 var(--sk-font-ui); }
.chip:hover { border-color: var(--sk-line2); }
.chip[aria-pressed="true"] { border-color: var(--sk-accent); box-shadow: inset 0 0 0 1px var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 7%, var(--sk-raised)); }
.chip[data-tone="down"] { border-color: color-mix(in oklab, var(--sk-bad) 60%, var(--sk-line)); background: color-mix(in oklab, var(--sk-bad) 6%, var(--sk-raised)); }
.chip[data-tone="dashed"] { border-style: dashed; border-color: var(--sk-line2); }
.chip[data-tone="retired"] { border-style: dashed; color: var(--sk-ink2); }
.t { display: flex; align-items: center; gap: 6px; font: 600 13px var(--sk-font-mono); white-space: nowrap; }
.badge { padding: 0 6px; border-radius: 99px; font: 600 11px var(--sk-font-ui); background: var(--sk-sunk); color: var(--sk-ink2); white-space: nowrap; }
.chip[data-tone="down"] .badge { background: color-mix(in oklab, var(--sk-bad) 15%, transparent); color: var(--sk-bad); }
.chip[data-tone="dashed"] .badge { border: 1px dashed var(--sk-line2); background: none; }
.l { max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; color: var(--sk-ink2); }
.cost { flex: none; display: flex; flex-direction: column; align-items: flex-end; justify-content: center; gap: 4px; padding-left: 12px; border-left: 1px solid var(--sk-line); font-size: 12.5px; color: var(--sk-ink2); }
.cost b { font: 600 12.5px var(--sk-font-mono); color: var(--sk-ink); }
.lnk { display: inline-flex; align-items: center; gap: 4px; color: var(--sk-accent); font: 600 12.5px var(--sk-font-ui); text-decoration: none; white-space: nowrap; }
@media (max-width: 760px) {
  .sups { flex-wrap: wrap; gap: 8px; padding: 8px; }
  .lead { flex: 1 1 100%; flex-direction: row; flex-wrap: wrap; align-items: center; gap: 4px 10px; border-right: 0; padding-right: 0; min-width: 0; }
  .note { max-width: none; }
  .chips { flex-basis: 100%; order: 3; }
  .cost { flex-direction: row; align-items: center; gap: 10px; margin-left: auto; border-left: 0; padding-left: 0; }
}
</style>
