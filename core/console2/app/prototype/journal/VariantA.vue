<script setup lang="ts">
// PROTOTYPE JETABLE (2026-11-03-d3) · Variante A « Fil par jour » : une frise verticale, un jour par section,
// chaque action du Director en citation sous son libellé. Filtre : Tout / Toi seulement.
import type { Day } from "./model";
import { clip, time, NOTE_MAX } from "./model";
defineProps<{ days: Day[]; only: boolean }>();
const open = ref<Set<string>>(new Set());
const toggle = (id: string) => { const s = new Set(open.value); s.has(id) ? s.delete(id) : s.add(id); open.value = s; };
</script>

<template>
  <div class="va">
    <section v-for="d in days" :key="d.key" class="day">
      <h3>{{ d.label }}</h3>
      <ol>
        <li v-for="e in d.events" :key="e.id" class="ev" :data-actor="e.actor" :data-tone="e.tone">
          <span class="dot" />
          <div class="body">
            <p class="line"><b>{{ e.action }}</b> <span class="step">{{ stepLabel(e.step) }}</span></p>
            <blockquote v-if="e.note && e.actor === 'director'" class="note">
              « {{ open.has(e.id) ? e.note : clip(e.note) }} »
              <button v-if="e.note.length > NOTE_MAX" class="more" @click="toggle(e.id)">{{ open.has(e.id) ? "réduire" : "voir tout" }}</button>
            </blockquote>
            <p v-else-if="e.note && !only" class="excerpt">{{ clip(e.note, 140) }}</p>
            <p class="meta">{{ e.who }} · <time>{{ time(e.atMs) }}</time></p>
          </div>
        </li>
      </ol>
    </section>
  </div>
</template>

<style scoped>
.va { display: flex; flex-direction: column; gap: 22px; max-width: 78ch; }
h3 { position: sticky; top: 96px; z-index: 1; margin: 0 0 4px; padding: 6px 0; background: var(--sk-ground); font-size: 12.5px; font-weight: 600; text-transform: capitalize; color: var(--sk-ink2); border-bottom: 1px solid var(--sk-line); }
ol { margin: 0; padding: 0; list-style: none; }
.ev { position: relative; display: grid; grid-template-columns: 22px 1fr; gap: 10px; padding: 8px 0; }
.ev::before { content: ""; position: absolute; left: 10px; top: 0; bottom: 0; width: 1px; background: var(--sk-line); }
.dot { position: relative; margin: 6px 0 0 6px; width: 9px; height: 9px; border-radius: 99px; background: var(--sk-ink3); border: 2px solid var(--sk-ground); box-sizing: content-box; }
.ev[data-actor="director"] .dot { width: 13px; height: 13px; margin: 3px 0 0 3px; background: var(--sk-human); }
.ev[data-tone="fail"] .dot { background: var(--sk-bad); }
.line { margin: 0; font-size: 14px; line-height: 1.4; color: var(--sk-ink); }
.ev:not([data-actor="director"]) .line b { font-weight: 500; }
.step { margin-left: 6px; font-size: 11.5px; color: var(--sk-ink3); padding: 1px 7px; border: 1px solid var(--sk-line2); border-radius: 99px; }
.note { margin: 6px 0 2px; padding: 8px 12px; border-left: 3px solid var(--sk-human); background: var(--sk-human-bg); border-radius: 0 var(--sk-radius) var(--sk-radius) 0; font-family: var(--sk-font-display); font-style: italic; font-size: 14.5px; line-height: 1.5; white-space: pre-line; color: var(--sk-ink); }
.excerpt { margin: 3px 0 0; font-size: 13px; color: var(--sk-ink2); line-height: 1.45; }
.more { margin-left: 6px; font-style: normal; font-family: var(--sk-font-ui); font-size: 12.5px; color: var(--sk-accent); text-decoration: underline; background: none; border: 0; cursor: pointer; padding: 0; }
.meta { margin: 3px 0 0; font-size: 12px; color: var(--sk-ink3); }
</style>
