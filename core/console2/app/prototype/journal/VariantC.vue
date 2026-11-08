<script setup lang="ts">
// PROTOTYPE JETABLE (2026-11-03-d3) · Variante C « Registre » : un tableau dense (heure, qui, événement, étape), une ligne de jour
// en séparateur ; chaque action du Director est surlignée et sa note occupe la ligne entière juste dessous. Le plus d'événements par écran.
import type { Day } from "./model";
import { clip, time, NOTE_MAX } from "./model";
defineProps<{ days: Day[]; only: boolean }>();
const open = ref<Set<string>>(new Set());
const toggle = (id: string) => { const s = new Set(open.value); s.has(id) ? s.delete(id) : s.add(id); open.value = s; };
</script>

<template>
  <table class="vc">
    <thead><tr><th class="t">Heure</th><th class="w">Qui</th><th>Événement</th><th class="s">Étape</th></tr></thead>
    <tbody v-for="d in days" :key="d.key">
      <tr class="dayrow"><th colspan="4">{{ d.label }} <span>{{ d.events.length }}</span></th></tr>
      <template v-for="e in d.events" :key="e.id">
        <tr class="ev" :data-actor="e.actor" :data-tone="e.tone" :class="{ hasnote: e.note && e.actor === 'director' }">
          <td class="t num">{{ time(e.atMs) }}</td>
          <td class="w">{{ e.who }}</td>
          <td class="what"><b v-if="e.actor === 'director'">{{ e.action }}</b><template v-else>{{ e.action }}<span v-if="e.note" class="ex"> · {{ clip(e.note, 90) }}</span></template></td>
          <td class="s">{{ stepLabel(e.step) }}</td>
        </tr>
        <tr v-if="e.note && e.actor === 'director'" class="noterow">
          <td />
          <td colspan="3"><q>{{ open.has(e.id) ? e.note : clip(e.note) }}</q>
            <button v-if="e.note.length > NOTE_MAX" class="more" @click="toggle(e.id)">{{ open.has(e.id) ? "réduire" : "voir tout" }}</button>
          </td>
        </tr>
      </template>
    </tbody>
  </table>
</template>

<style scoped>
.vc { width: 100%; max-width: 110ch; border-collapse: collapse; font-size: 13px; }
thead th { text-align: left; font-size: 11px; font-weight: 600; text-transform: uppercase; letter-spacing: .05em; color: var(--sk-ink3); padding: 0 8px 6px; border-bottom: 1px solid var(--sk-line2); }
.dayrow th { text-align: left; padding: 14px 8px 4px; font-size: 12.5px; font-weight: 600; color: var(--sk-ink); text-transform: capitalize; border-bottom: 1px solid var(--sk-line); }
.dayrow span { margin-left: 6px; font-weight: 400; color: var(--sk-ink3); }
td { padding: 5px 8px; vertical-align: top; border-bottom: 1px solid color-mix(in oklab, var(--sk-line) 55%, transparent); color: var(--sk-ink2); }
.t { width: 56px; white-space: nowrap; font-variant-numeric: tabular-nums; color: var(--sk-ink3); }
.w { width: 120px; white-space: nowrap; }
.s { width: 110px; white-space: nowrap; color: var(--sk-ink3); }
.what { color: var(--sk-ink); }
.ex { color: var(--sk-ink3); }
.ev[data-actor="director"] td { background: color-mix(in oklab, var(--sk-human-bg) 70%, transparent); }
.ev[data-actor="director"] .w { color: var(--sk-human); font-weight: 600; }
.ev.hasnote td { border-bottom: 0; }
.ev[data-tone="fail"] .what { color: var(--sk-bad); }
.noterow td { background: color-mix(in oklab, var(--sk-human-bg) 70%, transparent); padding: 0 8px 9px; }
q { font-family: var(--sk-font-display); font-style: italic; font-size: 14px; line-height: 1.5; color: var(--sk-ink); white-space: pre-line; }
q::before { content: "« "; } q::after { content: " »"; }
.more { margin-left: 6px; font-size: 12px; color: var(--sk-accent); text-decoration: underline; background: none; border: 0; cursor: pointer; padding: 0; }
@media (max-width: 640px) { .s, .w { display: none; } }
</style>
