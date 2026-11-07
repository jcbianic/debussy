<script setup lang="ts">
// PROTOTYPE JETABLE (2026-11-03-d3) · Variante B « Deux voies » : à gauche ce que tu as fait (tes notes en cartes), à droite ce que la machine
// a fait (étapes, sessions, atterrissages, réponses), l'heure au milieu ; une ligne par événement, du plus récent au plus ancien.
// « Toi seulement » retire la voie de droite.
import type { Day } from "./model";
import { clip, time, NOTE_MAX } from "./model";
defineProps<{ days: Day[]; only: boolean }>();
const open = ref<Set<string>>(new Set());
const toggle = (id: string) => { const s = new Set(open.value); s.has(id) ? s.delete(id) : s.add(id); open.value = s; };
</script>

<template>
  <div class="vb" :class="{ only }">
    <div class="lanes-head"><span>Toi</span><span /><span v-if="!only">La Guildery</span></div>
    <section v-for="d in days" :key="d.key" class="day">
      <h3><span>{{ d.label }}</span></h3>
      <div v-for="e in d.events" :key="e.id" class="row" :data-actor="e.actor" :data-tone="e.tone">
        <template v-if="e.actor === 'director'">
          <article class="me">
            <p class="act">{{ e.action }} <span class="step">{{ stepLabel(e.step) }}</span></p>
            <blockquote v-if="e.note">{{ open.has(e.id) ? e.note : clip(e.note) }}
              <button v-if="e.note.length > NOTE_MAX" class="more" @click="toggle(e.id)">{{ open.has(e.id) ? "réduire" : "voir tout" }}</button>
            </blockquote>
          </article>
          <time>{{ time(e.atMs) }}</time>
          <span v-if="!only" />
        </template>
        <template v-else>
          <span />
          <time>{{ time(e.atMs) }}</time>
          <p class="sys"><b>{{ e.action }}</b><template v-if="e.note"> · {{ clip(e.note, 110) }}</template><span class="who">{{ e.who }}</span></p>
        </template>
      </div>
    </section>
  </div>
</template>

<style scoped>
.vb { --cols: minmax(0, 1fr) 56px minmax(0, 1fr); display: flex; flex-direction: column; gap: 8px; }
.vb.only { --cols: minmax(0, 1fr) 56px; max-width: 70ch; }
.lanes-head, .row { display: grid; grid-template-columns: var(--cols); gap: 0 10px; align-items: start; }
.lanes-head { font-size: 11.5px; text-transform: uppercase; letter-spacing: .06em; color: var(--sk-ink3); padding-bottom: 4px; }
.lanes-head span:first-child { color: var(--sk-human); font-weight: 600; }
.vb.only .lanes-head, .vb.only .row { grid-template-columns: var(--cols); }
.vb.only .row[data-actor="director"] > span { display: none; }
h3 { margin: 14px 0 6px; text-align: center; font-size: 12px; font-weight: 600; color: var(--sk-ink2); text-transform: capitalize; position: relative; }
h3::before { content: ""; position: absolute; left: 0; right: 0; top: 50%; border-top: 1px solid var(--sk-line); }
h3 span { position: relative; background: var(--sk-ground); padding: 0 10px; }
.row { padding: 3px 0; }
time { font-size: 12px; color: var(--sk-ink3); text-align: center; padding-top: 6px; font-variant-numeric: tabular-nums; border-left: 1px dashed var(--sk-line2); border-right: 1px dashed var(--sk-line2); min-height: 100%; }
.me { justify-self: end; max-width: 52ch; padding: 9px 12px; border-radius: 10px 2px 10px 10px; background: var(--sk-human-bg); border: 1px solid color-mix(in oklab, var(--sk-human) 35%, transparent); }
.vb.only .me { justify-self: stretch; max-width: none; }
.row[data-tone="refuse"] .me, .row[data-tone="reframe"] .me { border-left: 4px solid var(--sk-human); }
.act { margin: 0; font-size: 13.5px; font-weight: 600; color: var(--sk-ink); }
blockquote { margin: 5px 0 0; font-family: var(--sk-font-display); font-style: italic; font-size: 14.5px; line-height: 1.5; white-space: pre-line; color: var(--sk-ink); }
.step { margin-left: 4px; font-weight: 400; font-size: 11px; color: var(--sk-ink3); }
.sys { margin: 0; padding: 5px 0; font-size: 13px; line-height: 1.45; color: var(--sk-ink2); }
.sys b { font-weight: 500; color: var(--sk-ink); }
.row[data-tone="fail"] .sys b { color: var(--sk-bad); }
.who { display: block; font-size: 11.5px; color: var(--sk-ink3); }
.more { margin-left: 6px; font-style: normal; font-family: var(--sk-font-ui); font-size: 12.5px; color: var(--sk-accent); text-decoration: underline; background: none; border: 0; cursor: pointer; padding: 0; }
@media (max-width: 640px) {
  .vb, .vb.only { --cols: 44px minmax(0, 1fr); }
  .lanes-head { display: none; }
  .row[data-actor="director"] { grid-template-columns: var(--cols); } .row[data-actor="director"] > time { grid-row: 1; grid-column: 1; } .row[data-actor="director"] > .me { grid-column: 2; justify-self: stretch; }
  .row > span { display: none; }
}
</style>
